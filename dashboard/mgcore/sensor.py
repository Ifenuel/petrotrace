"""Passive capture for MeterGuard.

The sensor copies frames from a switch span port or a network tap. It never
opens a Modbus connection and never sends a packet to the facility network.
It can also read a saved .pcap file, which is how the test rig is checked.
"""
from __future__ import annotations

import socket
import struct
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import modbus

PCAP_MAGIC_US = 0xA1B2C3D4
PCAP_MAGIC_NS = 0xA1B23C4D


@dataclass
class TcpPacket:
    time: float
    src_ip: str
    dst_ip: str
    src_port: int
    dst_port: int
    seq: int
    flags: int
    payload: bytes


def _ip(raw: bytes) -> str:
    return ".".join(str(b) for b in raw)


def parse_tcp_packet(data: bytes, linktype: int = 1) -> TcpPacket | None:
    """Read an IPv4 TCP packet from an Ethernet or raw IP frame."""
    if linktype == 1:
        if len(data) < 14:
            return None
        ethertype = struct.unpack(">H", data[12:14])[0]
        offset = 14
        if ethertype == 0x8100 and len(data) >= 18:
            ethertype = struct.unpack(">H", data[16:18])[0]
            offset = 18
        if ethertype != 0x0800:
            return None
    elif linktype == 101:
        offset = 0
    else:
        return None
    if len(data) < offset + 20:
        return None
    version = data[offset] >> 4
    if version != 4:
        return None
    ihl = (data[offset] & 0x0F) * 4
    if ihl < 20 or len(data) < offset + ihl:
        return None
    if data[offset + 9] != 6:  # TCP
        return None
    total_length = struct.unpack(">H", data[offset + 2 : offset + 4])[0]
    src_ip = _ip(data[offset + 12 : offset + 16])
    dst_ip = _ip(data[offset + 16 : offset + 20])
    tcp_at = offset + ihl
    if len(data) < tcp_at + 20:
        return None
    src_port, dst_port, seq = struct.unpack(">HHI", data[tcp_at : tcp_at + 8])
    data_offset = (data[tcp_at + 12] >> 4) * 4
    if data_offset < 20 or len(data) < tcp_at + data_offset:
        return None
    flags = data[tcp_at + 13]
    payload_start = tcp_at + data_offset
    end = min(len(data), offset + total_length if total_length else len(data))
    payload = bytes(data[payload_start:end]) if end > payload_start else b""
    return TcpPacket(0.0, src_ip, dst_ip, src_port, dst_port, seq, flags, payload)


def read_pcap_bytes(raw: bytes, max_packets: int | None = None) -> list[tuple[float, bytes, int]]:
    """Return (timestamp, frame bytes, linktype) for each packet in pcap bytes."""
    if len(raw) < 24:
        raise ValueError("This file is not a classic pcap capture. Export the capture as a pcap file and try again.")
    magic_bytes = raw[:4]
    if magic_bytes == b"\x0a\x0d\x0d\x0a":
        raise ValueError("This is a pcapng file. Open it in Wireshark and save it as Wireshark/tcpdump pcap (not pcapng), then upload it again.")
    if magic_bytes in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1"):
        endian = "<"
        nano = magic_bytes == b"\x4d\x3c\xb2\xa1"
    elif magic_bytes in (b"\xa1\xb2\xc3\xd4", b"\xa1\xb2\x3c\x4d"):
        endian = ">"
        nano = magic_bytes == b"\xa1\xb2\x3c\x4d"
    else:
        raise ValueError("This file is not a classic pcap capture. Export the capture from Wireshark as Wireshark/tcpdump pcap and try again.")
    linktype = struct.unpack(endian + "I", raw[20:24])[0]
    packets: list[tuple[float, bytes, int]] = []
    i = 24
    while i + 16 <= len(raw):
        if max_packets is not None and len(packets) >= max_packets:
            raise ValueError(f"This capture has more than {max_packets:,} packets. Trim it to a few minutes of polling and try again.")
        ts_sec, ts_frac, incl_len, _orig = struct.unpack(endian + "IIII", raw[i : i + 16])
        i += 16
        if i + incl_len > len(raw):
            break
        frame = raw[i : i + incl_len]
        i += incl_len
        ts = ts_sec + ts_frac / (1e9 if nano else 1e6)
        packets.append((ts, frame, linktype))
    return packets


def read_pcap(path: str | Path) -> list[tuple[float, bytes, int]]:
    """Return (timestamp, frame bytes, linktype) for each packet in a pcap file."""
    return read_pcap_bytes(Path(path).read_bytes())


class Reassembler:
    """Put TCP segments back in order for each direction of each connection."""

    def __init__(self) -> None:
        self.next_seq: dict[tuple, int] = {}
        self.pending: dict[tuple, dict[int, bytes]] = {}
        self.stream_tail: dict[tuple, bytes] = {}

    def feed(self, pkt: TcpPacket) -> list[bytes]:
        key = (pkt.src_ip, pkt.src_port, pkt.dst_ip, pkt.dst_port)
        if pkt.flags & 0x02:  # SYN starts a new stream
            self.next_seq[key] = pkt.seq + 1
            self.pending[key] = {}
            self.stream_tail[key] = b""
            if not pkt.payload:
                return []
        if not pkt.payload:
            return []
        if key not in self.next_seq:
            self.next_seq[key] = pkt.seq
            self.pending[key] = {}
            self.stream_tail[key] = b""
        expected = self.next_seq[key]
        seq = pkt.seq
        payload = pkt.payload
        if seq < expected:
            skip = expected - seq
            if skip >= len(payload):
                return []
            payload = payload[skip:]
            seq = expected
        if seq > expected:
            self.pending[key][seq] = payload
            return []
        chunks = [payload]
        expected += len(payload)
        queue = self.pending[key]
        while expected in queue:
            nxt = queue.pop(expected)
            chunks.append(nxt)
            expected += len(nxt)
        self.next_seq[key] = expected
        return chunks


@dataclass
class Exchange:
    """One request seen on the wire and the response that followed it."""

    time: float
    client: str
    server: str
    request: dict
    response: dict | None = None
    request_time: float = 0.0
    response_time: float | None = None


def frames_from_packets(packets: list[tuple[float, bytes, int]]) -> list[tuple[float, str, int, str, int, bytes]]:
    """Turn captured packets into (time, src, sport, dst, dport, pdu) Modbus frames."""
    reass = Reassembler()
    streams: dict[tuple, bytes] = {}
    frames: list[tuple[float, str, int, str, int, bytes]] = []
    for ts, frame, linktype in packets:
        pkt = parse_tcp_packet(frame, linktype)
        if pkt is None:
            continue
        pkt.time = ts
        key = (pkt.src_ip, pkt.src_port, pkt.dst_ip, pkt.dst_port)
        chunks = reass.feed(pkt)
        if not chunks:
            continue
        tail = streams.get(key, b"") + b"".join(chunks)
        parsed, tail = modbus.split_stream(tail)
        streams[key] = tail
        for txid, unit, pdu in parsed:
            frames.append((ts, pkt.src_ip, pkt.src_port, pkt.dst_ip, pkt.dst_port, pdu))
    return frames


def exchanges_from_frames(frames: list[tuple[float, str, int, str, int, bytes]]) -> list[Exchange]:
    """Pair each request with its response, using the server side and order."""
    exchanges: list[Exchange] = []
    # Open requests keyed by the server side that will answer them.
    waiting: dict[tuple[str, int], list[Exchange]] = {}
    for ts, src, sport, dst, dport, pdu in frames:
        server_key = (src, sport)
        if modbus.looks_like_request(pdu):
            decoded = modbus.decode_request(pdu)
            if decoded is None:
                continue
            # A write acknowledgement has the same bytes as its request. If a
            # request is open for this server side, this frame is the answer.
            queue = waiting.get(server_key)
            if queue and decoded["kind"] in ("write_single", "write_multiple", "mask_write"):
                ex = queue.pop(0)
                ex.response = {"kind": "write_ack", "fc": decoded["fc"], "address": decoded["address"], "values": decoded["values"]}
                ex.response_time = ts
                continue
            ex = Exchange(time=ts, client=f"{src}:{sport}", server=f"{dst}:{dport}", request=decoded, request_time=ts)
            exchanges.append(ex)
            waiting.setdefault((dst, dport), []).append(ex)
            continue
        decoded = modbus.decode_response(pdu)
        if decoded is None:
            continue
        queue = waiting.get(server_key)
        if queue:
            ex = queue.pop(0)
            if ex.response is None:
                ex.response = decoded
                ex.response_time = ts
    return exchanges


def analyse_pcap(path: str | Path) -> list[Exchange]:
    return exchanges_from_frames(frames_from_packets(read_pcap(path)))


def analyse_pcap_bytes(raw: bytes) -> list[Exchange]:
    return exchanges_from_frames(frames_from_packets(read_pcap_bytes(raw)))


def capture_live(
    iface: str,
    port: int,
    duration: float,
    pcap_path: str | Path | None = None,
    stop_event=None,
) -> list[tuple[float, bytes, int]]:
    """Copy matching frames for a set time. Sends nothing."""
    keep: list[tuple[float, bytes, int]] = []
    sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x0003))
    sock.bind((iface, 0))
    sock.settimeout(0.25)
    deadline = time.time() + duration
    try:
        while time.time() < deadline and not (stop_event is not None and stop_event.is_set()):
            try:
                frame = sock.recv(65535)
            except socket.timeout:
                continue
            pkt = parse_tcp_packet(frame, 1)
            if pkt is None or (pkt.src_port != port and pkt.dst_port != port):
                continue
            keep.append((time.time(), bytes(frame), 1))
    finally:
        sock.close()
    if pcap_path is not None:
        write_pcap(pcap_path, keep)
    return keep


def write_pcap(path: str | Path, packets: list[tuple[float, bytes, int]], linktype: int = 1) -> None:
    out = bytearray()
    out += struct.pack("<IHHiIII", PCAP_MAGIC_US, 2, 4, 0, 0, 65535, linktype)
    for ts, frame, _ in packets:
        sec = int(ts)
        usec = int((ts - sec) * 1_000_000)
        out += struct.pack("<IIII", sec, usec, len(frame), len(frame))
        out += frame
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(bytes(out))
