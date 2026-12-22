"""Rules, alerts, signed log and chain balance for MeterGuard."""
from __future__ import annotations

import hashlib
import hmac
import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import modbus
from .modbus import DEFAULT_PROFILE
from .sensor import Exchange

M3_PER_BBL = 6.28981


def iso(ts: float | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _normalise(value):
    """Make whole-number floats and ints hash the same after a JSON round trip."""
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            return str(value)
        if value == 0:
            return 0
        if value.is_integer():
            return int(value)
        return value
    if isinstance(value, dict):
        return {key: _normalise(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalise(item) for item in value]
    return value


def canonical(value) -> str:
    return json.dumps(_normalise(value), sort_keys=True, separators=(",", ":"), default=str)


def canonical_legacy(value) -> str:
    """The old format, kept so packs signed before the number fix still verify."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def _entry_hash(prev: str, body: dict, given: str) -> str | None:
    expected = hashlib.sha256((prev + canonical(body)).encode()).hexdigest()
    if hmac.compare_digest(str(given), expected):
        return expected
    legacy = hashlib.sha256((prev + canonical_legacy(body)).encode()).hexdigest()
    if hmac.compare_digest(str(given), legacy):
        return legacy
    return None


@dataclass
class Alert:
    time: float
    code: str
    severity: str
    message: str
    evidence: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "time": iso(self.time),
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "evidence": self.evidence,
        }


class MeterAnalyser:
    """Reads each exchange, fits the readings, and raises named alerts."""

    def __init__(
        self,
        meter_id: str = "METER-01",
        profile=DEFAULT_PROFILE,
        frozen_after: int = 5,
        factor_tolerance_pct: float = 0.05,
        clock_tolerance_s: float = 120.0,
        offline_after_s: float = 5.0,
    ):
        self.meter_id = meter_id
        self.profile = profile
        self.frozen_after = frozen_after
        self.factor_tolerance_pct = factor_tolerance_pct
        self.clock_tolerance_s = clock_tolerance_s
        self.offline_after_s = offline_after_s
        self.alerts: list[Alert] = []
        self.readings: list[dict] = []
        self.first_time: float | None = None
        self.last_time: float | None = None
        self.last_response_time: float | None = None
        self.polls = 0
        self.responses = 0
        self.exchanges = 0
        self.writes = 0
        self._first: dict = {}
        self._last: dict = {}
        self._last_flow: float | None = None
        self._last_totalizer: float | None = None
        self._last_reading_time: float | None = None
        self._frozen_expected = 0.0
        self._factor_baseline: float | None = None
        self._frozen_streak = 0
        self._frozen_open = False
        self._last_alarm: int | None = None
        self._clock_alerted = False
        self._offline_alerted = False

    def alert(self, time: float, code: str, severity: str, message: str, **evidence) -> Alert:
        item = Alert(time=time, code=code, severity=severity, message=message, evidence=evidence)
        self.alerts.append(item)
        return item

    def _note_time(self, ts: float) -> None:
        if self.first_time is None or ts < self.first_time:
            self.first_time = ts
        if self.last_time is None or ts > self.last_time:
            self.last_time = ts

    def _write_alert(self, ex: Exchange, address: int, values: list[int], fc: int) -> None:
        field_info = modbus.field_for_address(address, self.profile)
        label = field_info.label if field_info else f"register {address}"
        shown = values[0] if len(values) == 1 else values
        severity = "HIGH"
        code = "CONFIG_WRITE"
        if field_info and field_info.key == "meter_factor":
            severity = "CRITICAL"
            code = "METER_FACTOR_WRITE"
            if len(values) >= 2:
                shown = modbus.decode_float32(values, 0)
        elif field_info and field_info.key == "totalizer":
            severity = "CRITICAL"
            code = "TOTALIZER_WRITE"
            if len(values) >= 2:
                shown = modbus.decode_uint32(values, 0) * 0.01
        elif field_info and field_info.key.startswith("clock"):
            code = "CLOCK_WRITE"
        self.alert(
            ex.time,
            code,
            severity,
            f"A write to {label} was seen on the wire (function {fc}). New value: {shown}.",
            address=address,
            function=fc,
            values=list(values),
            field=field_info.key if field_info else None,
            client=ex.client,
        )

    def process(self, ex: Exchange) -> list[Alert]:
        self.exchanges += 1
        self._note_time(ex.time)
        before = len(self.alerts)
        request = ex.request or {}
        kind = request.get("kind")
        if kind in ("read", "read_write"):
            self.polls += 1
        elif kind in ("write_single", "write_multiple", "mask_write"):
            self.polls += 1
            self.writes += 1
            self._write_alert(
                ex,
                int(request.get("address", 0)),
                list(request.get("values") or []),
                int(request.get("fc", 0)),
            )
        response = ex.response
        if response is None:
            return self.alerts[before:]
        if response.get("kind") == "exception":
            self.responses += 1
            self.last_response_time = ex.time
            self.alert(
                ex.time,
                "METER_EXCEPTION",
                "HIGH",
                f"The meter refused a request with exception code {response.get('code')}.",
                code=response.get("code"),
            )
            return self.alerts[before:]

        if response.get("kind") == "read_response" and kind in ("read", "read_write"):
            self.responses += 1
            self.last_response_time = ex.time
            start = int(request.get("start", 0))
            values = modbus.decode_values(response.get("registers") or [], start, self.profile)
            if values:
                self._check_readings(ex.time, values)
            if kind == "read_write":
                self._write_alert(
                    ex,
                    int(request.get("address", 0)),
                    list(request.get("values") or []),
                    int(request.get("fc", 0)),
                )
        return self.alerts[before:]

    def _check_readings(self, ts: float, values: dict) -> None:
        if not self._first:
            self._first = dict(values)
        self._last = dict(values)
        reading = {
            "time": iso(ts),
            "flow_rate": values.get("flow_rate"),
            "totalizer": values.get("totalizer"),
            "meter_factor": values.get("meter_factor"),
            "pressure": values.get("pressure"),
            "temperature": values.get("temperature"),
            "alarm_word": values.get("alarm_word"),
        }
        if len(self.readings) < 5000:
            self.readings.append(reading)

        alarm = values.get("alarm_word")
        if alarm is not None and alarm != self._last_alarm:
            if alarm:
                bits = [ALARM_LABELS.get(bit, f"bit {bit}") for bit in range(16) if alarm & (1 << bit)]
                self.alert(
                    ts,
                    "SOURCE_ALARM",
                    "HIGH",
                    "The meter raised an alarm: " + (", ".join(bits) if bits else str(alarm)) + ".",
                    alarm_word=alarm,
                    bits=bits,
                )
            self._last_alarm = alarm

        factor = values.get("meter_factor")
        if factor is not None:
            if self._factor_baseline is None:
                self._factor_baseline = factor
            else:
                change = abs(factor - self._factor_baseline) / abs(self._factor_baseline) * 100 if self._factor_baseline else 0.0
                if change > self.factor_tolerance_pct:
                    self.alert(
                        ts,
                        "METER_FACTOR_CHANGE",
                        "HIGH",
                        f"Meter factor moved from {self._factor_baseline} to {factor} ({change:.3f}% change).",
                        old=self._factor_baseline,
                        new=factor,
                        change_pct=round(change, 4),
                    )
                    self._factor_baseline = factor

        totalizer = values.get("totalizer")
        prev_totalizer = self._last_totalizer
        if totalizer is not None:
            if self._last_totalizer is not None:
                if totalizer < self._last_totalizer - 0.01:
                    drop = self._last_totalizer - totalizer
                    code = "TOTALIZER_RESET" if totalizer <= 0.011 else "TOTALIZER_DROP"
                    self.alert(
                        ts,
                        code,
                        "CRITICAL",
                        f"Totalizer fell from {self._last_totalizer:,.2f} to {totalizer:,.2f} m3. A fall of {drop:,.2f} m3 has no flow reason.",
                        old=self._last_totalizer,
                        new=totalizer,
                        drop_m3=round(drop, 2),
                    )
            self._last_totalizer = totalizer

        flow = values.get("flow_rate")
        if flow is not None:
            if flow < 0:
                self.alert(ts, "REVERSE_FLOW", "HIGH", f"Flow rate is negative: {flow} m3/h.", flow_rate=flow)
            elif self._last_flow is not None:
                if self._last_flow > 0 and flow > self._last_flow * 1.5 + 1:
                    self.alert(
                        ts,
                        "FLOW_SPIKE",
                        "MEDIUM",
                        f"Flow rate jumped from {self._last_flow} to {flow} m3/h in one poll.",
                        old=self._last_flow,
                        new=flow,
                    )
                totalizer_frozen = totalizer is not None and prev_totalizer is not None and totalizer == prev_totalizer
                if flow > 0 and flow == self._last_flow and totalizer_frozen:
                    self._frozen_streak += 1
                    dt = max(0.0, ts - self._last_reading_time) if self._last_reading_time is not None else 0.0
                    self._frozen_expected += flow * dt / 3600.0
                    if self._frozen_streak >= self.frozen_after and self._frozen_expected >= 0.01 and not self._frozen_open:
                        self.alert(
                            ts,
                            "FROZEN_READING",
                            "MEDIUM",
                            f"Flow rate stayed at exactly {flow} m3/h with no totalizer movement for {self._frozen_streak} polls while the meter kept answering.",
                            flow_rate=flow,
                            totalizer=totalizer,
                            polls=self._frozen_streak,
                        )
                        self._frozen_open = True
                else:
                    self._frozen_streak = 0
                    self._frozen_open = False
                    self._frozen_expected = 0.0
            self._last_flow = flow

        clock = values.get("clock")
        if clock is not None:
            try:
                meter_time = datetime(*clock, tzinfo=timezone.utc).timestamp()
                drift = abs(meter_time - ts)
                if drift > self.clock_tolerance_s and not self._clock_alerted:
                    self.alert(
                        ts,
                        "CLOCK_DRIFT",
                        "MEDIUM",
                        f"The meter clock is {int(drift)} seconds away from the sensor clock.",
                        meter_clock="-".join(f"{part:02d}" for part in clock[:3]) + f" {clock[3]:02d}:{clock[4]:02d} UTC",
                        drift_seconds=int(drift),
                    )
                    self._clock_alerted = True
            except ValueError:
                pass
        self._last_reading_time = ts

    def finish(self, end_time: float | None = None) -> None:
        now = end_time if end_time is not None else (self.last_time or self.first_time)
        if now is None or self.last_response_time is None:
            if now is not None and self.exchanges:
                self.alert(now, "METER_OFFLINE", "HIGH", "No valid response was seen from this meter in the capture window.")
            return
        gap = now - self.last_response_time
        if gap > self.offline_after_s and not self._offline_alerted:
            self.alert(
                self.last_response_time + self.offline_after_s,
                "METER_OFFLINE",
                "HIGH",
                f"The meter went quiet. No response was seen for the last {int(gap)} seconds of the capture.",
                gap_seconds=int(gap),
            )
            self._offline_alerted = True

    def summary(self) -> dict:
        flows = [r["flow_rate"] for r in self.readings if r.get("flow_rate") is not None]
        totalizers = [r["totalizer"] for r in self.readings if r.get("totalizer") is not None]
        factors = [r["meter_factor"] for r in self.readings if r.get("meter_factor") is not None]
        severities: dict[str, int] = {}
        codes: dict[str, int] = {}
        for item in self.alerts:
            severities[item.severity] = severities.get(item.severity, 0) + 1
            codes[item.code] = codes.get(item.code, 0) + 1
        return {
            "meter_id": self.meter_id,
            "exchanges": self.exchanges,
            "polls": self.polls,
            "responses": self.responses,
            "writes": self.writes,
            "readings": len(self.readings),
            "alerts": len(self.alerts),
            "by_severity": severities,
            "by_code": codes,
            "flow_rate": {
                "min": min(flows) if flows else None,
                "max": max(flows) if flows else None,
                "avg": round(sum(flows) / len(flows), 2) if flows else None,
            },
            "totalizer": {
                "first": totalizers[0] if totalizers else None,
                "last": totalizers[-1] if totalizers else None,
                "delta_m3": round(totalizers[-1] - totalizers[0], 2) if len(totalizers) > 1 else None,
            },
            "meter_factor": {
                "first": factors[0] if factors else None,
                "last": factors[-1] if factors else None,
            },
            "first_time": iso(self.first_time),
            "last_time": iso(self.last_time),
        }


ALARM_LABELS = modbus.ALARM_BITS


# --- Signed log --------------------------------------------------------------

class Ledger:
    """Hash-chained record of readings and alerts, signed with a site key."""

    def __init__(self, secret: bytes, meter_id: str):
        self.secret = secret if isinstance(secret, bytes) else str(secret).encode()
        self.meter_id = meter_id
        self.entries: list[dict] = []

    def add(self, kind: str, time: str | None, payload: dict) -> dict:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 64
        entry = {"seq": len(self.entries) + 1, "time": time, "kind": kind, **payload, "prev": prev}
        entry["hash"] = hashlib.sha256((prev + canonical(entry)).encode()).hexdigest()
        self.entries.append(entry)
        return entry

    def add_reading(self, reading: dict) -> dict:
        return self.add(
            "reading",
            reading.get("time"),
            {
                "meter": self.meter_id,
                "flow_rate": reading.get("flow_rate"),
                "totalizer": reading.get("totalizer"),
                "meter_factor": reading.get("meter_factor"),
                "alarm_word": reading.get("alarm_word"),
            },
        )

    def add_alert(self, alert: Alert) -> dict:
        return self.add(
            "alert",
            iso(alert.time),
            {
                "meter": self.meter_id,
                "code": alert.code,
                "severity": alert.severity,
                "message": alert.message,
                "evidence": alert.evidence,
            },
        )

    def verify_chain(self, entries: list[dict]) -> tuple[bool, int | None]:
        prev = "0" * 64
        for index, entry in enumerate(entries, start=1):
            body = {key: value for key, value in entry.items() if key != "hash"}
            if body.get("prev") != prev:
                return False, body.get("seq", index)
            expected = _entry_hash(prev, body, entry.get("hash", ""))
            if expected is None:
                return False, body.get("seq", index)
            prev = expected
        return True, None

    def signature(self, pack: dict) -> str:
        body = {key: value for key, value in pack.items() if key != "signature"}
        return hmac.new(self.secret, canonical(body).encode(), hashlib.sha256).hexdigest()

    def seal(self, pack: dict) -> dict:
        pack["signature"] = self.signature(pack)
        return pack


def verify_pack(pack: dict, secret: bytes) -> dict:
    if not isinstance(pack, dict) or pack.get("kind") != "meterguard-evidence-pack":
        return {"ok": False, "signature_ok": False, "chain_ok": False, "detail": "This file is not a MeterGuard evidence pack."}
    secret_bytes = secret if isinstance(secret, bytes) else str(secret).encode()
    entries = pack.get("entries") or []
    prev = "0" * 64
    chain_ok = True
    broken_at = None
    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            chain_ok, broken_at = False, index
            break
        body = {key: value for key, value in entry.items() if key != "hash"}
        if body.get("prev") != prev:
            chain_ok, broken_at = False, body.get("seq", index)
            break
        expected = _entry_hash(prev, body, entry.get("hash", ""))
        if expected is None:
            chain_ok, broken_at = False, body.get("seq", index)
            break
        prev = expected
    given = str(pack.get("signature") or "")
    body = {key: value for key, value in pack.items() if key != "signature"}
    expected_sig = hmac.new(secret_bytes, canonical(body).encode(), hashlib.sha256).hexdigest()
    signature_ok = bool(given) and hmac.compare_digest(given, expected_sig)
    if not signature_ok and given:
        legacy_sig = hmac.new(secret_bytes, canonical_legacy(body).encode(), hashlib.sha256).hexdigest()
        signature_ok = hmac.compare_digest(given, legacy_sig)
    if not chain_ok:
        detail = f"The log chain is broken at entry {broken_at}."
    elif not signature_ok:
        detail = "The signature does not match this site key. The pack was changed or it came from another site."
    else:
        detail = f"The signature holds and all {len(entries):,} log entries match."
    return {"ok": chain_ok and signature_ok, "signature_ok": signature_ok, "chain_ok": chain_ok, "broken_at": broken_at, "detail": detail}


def build_pack(
    ledger: Ledger,
    analyser: MeterAnalyser,
    source: dict,
    generated_at: str | None = None,
    trial: bool = False,
) -> dict:
    chain_ok, broken_at = ledger.verify_chain(ledger.entries)
    pack = {
        "version": 1,
        "kind": "meterguard-evidence-pack",
        "product": "PetroTrace MeterGuard",
        "generated_at": generated_at or iso(datetime.now(timezone.utc).timestamp()),
        "meter_id": analyser.meter_id,
        "source": source,
        "summary": analyser.summary(),
        "readings": analyser.readings,
        "alerts": [item.as_dict() for item in analyser.alerts],
        "entries": ledger.entries,
        "chain": {
            "intact": chain_ok,
            "rows": len(ledger.entries),
            "broken_at": broken_at,
            "head_hash": ledger.entries[-1]["hash"] if ledger.entries else None,
        },
    }
    if trial:
        pack["trial"] = True
    return ledger.seal(pack)


# --- Upstream and downstream chain balance ----------------------------------

def chain_balance(
    points: list[dict],
    tolerance_pct: float = 0.25,
    price_ngn_per_bbl: float | None = None,
) -> dict:
    """Compare measured volume between each stage of a custody chain.

    Each point has: stage, name, opening, closing, unit ("m3" or "bbl").
    Example order: flow station, pipeline, terminal, tank, dispenser.
    """
    converted = []
    for point in points:
        unit = point.get("unit", "m3")
        factor = M3_PER_BBL if unit == "bbl" else 1.0
        opening = float(point.get("opening", 0.0)) * factor
        closing = float(point.get("closing", 0.0)) * factor
        converted.append(
            {
                "stage": point.get("stage", ""),
                "name": point.get("name", ""),
                "moved_m3": round(closing - opening, 3),
                "unit": unit,
            }
        )
    links = []
    for left, right in zip(converted, converted[1:]):
        variance = left["moved_m3"] - right["moved_m3"]
        pct = (variance / left["moved_m3"] * 100) if left["moved_m3"] else 0.0
        links.append(
            {
                "from": left["name"] or left["stage"],
                "to": right["name"] or right["stage"],
                "from_m3": left["moved_m3"],
                "to_m3": right["moved_m3"],
                "variance_m3": round(variance, 3),
                "variance_pct": round(pct, 4),
                "over_tolerance": abs(pct) > tolerance_pct,
            }
        )
    total_variance = (converted[0]["moved_m3"] - converted[-1]["moved_m3"]) if len(converted) > 1 else 0.0
    result = {
        "points": converted,
        "links": links,
        "tolerance_pct": tolerance_pct,
        "total_variance_m3": round(total_variance, 3),
        "exposure_m3": round(max(0.0, total_variance), 3),
    }
    if price_ngn_per_bbl is not None:
        result["exposure_ngn"] = round(max(0.0, total_variance) * M3_PER_BBL * price_ngn_per_bbl, 2)
    return result
