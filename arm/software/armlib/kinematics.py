"""Forward / inverse kinematics of the 5-DOF arm (mm, rad).

IK target = tool point (x, y, z) + tool pitch + tool roll. A 5-DOF arm cannot
choose its yaw independently: the tool always lies in the vertical plane through
the base axis and the target, so yaw = atan2(y, x) (or +180 deg, "reaching over").
"""
from __future__ import annotations
import math, sys
from dataclasses import dataclass
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import arm_params as P

QMIN, QMAX = np.radians(P.Q_MIN_DEG), np.radians(P.Q_MAX_DEG)
TWO_PI = 2 * math.pi

def wrap(a): return (a + math.pi) % TWO_PI - math.pi

@dataclass
class Pose:
    x: float; y: float; z: float; pitch: float; roll: float
    def array(self): return np.array([self.x, self.y, self.z, self.pitch, self.roll])

class IKError(ValueError): ...

def rot_z(a): c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
def rot_x(a): c, s = math.cos(a), math.sin(a); return np.array([[1.0, 0, 0], [0, c, -s], [0, s, c]])
def rot_pitch(a):   # positive = nose up, i.e. rotation about -Y
    c, s = math.cos(a), math.sin(a); return np.array([[c, 0, -s], [0, 1.0, 0], [s, 0, c]])

def frames(q):
    """Homogeneous transforms: turret, upper, fore, wrist, tool-flange, TCP."""
    T = np.eye(4); out = []
    def step(R, p):
        nonlocal T
        A = np.eye(4); A[:3, :3] = R; A[:3, 3] = p; T = T @ A; out.append(T.copy())
    step(rot_z(q[0]), (0, 0, 0)); step(rot_pitch(q[1]), (0, 0, P.H_SHOULDER))
    step(rot_pitch(q[2]), (P.L1, 0, 0)); step(rot_pitch(q[3]), (P.L2, 0, 0))
    step(rot_x(q[4]), (0, 0, 0)); step(np.eye(3), (P.L3, 0, 0))
    return out

def fk(q) -> Pose:
    a2, a3 = q[1], q[1] + q[2]; pitch = a3 + q[3]
    r = P.L1 * math.cos(a2) + P.L2 * math.cos(a3) + P.L3 * math.cos(pitch)
    z = P.H_SHOULDER + P.L1 * math.sin(a2) + P.L2 * math.sin(a3) + P.L3 * math.sin(pitch)
    return Pose(r * math.cos(q[0]), r * math.sin(q[0]), z, wrap(pitch), wrap(q[4]))

def within_limits(q, tol=1e-9): return bool(np.all(q >= QMIN - tol) and np.all(q <= QMAX + tol))

def ik_all(p: Pose):
    """Every analytic solution (up to 4: front/back x elbow up/down), no limit check."""
    sols = []
    R = math.hypot(p.x, p.y)
    yaw0 = math.atan2(p.y, p.x) if R > 1e-6 else 0.0
    for yaw, r, pitch, roll in ((yaw0, R, p.pitch, p.roll),
                                (wrap(yaw0 + math.pi), -R, p.pitch, p.roll)):
        wr = r - P.L3 * math.cos(pitch); wz = p.z - P.H_SHOULDER - P.L3 * math.sin(pitch)
        d2 = wr * wr + wz * wz
        c3 = (d2 - P.L1**2 - P.L2**2) / (2 * P.L1 * P.L2)
        if abs(c3) > 1 + 1e-9: continue
        c3 = max(-1.0, min(1.0, c3))
        for s in (-1.0, 1.0):                       # -1: elbow up (q3 < 0)
            q3 = s * math.acos(c3)
            q2 = math.atan2(wz, wr) - math.atan2(P.L2 * math.sin(q3), P.L1 + P.L2 * math.cos(q3))
            q4 = pitch - q2 - q3
            q2 = wrap(q2)
            if q2 < QMIN[1]: q2 += TWO_PI if q2 + TWO_PI <= QMAX[1] + 1e-9 else 0.0
            sols.append(np.array([yaw, q2, wrap(q3), wrap(q4), wrap(roll)]))
    return sols

def ik(p: Pose, q_ref=None, check=None) -> np.ndarray:
    """Closest valid solution to q_ref. `check(q) -> bool` can veto collisions."""
    sols = ik_all(p)
    if not sols: raise IKError("target is out of reach")
    q_ref = np.radians(P.Q_PARK_DEG) if q_ref is None else np.asarray(q_ref, float)
    ok = [q for q in sols if within_limits(q)]
    if not ok: raise IKError("target needs a joint beyond its limit")
    if check is not None:
        ok = [q for q in ok if check(q)]
        if not ok: raise IKError("every solution collides")
    w = np.array([1.0, 1.0, 0.7, 0.4, 0.2])
    return min(ok, key=lambda q: float(np.sum(w * np.abs(q - q_ref))))

def jacobian(q):
    """6x5 geometric Jacobian at the TCP (mm/rad, rad/rad)."""
    F = frames(q); tcp = F[-1][:3, 3]
    z = [np.array([0, 0, 1.0])] + [-F[i][:3, 1] for i in (1, 2, 3)] + [F[4][:3, 0]]
    J = np.zeros((6, 5))
    for i in range(5):
        J[:3, i] = np.cross(z[i], tcp - F[i][:3, 3]); J[3:, i] = z[i]
    return J
