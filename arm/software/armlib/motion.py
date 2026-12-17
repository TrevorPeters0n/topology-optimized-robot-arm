"""Trajectories: time-synchronised trapezoids, jerk-limited (S-curve) path timing, straight lines."""
from __future__ import annotations
import math
from dataclasses import dataclass
import numpy as np
import arm_params as P
from .kinematics import Pose, fk, ik, IKError, within_limits, QMIN, QMAX, wrap

VMAX = np.radians([P.DRIVES[j].vmax_deg for j in P.JOINTS])
AMAX = np.radians([P.DRIVES[j].accel_deg for j in P.JOINTS])

class MotionError(ValueError): ...

@dataclass
class Trapezoid:
    """Unit move 0 -> 1 in `T` seconds with acceleration time `Ta` (Ta <= T/2)."""
    T: float; Ta: float
    def s(self, t):
        T, Ta = self.T, self.Ta
        if T <= 0: return 1.0
        t = min(max(t, 0.0), T); v = 1 / (T - Ta); a = v / Ta
        if t < Ta: return 0.5 * a * t * t
        if t <= T - Ta: return v * (t - Ta / 2)
        return 1 - 0.5 * a * (T - t) ** 2
    def ds(self, t):
        T, Ta = self.T, self.Ta
        if T <= 0 or t <= 0 or t >= T: return 0.0
        v = 1 / (T - Ta); return v * min(t / Ta, 1.0, (T - t) / Ta)

@dataclass
class SCurve:
    """Trapezoid averaged over a window `Tj`: acceleration ramps instead of jumping."""
    base: Trapezoid; Tj: float
    @property
    def T(self): return self.base.T + self.Tj
    def s(self, t):
        t = min(max(t, 0.0), self.T)
        return self._I(t) - self._I(t - self.Tj) if self.Tj > 0 else self.base.s(t)
    def _I(self, t):                 # integral of s over time / Tj, closed form
        b = self.base
        if t <= 0: return 0.0
        T, Ta = b.T, b.Ta; v = 1 / (T - Ta); a = v / Ta
        x = min(t, Ta); r = a * x**3 / 6
        if t > Ta: x = min(t, T - Ta); r += v * ((x - Ta / 2) ** 2 - (Ta / 2) ** 2) / 2
        if t > T - Ta: x = min(t, T); r += (x - T + Ta) - a * (Ta**3 - (T - x) ** 3) / 6
        if t > T: r += t - T
        return r / self.Tj
    def ds(self, t): return (self.base.s(t) - self.base.s(t - self.Tj)) / self.Tj if self.Tj > 0 else self.base.ds(t)

def _unit(v, a):
    """Fastest unit move with path speed limit v and acceleration limit a."""
    if v * v / a >= 1: Ta = math.sqrt(1 / a); return Trapezoid(2 * Ta, Ta)
    Ta = v / a; return Trapezoid(1 / v + Ta, Ta)

class JointMove:
    """All joints start and stop together; every joint stays inside its own limits."""
    kind = "joint"
    def __init__(self, q0, q1, speed=1.0, jerk_time=0.0):
        self.q0, self.q1 = np.asarray(q0, float), np.asarray(q1, float); d = np.abs(self.q1 - self.q0); self.speed = speed
        if not within_limits(self.q1): raise MotionError("target is beyond a joint limit")
        m = d > 1e-9
        if not m.any(): self.prof = Trapezoid(0, 0); self.T = 0.0; return
        self.prof = _unit(float((VMAX[m] * speed / d[m]).min()), float((AMAX[m] * speed / d[m]).min()))
        if jerk_time > 0: self.prof = SCurve(self.prof, jerk_time)
        self.T = self.prof.T
    def q(self, t): return self.q0 + (self.q1 - self.q0) * self.prof.s(t)
    def qd(self, t): return (self.q1 - self.q0) * self.prof.ds(t)
    def drive_profile(self):
        """Per joint (cruise speed rad/s, acceleration rad/s2) so that every drive runs the same trapezoid."""
        b = self.prof.base if isinstance(self.prof, SCurve) else self.prof; d = np.abs(self.q1 - self.q0)
        if b.T <= 0: return np.zeros(5), np.zeros(5)
        v = d / (b.T - b.Ta); return v, v / b.Ta

class LineMove:
    """Straight tool path from the pose at q0 to `target`, pitch and roll interpolated.

    The path is solved by IK at fine steps; timing is an S-curve stretched until no joint
    exceeds its speed or acceleration limit."""
    kind = "line"
    def __init__(self, q0, target: Pose, v_mm_s=60.0, a_mm_s2=200.0, jerk_time=0.08, check=None, step_mm=2.0):
        self.q0 = np.asarray(q0, float); p0 = fk(self.q0).array(); p1 = target.array().copy()
        p1[3] = p0[3] + wrap(p1[3] - p0[3]); p1[4] = p0[4] + wrap(p1[4] - p0[4]); self.p0, self.p1 = p0, p1
        L = float(np.linalg.norm(p1[:3] - p0[:3])); A = float(max(abs(p1[3:] - p0[3:]))); eq = max(L, A * 80.0)      # 80 mm/rad: rotation counted as path length
        if eq < 1e-6: self.T = 0.0; self.prof = Trapezoid(0, 0); self.Q = np.array([self.q0, self.q0]); self.S = np.array([0, 1.0]); return
        n = max(8, int(math.ceil(eq / step_mm))); self.S = np.linspace(0, 1, n + 1); Q = [self.q0]
        for s in self.S[1:]:
            q = ik(Pose(*(p0 + (p1 - p0) * s)), q_ref=Q[-1], check=check)
            if np.max(np.abs(q - Q[-1])) > 0.35: raise MotionError("the straight line passes a singular pose (a joint would have to jump)")
            Q.append(q)
        self.Q = np.array(Q); ds = self.S[1] - self.S[0]; d1 = np.gradient(self.Q, ds, axis=0); d2 = np.gradient(d1, ds, axis=0)
        v, a = v_mm_s / eq, a_mm_s2 / eq
        for _ in range(60):
            pr = SCurve(_unit(v, a), jerk_time); ts = np.linspace(0, pr.T, 241); sd = np.array([pr.ds(t) for t in ts]); sdd = np.gradient(sd, ts); s = np.array([pr.s(t) for t in ts])
            D1 = np.array([np.interp(s, self.S, d1[:, k]) for k in range(5)]).T; D2 = np.array([np.interp(s, self.S, d2[:, k]) for k in range(5)]).T
            rv = float((np.abs(D1 * sd[:, None]) / VMAX).max()); ra = float((np.abs(D1 * sdd[:, None] + D2 * sd[:, None] ** 2) / AMAX).max())
            if rv <= 1 and ra <= 1: break
            k = max(rv, math.sqrt(ra)); v, a = v / min(k * 1.01, 4), a / min(k * 1.01, 4) ** 2
        else: raise MotionError("could not time the line within the joint limits")
        self.prof = pr; self.T = pr.T; self.peak = (rv, ra)
    def q(self, t): s = self.prof.s(t); return np.array([np.interp(s, self.S, self.Q[:, k]) for k in range(5)])
    def qd(self, t, h=1e-3): return (self.q(min(t + h, self.T)) - self.q(max(t - h, 0))) / (min(t + h, self.T) - max(t - h, 0)) if self.T > 0 else np.zeros(5)
