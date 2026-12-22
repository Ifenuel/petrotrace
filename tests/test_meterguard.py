"""Tests for MeterGuard: decoder, passive capture, rules, signed log, report."""
from __future__ import annotations

import json
import os
import secrets
import socket
import struct
from datetime import datetime, timezone

import pytest

from meterguard import cli, engine, modbus, report, rig, sensor
from meterguard.engine import Ledger, MeterAnalyser, chain_balance, verify_pack

CLIENT = ("10.20.0.5", 51000)
SERVER = ("10.20.0.9", 502)
UNIT = 1


def _frame(src, sport, dst, dport, seq, payload, flags=0x18):
    eth = b"\x00" * 12 + struct.pack(">H", 0x0800)
    total = 20 + 20 + len(payload)
    ip = struct.pack(">BBHHHBBH4s4s", 0x45, 0, total, 1, 0, 64, 6, 0, socket.inet_aton(src), socket.inet_aton(dst))
    tcp = struct.pack(">HHIIBBHHH", sport, dport, seq, 0, 0x50, flags, 65535, 0, 0)
    return eth + ip + tcp + payload


class FakeWire:
    """Builds a real pcap file with Ethernet, IP, TCP and Modbus TCP bytes."""

    def __init__(self):
        self.packets = []
        self.client_seq = 1000
        self.server_seq = 5000
        self.to_server = False
        self.ts = 1_800_000_000.0

    def _send(self, direction, payload, flags=0x18):
        self.ts += 0.25
        if direction == "to_server":
            frame = _frame(CLIENT[0], CLIENT[1], SERVER[0], SERVER[1], self.client_seq, payload, flags)
            self.client_seq += len(payload)
        else:
            frame = _frame(SERVER[0], SERVER[1], CLIENT[0], CLIENT[1], self.server_seq, payload, flags)
            self.server_seq += len(payload)
        self.packets.append((self.ts, frame, 1))

    def open(self):
        self._send("to_server", b"", 0x02)
        self.client_seq += 1
        self._send("from_server", b"", 0x12)
        self.server_seq += 1

    def exchange(self, request: bytes, response: bytes | None):
        self._send("to_server", request)
        if response is not None:
            self._send("from_server", response)

    def save(self, path):
        sensor.write_pcap(path, self.packets)
        return path


class FakeMeter:
    def __init__(self):
        self.regs = [0] * modbus.READ_COUNT
        self.m3 = 10_000.0
        self.flow = 120.5
        self.counting = True
        self.alive = True
        self.set_float(0, self.flow)
        self.set_float(2, 1450.0)
        self.set_float(4, 38.2)
        self.set_float(6, 1.0)
        now = datetime.fromtimestamp(1_800_000_011, tz=timezone.utc)
        self.regs[12:17] = [now.year, now.month, now.day, now.hour, now.minute]
        self.regs[18] = 0x4A1B

    def set_float(self, address, value):
        self.regs[address : address + 2] = modbus.encode_float32(value)

    def tick(self):
        if self.counting:
            self.m3 += self.flow / 3600.0 * 0.25
        self.regs[8:10] = modbus.encode_uint32(int(round(self.m3 * 100)))


def _build(path, tamper: bool):
    wire = FakeWire()
    wire.open()
    meter = FakeMeter()
    polls = 36 if tamper else 12
    for poll in range(1, polls + 1):
        if tamper:
            if poll == 4:
                new_factor = 0.985
                request = modbus.write_multiple(900, UNIT, 6, modbus.encode_float32(new_factor))
                wire.exchange(request, modbus.write_multiple_response(900, UNIT, 6, 2))
                meter.set_float(6, new_factor)
            if poll == 10:
                meter.m3 = 0.0
            if poll == 14:
                meter.regs[10] = 0x01
            if poll == 18:
                earlier = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
                meter.regs[12:17] = [earlier.year, earlier.month, earlier.day, earlier.hour, earlier.minute]
            if poll == 22:
                meter.counting = False
            if poll == 32:
                meter.alive = False
        meter.tick()
        request = modbus.read_request(poll, UNIT, modbus.READ_START, modbus.READ_COUNT)
        response = modbus.read_response(poll, UNIT, list(meter.regs)) if meter.alive else None
        wire.exchange(request, response)
    return wire.save(path)


def test_decode_values_reads_float_and_totalizer():
    regs = [0] * modbus.READ_COUNT
    regs[0:2] = modbus.encode_float32(125.5)
    regs[6:8] = modbus.encode_float32(1.0)
    regs[8:10] = modbus.encode_uint32(1_234_567)
    values = modbus.decode_values(regs, 0)
    assert values["flow_rate"] == 125.5
    assert values["meter_factor"] == 1.0
    assert values["totalizer"] == pytest.approx(12345.67)


def test_split_stream_handles_partial_and_stuck_bytes():
    frame = modbus.read_request(7, 1, 0, 20)
    frames, tail = modbus.split_stream(frame[:5])
    assert frames == [] and tail == frame[:5]
    frames, tail = modbus.split_stream(frame[:5] + frame[5:] + frame)
    assert len(frames) == 2 and tail == b""
    assert frames[0][0] == 7


def test_reassembler_reorders_out_of_order_segments():
    reass = sensor.Reassembler()
    base = dict(time=0.0, src_ip="10.0.0.1", dst_ip="10.0.0.2", src_port=1, dst_port=502, flags=0x18)
    first = sensor.TcpPacket(seq=100, payload=b"AAAA", **base)
    assert reass.feed(first) == [b"AAAA"]
    second = sensor.TcpPacket(seq=108, payload=b"CCCC", **base)
    assert reass.feed(second) == []
    third = sensor.TcpPacket(seq=104, payload=b"BBBB", **base)
    chunks = reass.feed(third)
    assert b"".join(chunks) == b"BBBBCCCC"


def test_clean_capture_raises_no_alert(tmp_path):
    pcap = _build(tmp_path / "clean.pcap", tamper=False)
    key = secrets.token_bytes(32)
    pack = cli.analyse_capture(pcap, key, meter_id="FLOW-CLEAN")
    assert pack["alerts"] == []
    assert pack["summary"]["readings"] == 12
    assert pack["summary"]["totalizer"]["delta_m3"] > 0
    assert pack["chain"]["intact"] is True
    assert verify_pack(pack, key)["ok"] is True
    # A different key fails the signature.
    assert verify_pack(pack, secrets.token_bytes(32))["signature_ok"] is False


def test_tamper_capture_raises_every_rule(tmp_path):
    pcap = _build(tmp_path / "tamper.pcap", tamper=True)
    key = secrets.token_bytes(32)
    pack = cli.analyse_capture(pcap, key, meter_id="FLOW-TAMPER")
    codes = [alert["code"] for alert in pack["alerts"]]
    for expected in [
        "METER_FACTOR_WRITE",
        "METER_FACTOR_CHANGE",
        "TOTALIZER_RESET",
        "SOURCE_ALARM",
        "CLOCK_DRIFT",
        "FROZEN_READING",
        "METER_OFFLINE",
    ]:
        assert expected in codes, expected
    assert codes.count("FROZEN_READING") == 1
    assert pack["summary"]["by_severity"]["CRITICAL"] >= 2
    assert pack["chain"]["intact"] is True
    assert verify_pack(pack, key)["ok"] is True
    # Change one alert message in the signed log: the chain breaks at that entry.
    changed = json.loads(json.dumps(pack))
    for entry in changed["entries"]:
        if entry["kind"] == "alert":
            entry["message"] = "nothing to see"
            break
    verdict = verify_pack(changed, key)
    assert verdict["chain_ok"] is False
    assert verdict["ok"] is False
    # Change the signature only: the signature check fails.
    changed = json.loads(json.dumps(pack))
    changed["signature"] = "0" * 64
    verdict = verify_pack(changed, key)
    assert verdict["signature_ok"] is False


def test_evidence_pdf_is_a_branded_document(tmp_path):
    pcap = _build(tmp_path / "tamper.pcap", tamper=True)
    key = secrets.token_bytes(32)
    pack = cli.analyse_capture(pcap, key, meter_id="FLOW-01")
    files = cli.write_outputs(pack, tmp_path / "out", dashboard_path=tmp_path / "out" / "dash.json")
    key_file = tmp_path / "out" / "site.key"
    key_file.write_text(key.hex())
    pdf = open(files["pdf"], "rb").read()
    assert pdf[:5] == b"%PDF-"
    assert len(pdf) > 10_000
    text = __import__("pdfplumber").open(files["pdf"]).pages[0].extract_text()
    assert "MeterGuard" in text
    assert "Summary in plain words" in text
    dashboard = json.loads((tmp_path / "out" / "dash.json").read_text())
    assert dashboard["summary"]["alerts"] == len(pack["alerts"])
    assert dashboard["source"]["sha256"] == pack["source"]["sha256"]
    verdict = cli.main(["verify", files["evidence"], "--key-file", str(key_file)])
    assert verdict == 0


def test_chain_balance_finds_the_leak_point():
    result = chain_balance(
        [
            {"stage": "flow station", "name": "Flow station A", "opening": 1000, "closing": 1100, "unit": "m3"},
            {"stage": "pipeline", "name": "Pipeline A-B", "opening": 5000, "closing": 5099.9, "unit": "m3"},
            {"stage": "terminal", "name": "Terminal tank 2", "opening": 0, "closing": 98.5, "unit": "m3"},
            {"stage": "dispenser", "name": "Station dispenser 1", "opening": 0, "closing": 98.5, "unit": "m3"},
        ],
        tolerance_pct=0.25,
        price_ngn_per_bbl=70000,
    )
    assert result["links"][0]["over_tolerance"] is False
    assert result["links"][1]["over_tolerance"] is True
    assert result["links"][1]["variance_m3"] == pytest.approx(1.4)
    assert result["total_variance_m3"] == pytest.approx(1.5)
    assert result["exposure_ngn"] > 0


def test_chain_balance_converts_barrels():
    result = chain_balance(
        [
            {"stage": "flow station", "name": "A", "opening": 0, "closing": 100, "unit": "bbl"},
            {"stage": "terminal", "name": "B", "opening": 0, "closing": 100, "unit": "m3"},
        ]
    )
    assert result["points"][0]["moved_m3"] == pytest.approx(100 * 6.28981)
    assert result["links"][0]["over_tolerance"] is True


def _can_sniff() -> bool:
    if not hasattr(socket, "AF_PACKET"):
        return False
    try:
        sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x0003))
        sock.bind(("lo", 0))
        sock.close()
        return True
    except OSError:
        return False


@pytest.mark.skipif(not _can_sniff(), reason="Live tap needs Linux raw sockets.")
def test_live_rig_capture_end_to_end(tmp_path):
    pcap = tmp_path / "rig.pcap"
    result = rig.run_rig(pcap, tamper=True, interval=0.03, polls=42, port=1502, iface="lo", verbose=False)
    assert result["packets"] > 20
    key = secrets.token_bytes(32)
    pack = cli.analyse_capture(pcap, key, meter_id="FLOW-RIG", offline_after_s=0.2)
    codes = [alert["code"] for alert in pack["alerts"]]
    for expected in ["METER_FACTOR_WRITE", "TOTALIZER_RESET", "SOURCE_ALARM", "METER_OFFLINE"]:
        assert expected in codes, (expected, codes)
    assert pack["summary"]["readings"] >= 20
    assert pack["chain"]["intact"] is True
    assert verify_pack(pack, key)["ok"] is True
    assert report.build_pdf(pack)[:5] == b"%PDF-"
