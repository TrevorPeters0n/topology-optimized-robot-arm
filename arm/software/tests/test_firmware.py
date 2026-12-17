"""The ESP32 node logic, compiled for this PC and run against the Python side of the protocol."""
import ctypes as C, subprocess
from pathlib import Path
import pytest
from armlib import mks as M
HERE = Path(__file__).resolve().parent
VC = next(iter(sorted(Path(r"C:\Program Files (x86)\Microsoft Visual Studio\2022").glob("*/VC/Auxiliary/Build/vcvars64.bat")) + sorted(Path(r"C:\Program Files\Microsoft Visual Studio\2022").glob("*/VC/Auxiliary/Build/vcvars64.bat"))), None)
pytestmark = pytest.mark.skipif(VC is None, reason="no MSVC compiler on this PC")


@pytest.fixture(scope="module")
def dll(tmp_path_factory):
    d = tmp_path_factory.mktemp("fw"); bat = d / "b.bat"; bat.write_text(f'@call "{VC}" >nul\n@cl /nologo /O2 /W3 /WX /LD "{HERE / "firmware_host.cpp"}" /Fe:"{d / "fw.dll"}" /Fo:"{d / "fw.obj"}"\n')
    r = subprocess.run(["cmd", "/c", str(bat)], capture_output=True, text=True, cwd=d); assert (d / "fw.dll").exists(), r.stdout + r.stderr
    L = C.CDLL(str(d / "fw.dll")); L.base_new.restype = L.grip_new.restype = C.c_void_p; L.grip_pos.restype = L.grip_us.restype = C.c_float; L.grip_step.argtypes = [C.c_void_p, C.c_uint32, C.c_float, C.c_char_p]
    for f, a in (("base_step", [C.c_void_p, C.c_uint32, C.c_int, C.c_uint16, C.c_char_p]), ("base_rx", [C.c_void_p, C.c_uint32, C.c_uint16, C.c_uint8, C.c_char_p]), ("base_out", [C.c_void_p]), ("grip_rx", [C.c_void_p, C.c_uint16, C.c_uint8, C.c_char_p]), ("grip_pos", [C.c_void_p]), ("grip_us", [C.c_void_p])): getattr(L, f).argtypes = a
    return L


class Base:
    """Base node with a 1 ms clock, a relay that feeds the motor bus, and a log of sent frames."""
    def __init__(s, L, t0=0): s.L, s.p, s.t, s.open, s.beat, s.log, s.bus, s.dead_bus = L, L.base_new(), t0, False, True, [], 0, False
    def send(s, *data): r = M.frame(0x21, *data); s.L.base_rx(s.p, s.t & 0xFFFFFFFF, 0x21, len(r), bytes(r))
    def run(s, ms):
        for _ in range(ms):
            s.t += 1
            if s.beat and s.t % 100 == 0: s.send(0x11, (s.t // 100) & 0xFF)
            o = C.create_string_buffer(44); n = s.L.base_step(s.p, s.t & 0xFFFFFFFF, int(s.open), s.bus, o)
            for i in range(n): b = o.raw[i * 11:i * 11 + 11]; r = M.parse(b[0] << 8 | b[1], b[3:3 + b[2]]); s.log.append((s.t, r.can_id, r.code, bytes(r.data)))
            s.bus = 24100 if s.relay and not s.dead_bus else 0
        return s
    out = property(lambda s: s.L.base_out(s.p)); relay = property(lambda s: bool(s.out & 1)); duty = property(lambda s: (s.out >> 8 & 255, s.out >> 16 & 255)); latched = property(lambda s: bool(s.out >> 24 & 1))
    def flags(s): return next(d[0] for _, i, c, d in reversed(s.log) if i == 0x121)


def ready(L, t0=0): b = Base(L, t0).run(1600); b.send(0x10, 3); return b.run(300)

def test_boot_closes_relay_only_with_button_released(dll):
    b = Base(dll); b.open = True; b.run(3000); assert not b.relay and b.latched
    b.open = False; b.run(900); assert not b.relay
    b.run(200); assert b.relay and not b.latched

def test_locks_pull_then_hold(dll):
    b = Base(dll).run(1600); b.send(0x10, 3); b.run(50); assert b.duty == (255, 255) and not b.flags() & 0x0C
    b.run(250); assert b.duty == (89, 89) and b.flags() & 0x0C == 0x0C
    b.send(0x10, 0); b.run(1); assert b.duty == (0, 0)

def test_button_drops_everything_within_10_ms(dll):
    b = ready(dll); b.open = True; t = b.t; b.run(10); assert not b.relay and b.duty == (0, 0) and b.latched
    assert (0, 0xF7) in [(i, c) for tt, i, c, _ in b.log if tt > t] and b.flags() & 1
    b.run(600); assert 20 <= sum(c == 0xF7 for tt, i, c, _ in b.log if tt > t) <= 26

def test_bounce_shorter_than_5_ms_is_ignored(dll):
    b = ready(dll); b.open = True; b.run(3); b.open = False; b.run(50); assert b.relay and not b.latched

def test_stop_stays_latched_until_cleared(dll):
    b = ready(dll); b.open = True; b.run(100); b.send(0x12); b.run(20); assert b.latched          # still pressed
    b.open = False; b.run(200); assert b.latched and not b.relay                                  # releasing alone does nothing
    b.send(0x10, 3); b.run(20); assert b.duty == (0, 0)                                            # locks refuse while latched
    b.send(0x12); b.run(20); assert b.relay and not b.latched and b.duty == (0, 0)                 # power back, locks still in

def test_lost_heartbeat_trips_only_when_a_lock_is_open(dll):
    b = ready(dll); b.beat = False; b.run(450); assert b.relay
    b.run(200); assert b.latched and b.duty == (0, 0)
    b = Base(dll).run(1600); b.beat = False; b.run(2000); assert b.relay and not b.latched

def test_bus_voltage_loss_trips(dll):
    b = ready(dll); b.run(300); b.dead_bus = True; b.run(10); assert b.latched and b.duty == (0, 0)

def test_bad_checksum_and_clock_rollover(dll):
    b = ready(dll, t0=2**32 - 1700); assert b.flags() & 0x0C == 0x0C                               # millis() wraps in the middle of this
    bad = bytearray(M.frame(0x21, 0x10, 0)); bad[-1] ^= 1; dll.base_rx(b.p, b.t & 0xFFFFFFFF, 0x21, 3, bytes(bad)); b.run(2); assert b.duty == (89, 89)

def test_gripper_moves_limits_force_and_freezes(dll):
    g = dll.grip_new(); t = 0; o = C.create_string_buffer(8)
    def send(i, *d): r = M.frame(i, *d); dll.grip_rx(g, i, len(r), bytes(r))
    def run(ms, mA):
        nonlocal t
        for _ in range(ms): t += 1; dll.grip_step(g, t, mA, o)
    run(100, 0); send(0x20, 0x20, *M.u16(1000), 45); run(250, 200); assert 24 < dll.grip_pos(g) < 27                  # 60 mm/s ramp
    run(400, 200); assert abs(dll.grip_pos(g) - 10) < 0.01; assert int.from_bytes(o.raw[1:3], "big") == 1000
    send(0x20, 0x20, *M.u16(0), 45); run(50, 1500); p = dll.grip_pos(g); run(300, 1500); assert dll.grip_pos(g) > p and p > 4   # 900 mA limit: backs off
    run(400, 850); p = dll.grip_pos(g); run(200, 850); assert abs(dll.grip_pos(g) - p) < 0.01                          # holds near the limit
    send(0x20, 0x20, *M.u16(4000), 45); run(50, 0); send(0, 0xF7); p = dll.grip_pos(g); run(300, 0); assert abs(dll.grip_pos(g) - p) < 0.1   # stop: no opening
    assert 1000 <= dll.grip_us(g) <= 2420
