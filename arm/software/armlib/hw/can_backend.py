"""Real hardware: five SERVO42D drives plus the base and gripper ESP32 nodes on one CAN bus (500 kbit/s).

Drive IDs 1..5 use the manual V1.0.9 protocol (../mks.py). The node protocol uses the same CRC rule and
is documented in electronics/can_protocol.md (firmware: software/firmware):
  to base 0x21:    10 mask          release locks (bit0 J2, bit1 J3); 0 engages
                   11 seq           PC heartbeat, 10 Hz; missing for 500 ms -> node broadcasts F7, locks engage
                   12               clear a latched stop (works only with the mushroom released)
  from base 0x121: 90 flags mV mV   10 Hz; bit0 stop active, 1 power relay on, 2/3 lock J2/J3 released, 4 PC alive
  to gripper 0x20: 20 hi lo lim     opening in 0.01 mm, current limit in %
  from 0x120:      A0 hi lo mA mA   10 Hz
"""
from __future__ import annotations
import logging, math, threading, time
import numpy as np
import arm_params as P
from .. import mks as M
from ..motion import AMAX, VMAX
from .base import Backend, State, BackendError

log = logging.getLogger("arm.can")
N = 5
IDS = [P.DRIVES[j].can_id for j in P.JOINTS]
RATIO = np.array([P.DRIVES[j].ratio for j in P.JOINTS])
SIGN = np.array([P.DRIVES[j].direction for j in P.JOINTS])
CPR = M.COUNTS / (2 * math.pi) * RATIO * SIGN            # encoder counts per joint radian
BASE, GRIP = P.BASE_NODE_ID, P.GRIPPER_NODE_ID
DRIVE_PROTECTED = (0, 4)                                  # J1 and J5: gravity does not move them
STALL_COUNTS, STALL_S = M.COUNTS // 2, 0.3               # half a motor turn behind, standing still, for this long
BEAT_S, DRIVE_BEAT_MS = 0.1, 500                          # poll period, and the drives' own time-out
RPM_CAP = 600                                             # never command more than this motor speed


class CanBackend(Backend):
    name = "CAN hardware"
    is_simulation = False

    def __init__(self, bus, report_ms=20):
        self.bus, self.report = bus, report_ms
        self.enc = np.zeros(N); self.rpm = np.zeros(N); self.zero = np.zeros(N); self.seen = np.zeros(N); self.status = [0] * N
        self.s = State(); self.goal = np.zeros(N); self.behind = np.zeros(N); self.replies = {}; self.cv = threading.Condition(); self.tx_lock = threading.Lock()
        self.run = False; self.seq = 0; self.node_seen = 0.0; self.on_close = None

    @classmethod
    def open(cls, interface="gs_usb", channel=0, bitrate=500000, **kw):
        """CANable with candleLight firmware: interface='gs_usb'. With slcan firmware: 'slcan', channel='COM5'."""
        import can
        return cls(can.Bus(interface=interface, channel=channel, bitrate=bitrate, **kw))

    # ---------------------------------------------------------------- bus plumbing
    def _send_raw(self, can_id, raw):
        import can
        with self.tx_lock: self.bus.send(can.Message(arbitration_id=can_id, data=raw, is_extended_id=False), timeout=0.05)

    def _send(self, can_id, *data): self._send_raw(can_id, M.frame(can_id, *data))

    def _rx(self):
        while self.run:
            m = self.bus.recv(0.05)
            if m is None or m.is_extended_id: continue
            try: r = M.parse(m.arbitration_id, m.data)
            except ValueError:
                log.warning("bad frame from %#x", m.arbitration_id); continue
            with self.cv:
                self._handle(r); self.replies[(r.can_id, r.code)] = r; self.cv.notify_all()

    def _handle(self, r):
        if r.can_id in IDS:
            i = IDS.index(r.can_id); self.seen[i] = time.monotonic()
            if r.code == M.READ_ENC and len(r.data) == 6: self.enc[i] = M.encoder(r)
            elif r.code == M.READ_RPM and len(r.data) == 2: self.rpm[i] = M.signed(r)
            elif r.code == M.MOVE_ABS: self.status[i] = r.data[0]
            elif r.code == M.READ_STALL and r.data[0]: self.s.fault = f"J{i+1}: stall protection tripped in the drive"
        elif r.can_id == BASE | 0x100 and r.code == 0x90:
            f = r.data[0]; self.node_seen = time.monotonic()
            self.s.bus_V = int.from_bytes(r.data[1:3], "big") / 1000; self.s.locks_released = (f & 0x0C) == 0x0C
            if f & 1 and not self.s.estop: self.s.estop = True; self.s.enabled = False
        elif r.can_id == GRIP | 0x100 and r.code == 0xA0:
            self.s.gripper_mm = int.from_bytes(r.data[:2], "big") / 100

    def _beat(self):
        """Heartbeat to the base node and a poll of every drive; both watchdogs trip if the PC stops.
        Each drive stops by itself after DRIVE_BEAT_MS without a frame, so all five are polled in every cycle."""
        while self.run:
            try:
                self.seq = (self.seq + 1) & 0xFF
                self._send(BASE, 0x11, self.seq)
                for c in IDS: self._send(c, M.READ_STALL)
            except Exception as e: self.s.fault = f"CAN send failed: {e}"
            now = time.monotonic()
            if self.s.enabled and (now - self.seen).max() > 0.5:
                self.s.fault = f"J{int((now - self.seen).argmax()) + 1}: the drive is silent"; self._safe_stop()
            if self.s.enabled and now - self.node_seen > 0.5:
                self.s.fault = "the base node is silent"; self._safe_stop()
            if self.s.enabled and self.s.fault: self._halt()
            if self.s.enabled and not self.s.fault: self._watch_stall(now)
            time.sleep(BEAT_S)

    def _watch_stall(self, now):
        """A joint that stands still more than half a motor turn from its target has hit something."""
        bad = (np.abs(self.goal - self.enc) > STALL_COUNTS) & (np.abs(self.rpm) < 2)
        self.behind = np.where(bad, np.where(self.behind > 0, self.behind, now), 0.0); late = bad & (now - self.behind > STALL_S)
        if late.any(): self.s.fault = f"J{int(late.argmax()) + 1}: blocked. Motors are holding and the locks are in; clear the obstacle, then reset"; self._halt()

    def _halt(self):
        """Stop, hold and lock. Motors stay powered, unlike an E-stop."""
        try: self._send(0, M.ESTOP); self._send(BASE, 0x10, 0)
        except Exception: log.exception("halt")
        self.s.enabled = False

    def ask(self, can_id, *data, timeout=0.3, tries=3):
        """Send a command and wait for the reply with the same code."""
        key = (can_id, data[0])
        for _ in range(tries):
            with self.cv:
                self.replies.pop(key, None); self._send(can_id, *data)
                if self.cv.wait_for(lambda: key in self.replies, timeout): return self.replies[key]
        raise BackendError(f"no reply from CAN ID {can_id} to command {data[0]:#04x}")

    # ---------------------------------------------------------------- life cycle
    def connect(self):
        if self.run: return
        self.run = True
        rx, beat = (threading.Thread(target=f, daemon=True) for f in (self._rx, self._beat)); rx.start()
        try:
            for i, c in enumerate(IDS):
                d = P.DRIVES[P.JOINTS[i]]
                self.ask(c, M.ENABLE, 0); self.ask(c, M.MODE, M.MODE_VFOC); self.ask(c, M.CURRENT, *M.u16(int(d.motor.amps * 1000)))
                self.ask(c, M.RESPOND, 1, 1); self.ask(c, M.HEARTBEAT, *DRIVE_BEAT_MS.to_bytes(4, "big"))
                # Drive-side protection RELEASES the motor (manual 3.9), which would drop a gravity-loaded joint.
                # So only J1 and J5 use it; _watch_stall() covers every joint and stops with the motors holding.
                self.ask(c, *M.position_protection(c, i in DRIVE_PROTECTED, 20, 14000)[:-1])
                self.ask(c, M.SYNC_FLAG, 1); self.ask(c, M.AUTO, M.READ_ENC, *M.u16(self.report)); self.ask(c, M.AUTO, M.READ_RPM, *M.u16(50))
                self.ask(c, M.READ_ENC)
            beat.start(); t0 = time.monotonic()
            while time.monotonic() - t0 < 1.0 and not self.node_seen: time.sleep(0.02)
            if not self.node_seen: raise BackendError("the base node does not answer: the E-stop chain must be alive before anything moves")
        except BackendError:
            self.close(); raise
        self.zero = self.enc - np.radians(P.Q_PARK_DEG) * CPR                       # assume the parked pose until homed

    def close(self):
        if not self.run: return
        try:
            if self.s.enabled: self.enable(False)
        except Exception: log.exception("disable on close")
        self.run = False; time.sleep(0.15); self.bus.shutdown()
        if self.on_close: self.on_close()

    def read(self):
        with self.cv:
            s = self.s
            return State((self.enc - self.zero) / CPR, self.rpm * 2 * math.pi / 60 / RATIO * SIGN, s.homed.copy(), s.enabled, s.estop,
                         s.locks_released, s.gripper_mm, s.bus_V, s.fault, time.monotonic())

    def _ready(self):
        if self.s.estop: raise BackendError("E-stop is active: release the button, then reset")
        if self.s.fault: raise BackendError(self.s.fault)
        if not self.s.enabled: raise BackendError("motors are not enabled")

    def enable(self, on):
        if on:
            if self.s.estop: raise BackendError("E-stop is active: release the button, then reset")
            if self.s.bus_V < P.DRIVER_V_MIN: raise BackendError(f"the motor bus is at {self.s.bus_V:.1f} V: is the power relay open?")
            for c in IDS:
                if self.ask(c, M.ENABLE, 1).data[0] != 1: raise BackendError(f"drive {c} did not enable")
            time.sleep(0.15); self._locks(3); self.goal = self.enc.copy(); self.behind[:] = 0; self.s.enabled = True                  # motors hold first, pins retract second
        else:
            self.stop(); time.sleep(0.15); self._locks(0); self.s.enabled = False; time.sleep(0.15)   # pins drop first, motors let go second
            for c in IDS: self.ask(c, M.ENABLE, 0)

    def _locks(self, mask):
        self._send(BASE, 0x10, mask); t0 = time.monotonic()
        while time.monotonic() - t0 < 0.6:
            if self.s.locks_released == (mask == 3): return
            time.sleep(0.02)
        raise BackendError("the joint locks did not follow the command")

    def _safe_stop(self):
        try: self._send(0, M.ESTOP); self._send(BASE, 0x10, 0)
        except Exception: log.exception("safe stop")
        self.s.enabled = False

    # ---------------------------------------------------------------- motion
    def _targets(self, q, v, a):
        k = RATIO * 60 / (2 * math.pi)
        self.goal = np.round(q * CPR + self.zero)
        for i, c in enumerate(IDS):
            rpm = int(max(1, round(abs(v[i]) * k[i])))
            self._send_raw(c, M.move_abs(c, int(self.goal[i]), min(rpm, RPM_CAP), M.acc_code(max(a[i] * k[i], 1))))
        self._send(0, M.SYNC_GO)

    def start_move(self, q, v, a): self._ready(); self.behind[:] = 0; self._targets(q, v, a)
    def stream(self, q, qd): self._ready(); self._targets(q, np.minimum(np.abs(qd) * 1.3 + 0.02, VMAX * 1.2), AMAX * 3)

    def stop(self):
        s = self.read(); self._targets(s.q + np.sign(s.qd) * s.qd**2 / (4 * AMAX), np.maximum(np.abs(s.qd), 0.02), AMAX * 2)

    def estop(self):
        self._send(0, M.ESTOP); self._send(BASE, 0x10, 0); self.s.estop = True; self.s.enabled = False

    def reset(self):
        self._send(BASE, 0x12); time.sleep(0.25); r = self.replies.get((BASE | 0x100, 0x90))
        if r is None or r.data[0] & 1: raise BackendError("the stop is still active: release the E-stop button first")
        for c in IDS: self.ask(c, M.RELEASE)
        self.s.estop = False; self.s.fault = ""

    def _drive_joint(self, j, target, w):
        q = self.read().q; q[j] = target; v = np.full(N, 0.02); v[j] = w; self._targets(q, v, AMAX)

    def _sweep(self, j, target, w, n_edges=2):
        """Drive joint j to `target` at speed w; return encoder counts at each hall switching edge."""
        c = IDS[j]; edges = []; prev = None; x0 = self.read().q[j]; self._drive_joint(j, target, w); t0 = time.monotonic()
        while True:
            self._ready(); on = not (self.ask(c, 0x34).data[0] & 1); x = self.enc[j]          # NPN hall sensor: active = low
            if prev is not None and on != prev and (edges or on): edges.append(x)             # the first edge must be off -> on
            prev = on
            if len(edges) >= n_edges: return edges
            if abs(self.read().q[j] - target) < 2e-3 or time.monotonic() - t0 > abs(target - x0) / w + 4: return edges
            time.sleep(0.003)

    def home(self, j):
        """Find the magnet with a quick sweep, then cross it slowly both ways. Averaging the two
        directions cancels the sensor's hysteresis and the polling delay."""
        self._ready(); w = math.radians(P.HOME_SPEED_DEG_S[j]); span = math.radians(7.0); home = math.radians(P.HOME_DEG[j]); edges = []
        for leg in P.HOME_SEARCH_DEG[j]:
            edges = self._sweep(j, self.read().q[j] + math.radians(leg), w)
            if len(edges) >= 2: break
        if len(edges) < 2:
            self.stop(); raise BackendError(f"J{j+1}: homing magnet not found within {P.HOME_SEARCH_DEG[j]} deg. Place the arm near its parked pose.")
        mid = (edges[0] + edges[1]) / 2; q_mid = (mid - self.zero[j]) / CPR[j]; self._goto(j, q_mid - span, w)
        fwd = self._sweep(j, q_mid + span, w / 4); self._goto(j, q_mid + span, w); back = self._sweep(j, q_mid - span, w / 4)
        if len(fwd) < 2 or len(back) < 2: self.stop(); raise BackendError(f"J{j+1}: the homing magnet was lost during the fine sweep")
        self.zero[j] = (sum(fwd[:2]) + sum(back[:2])) / 4 - home * CPR[j]; self.s.homed[j] = True; self._goto(j, home, w)

    def _goto(self, j, target, w):
        self._drive_joint(j, target, w); t0 = time.monotonic()
        while abs(self.read().q[j] - target) > 1e-3 and time.monotonic() - t0 < 20: self._ready(); time.sleep(0.01)

    def gripper(self, mm, limit=45):
        self._send(GRIP, 0x20, *M.u16(int(round(np.clip(mm, 0, 40) * 100))), limit)
