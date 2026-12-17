"""Ideal simulated arm: same trapezoid-to-target behaviour as the real drives, no bus."""
from __future__ import annotations
import threading, time
import numpy as np
import arm_params as P
from .base import Backend, State, BackendError
from ..motion import VMAX, AMAX


def ramp_step(x, v, target, vmax, a, dt):
    """One step of a position drive: ramp toward `target` without overshooting the stopping distance."""
    e = target - x
    stop = np.sqrt(2 * np.maximum(a, 1e-9) * np.abs(e))
    want = np.sign(e) * np.minimum(vmax, stop)
    v2 = v + np.clip(want - v, -a * dt, a * dt)
    x2 = x + (v + v2) / 2 * dt
    done = (np.abs(e) < 1e-6 + np.abs(v2) * dt) & (np.abs(v2) <= a * dt * 1.5)
    return np.where(done, target, x2), np.where(done, 0.0, v2)


class SimBackend(Backend):
    name = "Simulation"
    is_simulation = True

    def __init__(self, q0_deg=None, homed=False, time_scale=1.0):
        self.s = State(q=np.radians(P.Q_PARK_DEG if q0_deg is None else q0_deg).astype(float))
        self.s.homed[:] = homed
        self.target = self.s.q.copy(); self.v = np.zeros(5); self.a = AMAX.copy()
        self.lock = threading.Lock(); self.scale = time_scale; self.run = False; self.grip = 40.0

    def connect(self):
        if self.run: return
        self.run = True; self.s.bus_V = 24.0
        self.th = threading.Thread(target=self._loop, daemon=True); self.th.start()

    def close(self): self.run = False

    def _loop(self):
        t0 = time.perf_counter()
        while self.run:
            time.sleep(0.004); t = time.perf_counter(); dt = min((t - t0) * self.scale, 0.5); t0 = t
            with self.lock:
                n = max(1, int(dt / 0.004)); s = self.s
                for _ in range(n): s.q, s.qd = ramp_step(s.q, s.qd, self.target, self.v, self.a, dt / n)
                s.gripper_mm += float(np.clip(self.grip - s.gripper_mm, -60 * dt, 60 * dt)); s.t += dt

    def read(self):
        with self.lock:
            s = self.s
            return State(s.q.copy(), s.qd.copy(), s.homed.copy(), s.enabled, s.estop, s.locks_released, s.gripper_mm, s.bus_V, s.fault, s.t)

    def _ready(self):
        if self.s.estop: raise BackendError("E-stop is active: reset first")
        if not self.s.enabled: raise BackendError("motors are not enabled")

    def enable(self, on):
        if on and self.s.estop: raise BackendError("E-stop is active: reset first")
        with self.lock:
            self.target = self.s.q.copy(); self.s.enabled = self.s.locks_released = bool(on)

    def start_move(self, q, v, a):
        self._ready()
        with self.lock:
            self.target = np.asarray(q, float).copy(); self.v = np.asarray(v, float); self.a = np.maximum(np.asarray(a, float), 1e-6)

    def stream(self, q, qd):
        self._ready()
        with self.lock:
            self.target = np.asarray(q, float).copy(); self.v = np.minimum(np.abs(qd) * 1.3 + 0.05, VMAX * 1.2); self.a = AMAX * 3

    def stop(self):
        with self.lock:
            self.a = AMAX * 2; self.v = np.maximum(self.v, np.abs(self.s.qd))
            self.target = self.s.q + np.sign(self.s.qd) * self.s.qd**2 / (2 * self.a)

    def estop(self):
        with self.lock:
            self.target = self.s.q.copy(); self.s.qd = np.zeros(5); self.v = np.zeros(5)
            self.s.estop = True; self.s.enabled = self.s.locks_released = False; self.s.bus_V = 0.0

    def reset(self):
        with self.lock: self.s.estop = False; self.s.fault = ""; self.s.bus_V = 24.0

    def home(self, j):
        self._ready()
        tgt = np.radians(P.HOME_DEG[j]); q = self.read().q; q[j] = tgt
        v = np.full(5, 1e-3); v[j] = np.radians(P.HOME_SPEED_DEG_S[j]) * 2
        self.start_move(q, v, AMAX); t0 = time.time()
        while abs(self.read().q[j] - tgt) > 1e-4:
            if time.time() - t0 > 60 or self.s.estop: raise BackendError(f"homing J{j+1} interrupted")
            time.sleep(0.01)
        self.s.homed[j] = True

    def gripper(self, mm): self.grip = float(np.clip(mm, 0, 40))
