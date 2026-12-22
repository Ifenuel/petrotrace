"""Run MeterGuard on an uploaded capture held in memory.

This is the shared code behind the public MeterGuard test page. It reads a
classic pcap capture from bytes, applies the same rules and signed log as the
command line, and returns one evidence pack. It never writes the capture to
disk and never sends anything to the source network.
"""
from __future__ import annotations

import hashlib
import os
import statistics
from datetime import datetime, timezone

from . import sensor
from .engine import Ledger, MeterAnalyser, build_pack, iso

MAX_BYTES = 3 * 1024 * 1024
MAX_PACKETS = 20000
MAX_EXCHANGES = 1200
MAX_ENTRIES = 2500
TRIAL_KEY_FALLBACK = "petrotrace-meterguard-public-trial-2026"


class CaptureError(ValueError):
    """A capture problem with a message a non-technical reader can act on."""


def trial_key() -> bytes:
    """Key for the public trial page. A site install uses its own private key."""
    return os.environ.get("METERGUARD_TRIAL_KEY", TRIAL_KEY_FALLBACK).encode("utf-8")


def _adaptive_offline(exchanges: list[sensor.Exchange]) -> float:
    times = sorted({round(ex.time, 6) for ex in exchanges})
    gaps = [b - a for a, b in zip(times, times[1:]) if b - a > 0]
    if not gaps:
        return 5.0
    median = statistics.median(gaps)
    return max(1.0, min(300.0, median * 3.0))


def analyse_capture_bytes(
    raw: bytes,
    key: bytes,
    *,
    meter_id: str = "FLOW-01",
    source_label: str | None = None,
    generated_at: str | None = None,
    frozen_after: int = 5,
    factor_tolerance_pct: float = 0.05,
    offline_after_s: float | None = None,
    trial: bool = False,
    max_bytes: int | None = MAX_BYTES,
    max_packets: int | None = MAX_PACKETS,
    max_exchanges: int | None = MAX_EXCHANGES,
    max_entries: int | None = MAX_ENTRIES,
) -> dict:
    """Read a saved pcap capture from bytes and return a sealed evidence pack."""
    if not isinstance(raw, (bytes, bytearray)):
        raise CaptureError("Send a pcap capture file.")
    raw = bytes(raw)
    if not raw:
        raise CaptureError("The capture file is empty. Choose a pcap file and try again.")
    if max_bytes is not None and len(raw) > max_bytes:
        raise CaptureError(
            f"The file is larger than {max_bytes // (1024 * 1024)} MB. Trim the capture to a few minutes of polling and try again."
        )
    try:
        packets = sensor.read_pcap_bytes(raw, max_packets=max_packets)
    except ValueError as exc:
        raise CaptureError(str(exc)) from exc
    frames = sensor.frames_from_packets(packets)
    exchanges = sensor.exchanges_from_frames(frames)
    if not exchanges:
        raise CaptureError(
            "No Modbus TCP polls were found in this capture. Check that the file holds traffic between the control room and the flow computer, then try again."
        )
    if max_exchanges is not None and len(exchanges) > max_exchanges:
        raise CaptureError(
            f"This capture has more than {max_exchanges:,} Modbus exchanges. Trim it to a few minutes of polling and try again."
        )

    threshold = offline_after_s if offline_after_s is not None else _adaptive_offline(exchanges)
    analyser = MeterAnalyser(
        meter_id=meter_id,
        frozen_after=frozen_after,
        factor_tolerance_pct=factor_tolerance_pct,
        offline_after_s=threshold,
    )
    ledger = Ledger(key, meter_id)
    for ex in exchanges:
        alerts = analyser.process(ex)
        if analyser.readings and analyser.readings[-1].get("time") == iso(ex.time):
            reading = analyser.readings[-1]
            if (
                not ledger.entries
                or ledger.entries[-1].get("kind") != "reading"
                or ledger.entries[-1].get("time") != reading["time"]
            ):
                ledger.add_reading(reading)
        for alert in alerts:
            ledger.add_alert(alert)
    end_time = analyser.last_time
    analyser.finish(end_time)
    for alert in analyser.alerts:
        if not any(entry.get("kind") == "alert" and entry.get("message") == alert.message for entry in ledger.entries):
            ledger.add_alert(alert)
    if max_entries is not None and len(ledger.entries) > max_entries:
        raise CaptureError(
            "This capture raised too many records to show in one trial. Trim it to a few minutes of polling and try again."
        )

    digest = hashlib.sha256(raw).hexdigest()
    source = {
        "label": source_label or "Uploaded capture",
        "sha256": digest,
        "bytes": len(raw),
        "packets": len(packets),
        "sensor": "MeterGuard passive tap (read-only)",
        "protocol": "Modbus TCP",
        "port": 502,
    }
    return build_pack(
        ledger,
        analyser,
        source,
        generated_at=generated_at or iso(datetime.now(timezone.utc).timestamp()),
        trial=trial,
    )
