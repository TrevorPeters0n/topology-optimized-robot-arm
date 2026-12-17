"""MKS SERVO42D / 57D CAN protocol (manual V1.0.9): frame building, parsing, unit conversion.
Frames are standard-ID, big-endian; the last byte is (ID + all data bytes) & 0xFF."""
from __future__ import annotations
import math
from dataclasses import dataclass
COUNTS = 16384                         # encoder counts per motor revolution
READ_ENC, READ_RPM, READ_ERR, READ_EN, READ_HOME, READ_STALL, READ_POWER, READ_VER = 0x31, 0x32, 0x39, 0x3A, 0x3B, 0x3E, 0x38, 0x40
AUTO, CALIB, MODE, CURRENT, MICROSTEP, SET_RATE, SET_ID, RESPOND = 0x01, 0x80, 0x82, 0x83, 0x84, 0x8A, 0x8B, 0x8C
HOME_PAR, GO_HOME, SET_ZERO, HOME_LIMITLESS, POS_PROT, HEARTBEAT, LIMIT_REMAP = 0x90, 0x91, 0x92, 0x94, 0x9D, 0x98, 0x9E
STATUS, ENABLE, ESTOP, MOVE_REL, MOVE_ABS, SPEED, SYNC_FLAG, SYNC_GO, RELEASE = 0xF1, 0xF3, 0xF7, 0xF4, 0xF5, 0xF6, 0x4A, 0x4B, 0x3D
MODE_VFOC = 0x05

def crc(can_id, data): return (can_id + sum(data)) & 0xFF
def frame(can_id, *data): d = bytes(data); return d + bytes([crc(can_id, d)])
def u16(v): return int(v).to_bytes(2, "big")
def i24(v): return int(v).to_bytes(3, "big", signed=True)
def i32(v): return int(v).to_bytes(4, "big", signed=True)

def move_abs(can_id, counts, rpm, acc):
    """F5: absolute axis position (encoder counts); may be re-sent while moving."""
    if not -8388608 < counts < 8388608: raise ValueError("axis position beyond +-512 motor turns")
    if not 0 <= rpm <= 3000 or not 0 <= acc <= 255: raise ValueError("speed or acceleration out of range")
    return frame(can_id, MOVE_ABS, *u16(rpm), acc, *i24(counts))
def position_protection(can_id, enable, time_15ms, errors): return frame(can_id, POS_PROT, int(enable), *u16(time_15ms), *u16(errors))
def home_params(can_id, trigger, direction, rpm, end_limit, mode): return frame(can_id, HOME_PAR, trigger, direction, *u16(rpm), end_limit, mode)

def acc_code(rpm_per_s):
    """Driver acceleration code whose ramp is just at or below the request (20000/(256-acc) rpm/s)."""
    if rpm_per_s <= 0: raise ValueError("acceleration must be positive")
    return int(max(1, min(255, math.floor(256 - 20000.0 / rpm_per_s)))) if rpm_per_s > 20000 / 255 else 1
def acc_value(code): return 20000.0 / (256 - code) if code else math.inf

@dataclass
class Reply: can_id: int; code: int; data: bytes
def parse(can_id, raw) -> Reply:
    raw = bytes(raw)
    if len(raw) < 2: raise ValueError("frame too short")
    if crc(can_id, raw[:-1]) != raw[-1]: raise ValueError("checksum mismatch")
    return Reply(can_id, raw[0], raw[1:-1])
def encoder(r: Reply): return int.from_bytes(r.data, "big", signed=True)
def signed(r: Reply): return int.from_bytes(r.data, "big", signed=True)
