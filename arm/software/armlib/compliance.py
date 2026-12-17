"""Elastic sag of the arm from the sizing stiffnesses and the FE link results, and its correction.

`sag(q)` predicts how far each joint and link bends under gravity; `compensated(q)` returns the
command that puts the LOADED tool where q says it should be. Values come from analysis/; replace
them with measured ones after the stiffness test in electronics/bring_up_guide.md."""
from __future__ import annotations
import json, math
import numpy as np
import arm_params as P
from .dynamics import rnea, link_model
_f = P.ROOT / "analysis/sizing_results.json"
K = json.loads(_f.read_text())["K"] if _f.exists() else {}
K_JOINT = np.array([np.inf, K.get("J2 gearbox + shaft", 5676), K.get("J3 gearbox + shaft", 1220), K.get("J4 belt", 1676), np.inf])
def _links():
    """Equivalent joint-side stiffness of the links: rotation at each link's end per joint torque."""
    f = P.ROOT / "analysis/fea_results.json"; inv = np.zeros(5)
    if not f.exists(): return inv
    R = json.loads(f.read_text()); t = rnea(np.zeros(5)); lev = {1: P.REACH, 2: P.L2 + P.L3, 3: P.L3}
    for k, i, l in (("turret", 1, P.REACH), ("upper", 2, P.L2 + P.L3), ("fore", 3, P.L3)):
        if k in R: inv[1] += R[k]["tip_static_mm"] / P.REACH / t[1]         # lumped at the shoulder, scaled with its torque
    return inv
def sag(q, payload=P.PAYLOAD_KG, links=None):
    """Joint-equivalent deflection [rad] (negative = droops) under gravity at pose q."""
    tau = rnea(q, None, None, links or link_model(payload)); return -(tau / K_JOINT + tau * _links() + tau * np.array([0, 1 / K.get("J1 bearing stack", 17000), 0, 0, 0]))
def compensated(q, payload=P.PAYLOAD_KG, links=None):
    return np.asarray(q, float) - sag(q, payload, links)
