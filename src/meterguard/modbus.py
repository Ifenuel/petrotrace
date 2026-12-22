"""Modbus TCP decoding for MeterGuard.

MeterGuard never sends a Modbus message. This module only turns bytes that
were already on the wire into readable values, so the sensor can compare each
reading with the one before it.
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass

EXCEPTION = 0x80


@dataclass(frozen=True)
class Field:
    key: str
    address: int
    count: int
    kind: str  # "float32" or "uint32" or "uint16"
    scale: float
    unit: str
    label: str


# A common flow computer layout (holding registers, zero-based addresses).
# Flow computers from different vendors use their own maps. A site profile is
# a small table like this one, so MeterGuard can be fitted to any meter.
DEFAULT_PROFILE: tuple[Field, ...] = (
    Field("flow_rate", 0, 2, "float32", 1.0, "m3/h", "Flow rate"),
    Field("pressure", 2, 2, "float32", 1.0, "kPa", "Static pressure"),
    Field("temperature", 4, 2, "float32", 1.0, "degC", "Temperature"),
    Field("meter_factor", 6, 2, "float32", 1.0, "", "Meter factor"),
    Field("totalizer", 8, 2, "uint32", 0.01, "m3", "Totalizer volume"),
    Field("alarm_word", 10, 1, "uint16", 1.0, "", "Source alarm word"),
    Field("clock_year", 12, 1, "uint16", 1.0, "", "Clock year"),
    Field("clock_month", 13, 1, "uint16", 1.0, "", "Clock month"),
    Field("clock_day", 14, 1, "uint16", 1.0, "", "Clock day"),
    Field("clock_hour", 15, 1, "uint16", 1.0, "", "Clock hour"),
    Field("clock_minute", 16, 1, "uint16", 1.0, "", "Clock minute"),
    Field("config_crc", 18, 1, "uint16", 1.0, "", "Configuration checksum"),
)
DEFAULT_PROFILE = tuple(sorted(DEFAULT_PROFILE, key=lambda f: f.address))
READ_START = 0
READ_COUNT = 20

ALARM_BITS = {
    0: "low flow",
    1: "high pressure",
    2: "reverse flow",
    3: "meter fault",
    4: "totalizer rollover",
    5: "configuration changed",
}


def field_for_address(address: int, profile=DEFAULT_PROFILE) -> Field | None:
    for field in profile:
        if field.address <= address < field.address + field.count:
            return field
    return None


def decode_uint16(registers: list[int], offset: int) -> int:
    return registers[offset] & 0xFFFF


def decode_uint32(registers: list[int], offset: int) -> int:
    return ((registers[offset] & 0xFFFF) << 16) | (registers[offset + 1] & 0xFFFF)


def decode_float32(registers: list[int], offset: int) -> float:
    raw = struct.pack(">HH", registers[offset] & 0xFFFF, registers[offset + 1] & 0xFFFF)
    value = struct.unpack(">f", raw)[0]
    if not math.isfinite(value):
        return 0.0
    return round(value, 4)


def encode_float32(value: float) -> list[int]:
    a, b = struct.unpack(">HH", struct.pack(">f", float(value)))
    return [a, b]


def encode_uint32(value: int) -> list[int]:
    value &= 0xFFFFFFFF
    return [(value >> 16) & 0xFFFF, value & 0xFFFF]


def decode_values(registers: list[int], start: int, profile=DEFAULT_PROFILE) -> dict:
    """Turn a block of registers into named values."""
    out: dict = {}
    for field in profile:
        offset = field.address - start
        if offset < 0 or offset + field.count > len(registers):
            continue
        if field.kind == "float32":
            value = decode_float32(registers, offset)
        elif field.kind == "uint32":
            value = decode_uint32(registers, offset)
        else:
            value = decode_uint16(registers, offset)
        if field.key.startswith("clock_"):
            out.setdefault("clock", {})[field.key[6:]] = value
        else:
            out[field.key] = round(value * field.scale, 6) if field.scale != 1.0 else value
    if "clock" in out:
        c = out["clock"]
        if all(k in c for k in ("year", "month", "day", "hour", "minute")):
            out["clock"] = (c["year"], c["month"], c["day"], c["hour"], c["minute"])
        else:
            out.pop("clock")
    return out


# --- Frame building and parsing ---------------------------------------------

def _mbap(txid: int, unit: int, pdu: bytes) -> bytes:
    return struct.pack(">HHHB", txid & 0xFFFF, 0, len(pdu) + 1, unit & 0xFF) + pdu


def read_request(txid: int, unit: int, start: int, count: int, fc: int = 3) -> bytes:
    return _mbap(txid, unit, struct.pack(">BHH", fc, start & 0xFFFF, count & 0xFFFF))


def read_response(txid: int, unit: int, registers: list[int], fc: int = 3) -> bytes:
    body = b"".join(struct.pack(">H", r & 0xFFFF) for r in registers)
    return _mbap(txid, unit, bytes([fc, len(body)]) + body)


def write_single(txid: int, unit: int, address: int, value: int, fc: int = 6) -> bytes:
    return _mbap(txid, unit, struct.pack(">BHH", fc, address & 0xFFFF, value & 0xFFFF))


def write_multiple(txid: int, unit: int, address: int, values: list[int], fc: int = 16) -> bytes:
    body = b"".join(struct.pack(">H", v & 0xFFFF) for v in values)
    pdu = struct.pack(">BHHB", fc, address & 0xFFFF, len(values), len(body)) + body
    return _mbap(txid, unit, pdu)


def write_multiple_response(txid: int, unit: int, address: int, count: int) -> bytes:
    return _mbap(txid, unit, struct.pack(">BHH", 16, address & 0xFFFF, count & 0xFFFF))


def exception_response(txid: int, unit: int, fc: int, code: int = 2) -> bytes:
    return _mbap(txid, unit, bytes([fc | EXCEPTION, code & 0xFF]))


def split_stream(buffer: bytes) -> tuple[list[tuple[int, int, bytes]], bytes]:
    """Cut a byte stream into (txid, unit, pdu) frames and the leftover bytes."""
    frames: list[tuple[int, int, bytes]] = []
    i = 0
    while len(buffer) - i >= 6:
        txid, proto, length = struct.unpack(">HHH", buffer[i : i + 6])
        if proto != 0 or length < 2 or length > 260:
            # Not a Modbus frame at this offset. Drop one byte and scan again.
            i += 1
            continue
        total = 6 + length
        if len(buffer) - i < total:
            break
        unit = buffer[i + 6]
        pdu = buffer[i + 7 : i + total]
        frames.append((txid, unit, pdu))
        i += total
    return frames, buffer[i:]


def decode_request(pdu: bytes) -> dict | None:
    if len(pdu) < 1:
        return None
    fc = pdu[0]
    if fc & EXCEPTION:
        return None
    if fc in (3, 4) and len(pdu) >= 5:
        start, count = struct.unpack(">HH", pdu[1:5])
        return {"kind": "read", "fc": fc, "start": start, "count": count}
    if fc == 6 and len(pdu) >= 5:
        address, value = struct.unpack(">HH", pdu[1:5])
        return {"kind": "write_single", "fc": fc, "address": address, "values": [value]}
    if fc == 16 and len(pdu) >= 6:
        address, count, byte_count = struct.unpack(">HHB", pdu[1:6])
        if len(pdu) < 6 + byte_count:
            return None
        values = [struct.unpack(">H", pdu[6 + 2 * j : 8 + 2 * j])[0] for j in range(min(count, byte_count // 2))]
        return {"kind": "write_multiple", "fc": fc, "address": address, "values": values}
    if fc == 22 and len(pdu) >= 7:
        address, and_mask, or_mask = struct.unpack(">HHH", pdu[1:7])
        return {"kind": "mask_write", "fc": fc, "address": address, "and_mask": and_mask, "or_mask": or_mask, "values": [or_mask]}
    if fc == 23 and len(pdu) >= 10:
        start, count = struct.unpack(">HH", pdu[1:5])
        address, count_w, byte_count = struct.unpack(">HHB", pdu[5:10])
        values = [struct.unpack(">H", pdu[10 + 2 * j : 12 + 2 * j])[0] for j in range(byte_count // 2)]
        return {
            "kind": "read_write",
            "fc": fc,
            "start": start,
            "count": count,
            "address": address,
            "values": values,
        }
    return None


def decode_response(pdu: bytes, request: dict | None = None) -> dict | None:
    if len(pdu) < 2:
        return None
    fc = pdu[0]
    if fc & EXCEPTION:
        return {"kind": "exception", "fc": fc & 0x7F, "code": pdu[1]}
    if fc in (3, 4):
        byte_count = pdu[1]
        if len(pdu) < 2 + byte_count:
            return None
        registers = [struct.unpack(">H", pdu[2 + 2 * j : 4 + 2 * j])[0] for j in range(byte_count // 2)]
        return {"kind": "read_response", "fc": fc, "registers": registers}
    if fc in (6, 16) and len(pdu) >= 5:
        address, value = struct.unpack(">HH", pdu[1:5])
        return {"kind": "write_ack", "fc": fc, "address": address, "value": value}
    if fc in (5, 15) and len(pdu) >= 5:
        return {"kind": "write_ack", "fc": fc}
    if fc == 22 and len(pdu) >= 7:
        return {"kind": "write_ack", "fc": fc}
    if fc == 23 and len(pdu) >= 3:
        byte_count = pdu[1]
        registers = [struct.unpack(">H", pdu[2 + 2 * j : 4 + 2 * j])[0] for j in range(byte_count // 2)]
        return {"kind": "read_response", "fc": fc, "registers": registers}
    return None


def looks_like_request(pdu: bytes) -> bool:
    """Decide if a PDU is a request (from the control room) or a response."""
    if not pdu:
        return False
    fc = pdu[0]
    if fc & EXCEPTION:
        return False
    if fc in (3, 4):
        return len(pdu) == 5
    if fc == 6:
        return len(pdu) == 5
    if fc == 16:
        return len(pdu) >= 6 and len(pdu) == 6 + pdu[5]
    if fc == 22:
        return len(pdu) == 7
    if fc == 23:
        return len(pdu) >= 10 and len(pdu) == 10 + pdu[9]
    return False
