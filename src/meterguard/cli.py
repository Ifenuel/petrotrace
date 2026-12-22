"""Command line for MeterGuard.

  python -m meterguard rig --out capture.pcap [--clean]
  python -m meterguard replay capture.pcap --key-file site.key --out out/
  python -m meterguard verify out/evidence.json --key-file site.key
"""
from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import __version__, modbus, sensor
from .engine import Ledger, MeterAnalyser, build_pack, iso, verify_pack
from .report import build_pdf


def _key_from_file(path: str | Path | None) -> bytes:
    if path is None:
        return secrets.token_bytes(32)
    file = Path(path)
    if not file.exists():
        return secrets.token_bytes(32)
    text = file.read_text().strip()
    try:
        return bytes.fromhex(text)
    except ValueError:
        return text.encode()


def analyse_capture(
    pcap_path: str | Path,
    key: bytes,
    meter_id: str = "FLOW-01",
    source_label: str | None = None,
    generated_at: str | None = None,
    frozen_after: int = 5,
    factor_tolerance_pct: float = 0.05,
    offline_after_s: float = 1.0,
) -> dict:
    """Read a saved capture and return a sealed evidence pack."""
    path = Path(pcap_path)
    exchanges = sensor.analyse_pcap(path)
    analyser = MeterAnalyser(
        meter_id=meter_id,
        frozen_after=frozen_after,
        factor_tolerance_pct=factor_tolerance_pct,
        offline_after_s=offline_after_s,
    )
    ledger = Ledger(key, meter_id)
    for ex in exchanges:
        alerts = analyser.process(ex)
        if analyser.readings and analyser.readings[-1].get("time") == iso(ex.time):
            reading = analyser.readings[-1]
            if not ledger.entries or ledger.entries[-1].get("kind") != "reading" or ledger.entries[-1].get("time") != reading["time"]:
                ledger.add_reading(reading)
        for alert in alerts:
            ledger.add_alert(alert)
    end_time = analyser.last_time
    analyser.finish(end_time)
    for alert in analyser.alerts:
        if not any(entry.get("kind") == "alert" and entry.get("message") == alert.message for entry in ledger.entries):
            ledger.add_alert(alert)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    source = {
        "label": source_label or path.name,
        "sha256": digest,
        "bytes": path.stat().st_size,
        "packets": len(sensor.read_pcap(path)),
        "sensor": "MeterGuard passive tap (read-only)",
        "protocol": "Modbus TCP",
        "port": 502,
    }
    return build_pack(ledger, analyser, source, generated_at=generated_at or iso(datetime.now(timezone.utc).timestamp()))


def write_outputs(pack: dict, out_dir: str | Path, dashboard_path: str | Path | None = None) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    meter = pack.get("meter_id", "METER-01")
    evidence = out / f"meterguard-evidence-{meter}.json"
    pdf = out / f"meterguard-evidence-{meter}.pdf"
    evidence.write_text(json.dumps(pack, indent=2), encoding="utf-8")
    pdf.write_bytes(build_pdf(pack))
    result = {"evidence": str(evidence), "pdf": str(pdf)}
    if dashboard_path is not None:
        readings = pack.get("readings") or []
        step = max(1, len(readings) // 80)
        dashboard = {
            "generated_at": pack.get("generated_at"),
            "meter_id": meter,
            "source": pack.get("source"),
            "summary": pack.get("summary"),
            "alerts": pack.get("alerts"),
            "readings": readings[::step][-80:],
            "chain": pack.get("chain"),
            "signature": pack.get("signature"),
            "register_map": [
                {"key": f.key, "label": f.label, "address": f.address, "count": f.count, "unit": f.unit}
                for f in modbus.DEFAULT_PROFILE
            ],
            "rules": [
                {"code": "METER_FACTOR_WRITE", "severity": "CRITICAL", "meaning": "A write to the meter factor was seen on the wire."},
                {"code": "TOTALIZER_WRITE", "severity": "CRITICAL", "meaning": "A write to the totalizer was seen on the wire."},
                {"code": "TOTALIZER_RESET", "severity": "CRITICAL", "meaning": "The totalizer fell to zero or near zero."},
                {"code": "TOTALIZER_DROP", "severity": "CRITICAL", "meaning": "The totalizer fell without a flow reason."},
                {"code": "CONFIG_WRITE", "severity": "HIGH", "meaning": "A write to a metering register was seen on the wire."},
                {"code": "METER_FACTOR_CHANGE", "severity": "HIGH", "meaning": "The meter factor moved more than the allowed tolerance."},
                {"code": "SOURCE_ALARM", "severity": "HIGH", "meaning": "The meter raised one of its own alarm bits."},
                {"code": "REVERSE_FLOW", "severity": "HIGH", "meaning": "The flow rate went negative."},
                {"code": "METER_OFFLINE", "severity": "HIGH", "meaning": "The meter stopped answering."},
                {"code": "METER_EXCEPTION", "severity": "HIGH", "meaning": "The meter refused a request."},
                {"code": "FROZEN_READING", "severity": "MEDIUM", "meaning": "The flow rate stayed at one value while the meter kept answering."},
                {"code": "FLOW_SPIKE", "severity": "MEDIUM", "meaning": "The flow rate jumped in one poll."},
                {"code": "CLOCK_DRIFT", "severity": "MEDIUM", "meaning": "The meter clock is away from the sensor clock."},
            ],
        }
        Path(dashboard_path).parent.mkdir(parents=True, exist_ok=True)
        Path(dashboard_path).write_text(json.dumps(dashboard, indent=2), encoding="utf-8")
        result["dashboard"] = str(dashboard_path)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="meterguard", description="Read-only metering watch for oil facilities.")
    parser.add_argument("--version", action="version", version=f"MeterGuard {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    rig_cmd = sub.add_parser("rig", help="Run the Modbus TCP test rig and save a capture.")
    rig_cmd.add_argument("--out", default="out/rig-capture.pcap")
    rig_cmd.add_argument("--clean", action="store_true", help="Run without the tamper script.")
    rig_cmd.add_argument("--port", type=int, default=502)
    rig_cmd.add_argument("--iface", default="lo")
    rig_cmd.add_argument("--interval", type=float, default=0.1)
    rig_cmd.add_argument("--polls", type=int, default=42)

    replay = sub.add_parser("replay", help="Analyse a saved capture and write the pack, PDF and dashboard data.")
    replay.add_argument("pcap")
    replay.add_argument("--key-file", default=None)
    replay.add_argument("--key", default=None, help=argparse.SUPPRESS)
    replay.add_argument("--meter", default="FLOW-01")
    replay.add_argument("--label", default=None)
    replay.add_argument("--out", default="out")
    replay.add_argument("--dashboard", default=None)

    verify = sub.add_parser("verify", help="Check the signature and chain of an evidence pack.")
    verify.add_argument("pack")
    verify.add_argument("--key-file", default=None)

    args = parser.parse_args(argv)

    if args.command == "rig":
        from . import rig

        result = rig.run_rig(
            args.out,
            tamper=not args.clean,
            interval=args.interval,
            polls=args.polls,
            port=args.port,
            iface=args.iface,
        )
        print(json.dumps(result, indent=2))
        return 0

    if args.command == "replay":
        key_file = Path(args.key_file) if args.key_file else Path(args.out) / "site.key"
        if args.key:
            key = bytes.fromhex(args.key)
        else:
            key = _key_from_file(key_file)
            if not key_file.exists():
                key_file.parent.mkdir(parents=True, exist_ok=True)
                key_file.write_text(key.hex() + "\n", encoding="utf-8")
                print(f"New site key written to {key_file}. Keep this file private.")
        pack = analyse_capture(args.pcap, key, meter_id=args.meter, source_label=args.label)
        out = Path(args.out)
        dashboard = args.dashboard or str(out / "meterguard-dashboard.json")
        files = write_outputs(pack, out, dashboard_path=dashboard)
        summary = pack["summary"]
        print(f"Exchanges {summary['exchanges']}, readings {summary['readings']}, alerts {summary['alerts']}")
        for alert in pack["alerts"]:
            print(f"  [{alert['severity']}] {alert['time']} {alert['code']}: {alert['message']}")
        print(f"Chain intact: {pack['chain']['intact']}  rows: {pack['chain']['rows']}")
        for name, path in files.items():
            print(f"{name}: {path}")
        return 0

    if args.command == "verify":
        pack = json.loads(Path(args.pack).read_text(encoding="utf-8"))
        key_file = Path(args.key_file) if args.key_file else Path(args.pack).parent / "site.key"
        if not key_file.exists():
            print("FAIL: no site key file found. Pass --key-file.")
            return 1
        key = _key_from_file(key_file)
        verdict = verify_pack(pack, key)
        print(("PASS: " if verdict["ok"] else "FAIL: ") + verdict["detail"])
        return 0 if verdict["ok"] else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
