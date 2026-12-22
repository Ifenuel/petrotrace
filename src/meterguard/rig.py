"""A Modbus TCP test rig for MeterGuard.

A small flow computer answers polls from a small control room client on the
loopback interface, while the MeterGuard tap copies the frames. The rig can
run a clean day or a tamper script. The tests and the demo capture both use
this real Modbus TCP traffic. It is a test rig, not field data.
"""
from __future__ import annotations

import socket
import struct
import threading
import time
from datetime import datetime, timezone

from . import modbus, sensor
from .modbus import READ_COUNT, READ_START

UNIT_ID = 1


class FlowComputer:
    """A flow computer that stores its values in Modbus registers."""

    def __init__(self, host: str = "127.0.0.1", port: int = 502, interval: float = 0.12):
        self.host = host
        self.port = port
        self.interval = interval
        self.lock = threading.Lock()
        self.regs = [0] * READ_COUNT
        self.flow = 120.5
        self.counting = True
        self.alive = True
        self.ready = threading.Event()
        self.stop_event = threading.Event()
        self.polls = 0
        self.totalizer_m3 = 10_000.0
        self.totalizer_centi = 1_000_000
        self._write_values()

    def _write_values(self) -> None:
        ba, bb = modbus.encode_float32(self.flow)
        self.regs[0:2] = [ba, bb]
        self.regs[2:4] = modbus.encode_float32(1450.0)
        self.regs[4:6] = modbus.encode_float32(38.2)
        self.regs[6:8] = modbus.encode_float32(1.0)
        self.regs[8:10] = modbus.encode_uint32(self.totalizer_centi)
        now = datetime.now(timezone.utc)
        self.regs[12:17] = [now.year, now.month, now.day, now.hour, now.minute]
        self.regs[18] = 0x4A1B

    def set_float(self, address: int, value: float) -> None:
        a, b = modbus.encode_float32(value)
        self.regs[address : address + 2] = [a, b]

    def set_totalizer(self, m3: float) -> None:
        self.totalizer_m3 = float(m3)
        self.totalizer_centi = int(round(self.totalizer_m3 * 100))
        self.regs[8:10] = modbus.encode_uint32(self.totalizer_centi)

    def set_clock_minutes_ago(self, minutes: int) -> None:
        from datetime import timedelta

        then = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        self.regs[12:17] = [then.year, then.month, then.day, then.hour, then.minute]

    def read(self, start: int, count: int) -> list[int]:
        self.polls += 1
        if self.counting:
            self.totalizer_m3 += self.flow / 3600.0 * self.interval
            self.totalizer_centi = int(round(self.totalizer_m3 * 100))
            self.regs[8:10] = modbus.encode_uint32(self.totalizer_centi)
        return list(self.regs[start : start + count])

    def write(self, address: int, values: list[int]) -> None:
        for offset, value in enumerate(values):
            if 0 <= address + offset < READ_COUNT:
                self.regs[address + offset] = value & 0xFFFF
        if address <= 8 < address + len(values) and len(values) >= 2:
            self.totalizer_centi = modbus.decode_uint32(self.regs, 8)
            self.totalizer_m3 = self.totalizer_centi / 100.0
        if address <= 0 < address + len(values):
            self.flow = modbus.decode_float32(self.regs, 0)

    def _handle(self, conn: socket.socket) -> None:
        buffer = b""
        conn.settimeout(0.5)
        try:
            while not self.stop_event.is_set():
                try:
                    chunk = conn.recv(4096)
                except socket.timeout:
                    continue
                if not chunk:
                    break
                buffer += chunk
                frames, buffer = modbus.split_stream(buffer)
                for txid, unit, pdu in frames:
                    request = modbus.decode_request(pdu)
                    if request is None:
                        continue
                    if not self.alive:
                        continue  # The meter stops answering, like a cut cable.
                    self.lock.acquire()
                    try:
                        if request["kind"] == "read":
                            values = self.read(request["start"], request["count"])
                            reply = modbus.read_response(txid, unit, values, request["fc"])
                        elif request["kind"] == "write_single":
                            self.write(request["address"], request["values"])
                            reply = modbus.write_single(txid, unit, request["address"], request["values"][0])
                        elif request["kind"] == "write_multiple":
                            self.write(request["address"], request["values"])
                            reply = modbus.write_multiple_response(txid, unit, request["address"], len(request["values"]))
                        else:
                            reply = modbus.exception_response(txid, unit, request["fc"], 1)
                    finally:
                        self.lock.release()
                    conn.sendall(reply)
        except OSError:
            pass
        finally:
            conn.close()

    def serve(self) -> None:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, self.port))
        srv.listen(8)
        srv.settimeout(0.25)
        self.ready.set()
        try:
            while not self.stop_event.is_set():
                try:
                    conn, _ = srv.accept()
                except socket.timeout:
                    continue
                threading.Thread(target=self._handle, args=(conn,), daemon=True).start()
        finally:
            srv.close()


def _read_once(sock: socket.socket, txid: int, expect_response: bool = True) -> bytes | None:
    sock.sendall(modbus.read_request(txid, UNIT_ID, READ_START, READ_COUNT))
    if not expect_response:
        return None
    sock.settimeout(0.35)
    try:
        return sock.recv(4096)
    except socket.timeout:
        return None


def _write_factor(host: str, port: int, value: float) -> None:
    """An unauthorised write, the kind an attacker or a careless hand sends."""
    sock = socket.create_connection((host, port), timeout=1.0)
    try:
        sock.sendall(modbus.write_multiple(9001, UNIT_ID, 6, modbus.encode_float32(value)))
        sock.settimeout(0.5)
        try:
            sock.recv(256)
        except socket.timeout:
            pass
    finally:
        sock.close()


def run_rig(
    pcap_path,
    tamper: bool = True,
    interval: float = 0.1,
    polls: int = 42,
    host: str = "127.0.0.1",
    port: int = 502,
    iface: str = "lo",
    meter_id: str = "FLOW-01",
    verbose: bool = True,
):
    """Run the rig, copy the frames to a pcap file, and return a run report."""
    server = FlowComputer(host=host, port=port, interval=interval)
    server_thread = threading.Thread(target=server.serve, daemon=True)
    server_thread.start()
    if not server.ready.wait(3):
        raise RuntimeError(f"The test flow computer could not listen on port {port}.")

    stop_capture = threading.Event()
    captured: dict = {}

    def tap():
        captured["packets"] = sensor.capture_live(iface, port, duration=60.0, pcap_path=pcap_path, stop_event=stop_capture)

    capture_thread = threading.Thread(target=tap, daemon=True)
    capture_thread.start()
    time.sleep(0.15)

    client = socket.create_connection((host, port), timeout=1.0)
    plan = {
        5: ("factor_write", 0.985),
        11: ("totalizer_reset", None),
        16: ("alarm", 0x01),
        21: ("clock", 120),
        26: ("freeze", None),
        34: ("offline", None),
    }
    steps_seen: list[str] = []
    start = time.time()
    try:
        for poll in range(1, polls + 1):
            action = plan.get(poll) if tamper else None
            if action:
                kind, value = action
                steps_seen.append(f"{kind} at poll {poll}")
                if kind == "factor_write":
                    _write_factor(host, port, value)
                elif kind == "totalizer_reset":
                    with server.lock:
                        server.set_totalizer(0.0)
                elif kind == "alarm":
                    server.regs[10] = value
                elif kind == "clock":
                    server.set_clock_minutes_ago(value)
                elif kind == "freeze":
                    with server.lock:
                        server.counting = False
                elif kind == "offline":
                    server.alive = False
            _read_once(client, txid=poll)
            target = start + poll * interval
            time.sleep(max(0.0, target - time.time()))
    finally:
        client.close()
        time.sleep(0.25)
        stop_capture.set()
        capture_thread.join(timeout=5)
        server.stop_event.set()
        server_thread.join(timeout=2)

    if verbose:
        print(f"Rig capture: {pcap_path}  packets={len(captured.get('packets') or [])}  polls={polls}")
        if steps_seen:
            print("Tamper script: " + "; ".join(steps_seen))
    return {"pcap": str(pcap_path), "packets": len(captured.get("packets") or []), "polls": server.polls, "steps": steps_seen}
