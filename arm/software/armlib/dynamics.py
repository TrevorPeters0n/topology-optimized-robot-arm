"""Rigid-body model and recursive Newton-Euler (SI units inside: m, kg, N*m)."""
from __future__ import annotations
import math, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import arm_params as P
from .kinematics import rot_z, rot_x, rot_pitch

LINKS = ["turret", "upper", "fore", "wrist", "tool"]

def _point(m, com): return dict(m=m, com=np.asarray(com, float), I=np.zeros((3, 3)))

def combine(parts):
    M = sum(p["m"] for p in parts)
    if M <= 0: return dict(m=0.0, com=np.zeros(3), I=np.zeros((3, 3)))
    c = sum(p["m"] * p["com"] for p in parts) / M
    I = np.zeros((3, 3))
    for p in parts:
        d = p["com"] - c; I += p["I"] + p["m"] * (d @ d * np.eye(3) - np.outer(d, d))
    return dict(m=M, com=c, I=I)

def link_model(payload=P.PAYLOAD_KG, use_cad=True):
    """Per-link mass, centre of mass (link frame, m) and inertia about it.

    The gripper is part of `payload` (requirement: 1.0 kg gripper included).
    """
    cad = P.cad_masses() if use_cad else None
    if cad:
        L = {k: dict(m=v["mass_kg"], com=np.array(v["com_mm"]) / 1e3, I=np.array(v["inertia_kgm2"]))
             for k, v in cad["links"].items()}
    else:
        groups = {k: [] for k in LINKS}
        for m, link, x in P.MASS_EST.values(): groups[link].append(_point(m, (x / 1e3, 0, 0)))
        groups["turret"] = [_point(2.5, (0, 0, (P.H_SHOULDER - 20) / 1e3))]
        groups["tool"] = []
        L = {k: combine(v) for k, v in groups.items()}
    L["tool"] = combine([L["tool"], _point(payload, (P.L3 / 1e3, 0, 0))])
    return [L[k] for k in LINKS]

def rnea(q, qd=None, qdd=None, links=None, g=P.G, f_tip=None, wrenches=False):
    """Joint torques (N*m) the drives must supply. f_tip: force on the TCP (world, N).

    wrenches=True also returns, per joint, the (force, moment) that the parent
    applies to the link, at the joint origin and in the link's own frame.
    """
    qd = np.zeros(5) if qd is None else np.asarray(qd, float)
    qdd = np.zeros(5) if qdd is None else np.asarray(qdd, float)
    links = links or link_model()
    Rs = [rot_z(q[0]), rot_pitch(q[1]), rot_pitch(q[2]), rot_pitch(q[3]), rot_x(q[4])]
    ps = [np.zeros(3), np.array([0, 0, P.H_SHOULDER]) / 1e3, np.array([P.L1, 0, 0]) / 1e3,
          np.array([P.L2, 0, 0]) / 1e3, np.zeros(3)]
    ax = [np.array([0, 0, 1.0])] + [np.array([0, -1.0, 0])] * 3 + [np.array([1.0, 0, 0])]
    w = np.zeros(3); dw = np.zeros(3); a = np.array([0, 0, g]); F = []; N = []
    R0 = np.eye(3)
    for i in range(5):
        Rt = Rs[i].T; R0 = R0 @ Rs[i]
        a = Rt @ (a + np.cross(dw, ps[i]) + np.cross(w, np.cross(w, ps[i])))
        w_p = Rt @ w
        dw = Rt @ dw + ax[i] * qdd[i] + np.cross(w_p, ax[i] * qd[i]); w = w_p + ax[i] * qd[i]
        c, m, I = links[i]["com"], links[i]["m"], links[i]["I"]
        ac = a + np.cross(dw, c) + np.cross(w, np.cross(w, c))
        F.append(m * ac); N.append(I @ dw + np.cross(w, I @ w))
    f = np.zeros(3); n = np.zeros(3); tau = np.zeros(5); W = [None] * 5
    if f_tip is not None:
        ft = R0.T @ np.asarray(f_tip, float); f = -ft; n = np.cross([P.L3 / 1e3, 0, 0], -ft)
    for i in reversed(range(5)):
        c = links[i]["com"]
        if i == 4: f_c, n_c = f, n
        else:
            f_c = Rs[i + 1] @ f; n_c = Rs[i + 1] @ n + np.cross(ps[i + 1], f_c)
        f = F[i] + f_c; n = N[i] + np.cross(c, F[i]) + n_c
        tau[i] = n @ ax[i]; W[i] = (f.copy(), n.copy())
    return (tau, W) if wrenches else tau

def mass_matrix(q, links=None):
    links = links or link_model(); M = np.zeros((5, 5))
    for i in range(5):
        e = np.zeros(5); e[i] = 1; M[:, i] = rnea(q, None, e, links, g=0.0)
    return M
