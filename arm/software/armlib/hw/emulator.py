"""SERVO42D drives, base node and gripper node emulated at frame level on python-can's virtual bus.
Used by the tests and by the GUI's "emulated CAN" mode, so the real back end runs unmodified."""
from __future__ import annotations
import itertools, math, threading, time
import numpy as np
import arm_params as P
from .. import mks as M
from .can_backend import CanBackend, IDS, CPR, BASE, GRIP

_chan = itertools.count()


class Drive:
    def __init__(self, can_id, enc, q_true, joint):
        self.id, self.x, self.v, self.j = can_id, float(enc), 0.0, joint
        self.offset = enc - q_true * CPR[joint]                      # true joint angle = (x - offset) / CPR
        self.target = self.x; self.vmax = 0.0; self.acc = 1e5; self.en = False; self.sync = False; self.pending = None
        self.auto = {}; self.beat_ms = 0; self.last = time.monotonic(); self.stalled = self.jam = False; self.current = self.mode = None

    @property
    def q(self): return (self.x - self.offset) / CPR[self.j]

    def step(self, dt):
        if not self.en: self.v = 0.0; self.target = self.x; return
        if self.jam: self.v = 0.0; return                            # the link is against an obstacle
        e = self.target - self.x
        want = math.copysign(min(self.vmax, math.sqrt(2 * self.acc * abs(e))), e) if e else 0.0
        self.v += max(-self.acc * dt, min(self.acc * dt, want - self.v)); nx = self.x + self.v * dt
        if (self.target - nx) * e <= 0 and abs(self.v) <= max(2.5 * self.acc * dt, 60): nx, self.v = self.target, 0.0
        self.x = nx

    def io(self):
        d = (self.q - math.radians(P.HOME_DEG[self.j]) + math.pi) % (2 * math.pi) - math.pi
        return 0b1110 | (0 if abs(d) < math.radians(2.5) else 1)      # hall sensor pulls IN_1 low near the magnet


class Emulator:
    def __init__(self, channel, q_true_deg=None, seed=1, scale=1.0):
        import can
        self.can = can; self.bus = can.Bus(interface="virtual", channel=channel, receive_own_messages=False)
        rng = np.random.default_rng(seed); q = np.radians(P.Q_PARK_DEG if q_true_deg is None else q_true_deg)
        self.d = {c: Drive(c, int(rng.integers(-16000, 16000)), q[i], i) for i, c in enumerate(IDS)}
        self.locks = 0; self.button = False; self.latched = False; self.pc = time.monotonic(); self.grip = self.grip_t = 40.0
        self.power_off = math.inf; self.frames = 0; self.drop = set(); self.scale = scale; self.run = True; self.lock = threading.RLock()
        for f in (self._rx, self._step): threading.Thread(target=f, daemon=True).start()

    def send(self, can_id, *data):
        self.frames += 1
        try: self.bus.send(self.can.Message(arbitration_id=can_id, data=M.frame(can_id, *data), is_extended_id=False))
        except self.can.CanError: pass

    def q_true(self): return np.array([self.d[c].q for c in IDS])
    def close(self): self.run = False; time.sleep(0.08); self.bus.shutdown()
    def dead(self): return time.monotonic() > self.power_off

    def press(self, down=True):
        """The physical mushroom button."""
        self.button = down
        if down: self._trip()

    def _trip(self):
        with self.lock:
            self.latched = True; self.locks = 0
            for d in self.d.values(): d.target = d.x; d.v = 0.0; d.pending = None
            self.power_off = time.monotonic() + 0.3                  # relay hold-up time

    def _rx(self):
        while self.run:
            m = self.bus.recv(0.05)
            if m is None: continue
            self.frames += 1; cid, raw = m.arbitration_id, bytes(m.data)
            if M.crc(cid, raw[:-1]) != raw[-1]: continue
            code, a = raw[0], raw[1:-1]
            with self.lock:
                if cid == BASE:
                    if code == 0x11: self.pc = time.monotonic()
                    elif code == 0x10 and not self.latched: self.locks = a[0]
                    elif code == 0x12 and not self.button: self.latched = False; self.power_off = math.inf
                elif cid == GRIP and code == 0x20: self.grip_t = int.from_bytes(a[:2], "big") / 100
                elif cid == 0:
                    for d in self.d.values(): self._drive(d, code, a, True)
                elif cid in self.d and cid not in self.drop: self._drive(self.d[cid], code, a, False)

    def _drive(self, d, code, a, quiet):
        d.last = time.monotonic()
        def R(*x):
            if not quiet: self.send(d.id, code, *x)
        if code == M.READ_ENC: R(*int(round(d.x)).to_bytes(6, "big", signed=True))
        elif code == M.READ_RPM: R(*int(round(d.v * 60 / M.COUNTS)).to_bytes(2, "big", signed=True))
        elif code == 0x34: R(d.io())
        elif code == M.READ_STALL: R(int(d.stalled))
        elif code == M.ENABLE: d.en = bool(a[0]) and not self.dead(); d.target = d.x; R(int(d.en) if a[0] else 1)
        elif code == M.MODE: d.mode = a[0]; R(1)
        elif code == M.CURRENT: d.current = int.from_bytes(a, "big"); R(1)
        elif code == M.AUTO: d.auto[a[0]] = [int.from_bytes(a[1:3], "big") / 1000, 0.0]; R(1)
        elif code == M.HEARTBEAT: d.beat_ms = int.from_bytes(a, "big"); R(1)
        elif code == M.SYNC_FLAG: d.sync = bool(a[0]); R(1)
        elif code == M.SYNC_GO:
            if d.pending: (d.vmax, d.acc, d.target), d.pending = d.pending, None
        elif code == M.ESTOP: d.target = d.x; d.v = 0.0; d.pending = None; R(1)
        elif code == M.MOVE_ABS:
            cmd = (int.from_bytes(a[:2], "big") * M.COUNTS / 60, min(M.acc_value(a[2]), 1e6) * M.COUNTS / 60, float(int.from_bytes(a[3:6], "big", signed=True)))
            if not d.en: R(0)
            elif d.sync: d.pending = cmd; R(5)
            else: d.vmax, d.acc, d.target = cmd; R(1)
        elif code in (M.RESPOND, M.POS_PROT, M.RELEASE, M.MICROSTEP): R(1)

    def _step(self):
        t0 = time.perf_counter(); tn = 0.0
        while self.run:
            time.sleep(0.003); t = time.perf_counter(); dt = t - t0; t0 = t; now = time.monotonic()
            with self.lock:
                for d in self.d.values():
                    if self.dead(): d.en = False
                    if d.beat_ms and d.en and (now - d.last) * 1000 > d.beat_ms: d.target = d.x; d.v = 0.0
                    for _ in range(3): d.step(dt / 3 * self.scale)
                    for c, e in d.auto.items():
                        if e[0] and now - e[1] >= e[0] and d.id not in self.drop:
                            e[1] = now; v = (int(round(d.x)), 6) if c == M.READ_ENC else (int(round(d.v * 60 / M.COUNTS)), 2)
                            self.send(d.id, c, *v[0].to_bytes(v[1], "big", signed=True))
                if now - self.pc > 0.5 and not self.latched and self.locks: self._trip()
                self.grip += max(-60 * dt, min(60 * dt, self.grip_t - self.grip))
                if now - tn > 0.1 and BASE not in self.drop:
                    tn = now; on = not self.dead(); flags = int(self.latched) | on << 1 | (self.locks & 3) << 2 | (now - self.pc < 0.5) << 4
                    self.send(BASE | 0x100, 0x90, flags, *M.u16(24100 if on else 0)); self.send(GRIP | 0x100, 0xA0, *M.u16(round(self.grip * 100)), 0, 120)


def emulated_backend(**kw):
    """CanBackend on a private virtual bus, with the emulator attached as `.emulator`."""
    import can
    ch = f"arm{next(_chan)}"; emu = Emulator(ch, **kw)
    b = CanBackend(can.Bus(interface="virtual", channel=ch, receive_own_messages=False))
    b.emulator = emu; b.name = "Emulated CAN bus"; b.is_simulation = True; b.on_close = emu.close
    return b
