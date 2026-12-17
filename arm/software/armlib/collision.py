"""Fast self-collision and bench check with capsules (see analysis/validate_collision.py for
the comparison with the exact CAD meshes). Capsules are in link frames: (p0, p1, radius)."""
from __future__ import annotations
import numpy as np
import arm_params as P
from .kinematics import frames
H = P.H_SHOULDER; _m2 = 69.71; _t = np.radians(P.J3_MOTOR_ANGLE_DEG); _u = np.array([np.cos(_t), np.sin(_t)]) * 59.0
CAPS = {
    "base":   [((-66, 10, 45), (-66, -45, 45), 52), ((0, 0, 10), (0, 0, 70), 46), ((-80, -60, 100), (-80, -60, 104), 21), ((40, 40, 4), (40, -60, 4), 24)],
    "turret": [((0, 0, 100), (0, 0, 112), 54), ((0, 14, 130), (0, 14, 215), 46), ((0, -70, H), (0, 8, H), 40), ((-_m2, -84, H), (-_m2, -8, H), 27), ((45, -83, H), (72, -83, H), 13)],
    "upper":  [((0, 61, 0), (0, 62, 0), 32), ((35, 61, 20), (262, 61, 20), 26), ((35, 61, -20), (262, 61, -20), 26), ((P.L1, 80, 0), (P.L1, 142, 0), 36),
               ((P.L1 + _u[0], 80, _u[1]), (P.L1 + _u[0], 135, _u[1]), 28), ((P.L1 + 22, 152, -44), (P.L1 + 32, 152, -68), 13)],
    "fore":   [((0, 37, 0), (0, 37, 0.1), 26), ((45, 6, 0), (95, 6, 0), 42), ((110, 22, 0), (P.L2, 22, 0), 26), ((110, -22, 0), (P.L2, -22, 0), 26), ((68, -42, 0), (P.L2, -42, 0), 9)],
    "wrist":  [((-8, 0, 0), (30, 0, 0), 27), ((0, -42, 0), (0, -41, 0), 42), ((-5, 0, 46), (30, 0, 46), 31)],
    "tool":   [((64, 0, 0), (84, 0, 0), 28), ((98, -24, 0), (98, 24, 0), 32), ((115, -18, 0), (130, -18, 0), 14), ((115, 18, 0), (130, 18, 0), 14)],
}
CAPS["fore"][4] = ((P.L2 - 112.3, -42, 0), (P.L2, -42, 0), 9)
ORDER = ["base", "turret", "upper", "fore", "wrist", "tool"]
PAIRS = [("base", "upper"), ("base", "fore"), ("base", "wrist"), ("base", "tool"), ("turret", "fore"), ("turret", "wrist"), ("turret", "tool"), ("upper", "wrist"), ("upper", "tool"), ("fore", "tool")]
FLOOR_LINKS = ("fore", "wrist", "tool", "upper")

def seg_dist(a0, a1, b0, b1):
    """Distance between segment sets (N,3) x (M,3) -> (N,M)."""
    d1 = (a1 - a0)[:, None]; d2 = (b1 - b0)[None]; r = a0[:, None] - b0[None]
    a = (d1 * d1).sum(-1); e = (d2 * d2).sum(-1); f = (d2 * r).sum(-1); c = (d1 * r).sum(-1); b = (d1 * d2).sum(-1); den = a * e - b * b
    s = np.where(den > 1e-9, np.clip((b * f - c * e) / np.where(den > 1e-9, den, 1), 0, 1), 0.0); t = (b * s + f) / e
    tc = np.clip(t, 0, 1); s = np.clip(np.where(t < 0, -c, np.where(t > 1, b - c, s * a)) / a, 0, 1)
    return np.linalg.norm(r + d1 * s[..., None] - d2 * tc[..., None], axis=-1)

_P0 = {k: np.array([c[0] for c in v], float) for k, v in CAPS.items()}; _P1 = {k: np.array([c[1] for c in v], float) for k, v in CAPS.items()}; _R = {k: np.array([c[2] for c in v], float) for k, v in CAPS.items()}

def place(q):
    T = [np.eye(4)] + frames(q)[:5]; W = {}
    for k, M in zip(ORDER, T): W[k] = (_P0[k] @ M[:3, :3].T + M[:3, 3], _P1[k] @ M[:3, :3].T + M[:3, 3])
    return W

def collisions(q, margin=3.0, floor=True):
    """List of colliding pairs [(link_a, link_b, gap_mm)]; 'bench' is the table."""
    W = place(np.asarray(q, float)); out = []
    for a, b in PAIRS:
        g = float((seg_dist(*W[a], *W[b]) - _R[a][:, None] - _R[b][None]).min())
        if g < margin: out.append((a, b, g))
    if floor:
        for k in FLOOR_LINKS:
            g = float((np.minimum(W[k][0][:, 2], W[k][1][:, 2]) - _R[k]).min())
            if g < margin: out.append((k, "bench", g))
    return out
def is_free(q, margin=3.0): return not collisions(q, margin)
def path_free(q_fn, T, n=40): return all(is_free(q_fn(t)) for t in np.linspace(0, T, n))
