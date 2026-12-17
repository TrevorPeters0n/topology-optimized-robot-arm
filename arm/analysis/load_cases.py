"""Load cases of the three optimised links from recursive Newton-Euler.

Sweep: arm poses over the joint ranges x every sign combination of the design accelerations,
all joints at their design speed, 1.0 kg at the TCP. For each pose the wrench at every
interface is collected; the cases kept are the ones that maximise a force or moment component,
plus the plain horizontal static pose and the power-loss lock impact from sizing.py.
Output: analysis/load_cases.json and load_cases.md (used by topo/make_setups.py and fea_check.py)."""
from __future__ import annotations
import itertools, json, math, sys
from pathlib import Path
import numpy as np
A = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(A), str(A / "software")]
import arm_params as P
from armlib.kinematics import rot_z, rot_x, rot_pitch, jacobian, frames
from armlib.dynamics import rnea, link_model, mass_matrix
J = json.loads(P.MASS_JSON.read_text()); SIZ = json.loads((A / "analysis/sizing_results.json").read_text())
ACC = np.radians([P.DRIVES[j].accel_deg for j in P.JOINTS]); VEL = np.radians([P.DRIVES[j].vmax_deg for j in P.JOINTS])
LK = link_model()
LINKNAMES = ["turret", "upper", "fore", "wrist", "tool"]

def lump(link, names):
    cs = [c for c in J["components"] if c["link"] == link and any(c["name"].startswith(n) for n in names)]
    m = sum(c["mass_kg"] for c in cs); return m, sum(c["mass_kg"] * np.array(c["com_mm"]) for c in cs) / m

def motion(q, qd, qdd):
    """Per link: proper acceleration of the origin (gravity included), w, dw in the link frame."""
    Rs = [rot_z(q[0]), rot_pitch(q[1]), rot_pitch(q[2]), rot_pitch(q[3]), rot_x(q[4])]
    ps = [np.zeros(3), np.array([0, 0, P.H_SHOULDER]) / 1e3, np.array([P.L1, 0, 0]) / 1e3, np.array([P.L2, 0, 0]) / 1e3, np.zeros(3)]
    ax = [np.array([0, 0, 1.0])] + [np.array([0, -1.0, 0])] * 3 + [np.array([1.0, 0, 0])]
    w = np.zeros(3); dw = np.zeros(3); a = np.array([0, 0, P.G]); out = []
    for i in range(5):
        Rt = Rs[i].T; a = Rt @ (a + np.cross(dw, ps[i]) + np.cross(w, np.cross(w, ps[i]))); wp = Rt @ w
        dw = Rt @ dw + ax[i] * qdd[i] + np.cross(wp, ax[i] * qd[i]); w = wp + ax[i] * qd[i]; out.append((a, w, dw))
    return out

def inertial(m, r_mm, mot):
    """Force a lump exerts on its link (N) = -m (a - g)."""
    a, w, dw = mot; r = r_mm / 1e3
    return -m * (a + np.cross(dw, r) + np.cross(w, np.cross(w, r)))

def shift(F, M, frm, to):           # mm, N, N*mm
    return F, M + np.cross(np.asarray(frm, float) - np.asarray(to, float), F)

UP = lump("upper", ["EG17", "J3 "]); TU = lump("turret", ["EG23", "J2 "]); MO = lump("fore", ["J4 motor", "J4 driver", "pulley 16T J4"])
SELF = {k: next(c["mass_kg"] for c in J["components"] if c["name"] == k + "_link") for k in ("turret", "upper", "fore")}
PT = dict(turret=np.array([0, 41.0, P.H_SHOULDER]), upper=np.array([P.L1, 51.0, 0.0]), web=np.array([P.L2 - P.DRIVES["J4"].belts[0].centre, -31.5, 0]),
          brgM=np.array([P.L2, -30.5, 0.0]), brgP=np.array([P.L2, 30.5, 0.0]))
T_PRE = 40.0                        # N per strand, J4 belt pretension

def interface_loads(q, qd, qdd):
    tau, W = rnea(q, qd, qdd, LK, wrenches=True); mot = motion(q, qd, qdd); out = {}
    # upper arm: wrench at the J3 web (gearbox face)
    R = rot_pitch(q[2]); F = -R @ W[2][0]; M = -R @ W[2][1] * 1e3
    F, M = shift(F, M, (P.L1, 0, 0), PT["upper"]); f = inertial(UP[0], UP[1], mot[1]) ; M = M + np.cross(UP[1] - PT["upper"], f); F = F + f
    F = F + inertial(SELF["upper"] / 2, PT["upper"], mot[1]); out["upper"] = {"web": (F, M)}
    # turret: wrench at the gearbox pad
    R = rot_pitch(q[1]); F = -R @ W[1][0]; M = -R @ W[1][1] * 1e3
    F, M = shift(F, M, (0, 0, P.H_SHOULDER), PT["turret"]); f = inertial(TU[0], TU[1], mot[0]); M = M + np.cross(TU[1] - PT["turret"], f); F = F + f
    F = F + inertial(SELF["turret"] / 2, PT["turret"], mot[0]); out["turret"] = {"pad": (F, M)}
    # forearm: belt and motor on the web, the rest shared by the two J4 bearings
    R = rot_pitch(q[3]); F = -R @ W[3][0]; M = -R @ W[3][1] * 1e3                          # about the J4 axis
    st = P.DRIVES["J4"].belts[0]; R2, r1 = P.pitch_dia(st.t_out, 2) / 2, P.pitch_dia(st.t_in, 2) / 2; C = st.centre
    sa = (R2 - r1) / C; ca = math.sqrt(1 - sa * sa); dT = tau[3] * 1e3 / R2                # strand difference
    T1, T2 = T_PRE + dT / 2, T_PRE - dT / 2
    # strands as seen from the motor: the upper one is tight when the wrist lifts (tau > 0)
    o = np.array([P.L2 - C, -41.4, 0.0])
    fl, fu = T2 * np.array([ca, 0, -sa]), T1 * np.array([ca, 0, sa])
    pl, pu = o + r1 * np.array([-sa, 0, -ca]), o + r1 * np.array([-sa, 0, ca])
    Fb = fl + fu; Mb = np.cross(pl - PT["web"], fl) + np.cross(pu - PT["web"], fu)
    fm = inertial(MO[0], MO[1], mot[2]); Fw = Fb + fm; Mw = Mb + np.cross(MO[1] - PT["web"], fm)
    j4 = np.array([P.L2, 0, 0]); Fr = F - Fb; Mr = M - (np.cross(pl - j4, fl) + np.cross(pu - j4, fu))
    Fr = Fr + inertial(SELF["fore"] / 2, j4, mot[2])
    h = 30.5                                                                              # bearing planes at y = -h, +h
    Fp = np.array([(Fr[0] - Mr[2] / h) / 2, 0, (Fr[2] + Mr[0] / h) / 2]); Fm = Fr - Fp
    out["fore"] = {"web": (Fw, Mw), "brgM": (Fm, np.zeros(3)), "brgP": (Fp, np.zeros(3))}
    out["_res"] = Mr[1]; return tau, out

def lock_case(j, peak, q_deg):
    """Accelerations right after joint j stops dead on its lock: tau_j = peak."""
    q = np.radians(q_deg); z = np.zeros(5); t0 = rnea(q, z, z, LK); Mm = mass_matrix(q, LK); e = np.zeros(5); e[j] = (peak - t0[j]) / Mm[j, j]
    return q, z, e

def main():
    grid = list(itertools.product((0,), (-15, 0, 45, 90, 135, 165), (-150, -90, -45, 0, 45, 90, 150), (-110, -55, 0, 55, 110), (0, 90)))
    signs = list(itertools.product((-1, 1), repeat=5)); rec = []
    for qd_ in grid:
        for s in signs:
            q = np.radians(qd_); v = np.array(s) * VEL; a = np.array(s) * ACC
            tau, o = interface_loads(q, v, a); rec.append((qd_, s, o))
    res = {}; key = dict(upper="web", turret="pad", fore=None)
    lab = ["Fx", "Fy", "Fz", "Mx", "My", "Mz"]
    for link in ("turret", "upper", "fore"):
        if link == "fore":       # resultant at J4 (forces) and the two bearing loads
            V = np.array([np.concatenate([np.r_[o["fore"]["brgM"][0], o["fore"]["brgP"][0], o["fore"]["web"][0]]]) for _, _, o in rec]); names = ["bearing -Y Fx", "-Y Fy", "bearing -Y Fz", "bearing +Y Fx", "+Y Fy", "bearing +Y Fz", "motor web Fx", "web Fy", "motor web Fz"]
            pick = [2, 5, 0, 3, 1, 8]
        else:
            V = np.array([np.r_[o[link][key[link]]] for _, _, o in rec]); names = lab; pick = [4, 3, 5, 2, 0, 1]
        chosen = []; cases = []
        q0 = np.zeros(5); _, o = interface_loads(q0, np.zeros(5), np.zeros(5))
        cases.append(dict(name="Static, arm horizontal", q_deg=[0] * 5, acc="none", loads=o[link], weight=1.0))
        for c in pick:
            k = int(np.argmax(np.abs(V[:, c])))
            if any(np.linalg.norm(V[k] - V[i]) < 0.12 * np.linalg.norm(V[k]) for i in chosen): continue
            chosen.append(k); qd_, s, o = rec[k]
            cases.append(dict(name=f"Max {names[c]}", q_deg=list(qd_), acc="".join("+" if x > 0 else "-" for x in s), loads=o[link], weight=0.6))
        j = {"turret": 1, "upper": 1, "fore": 2}[link]; pk = SIZ["power_loss"]["J2" if j == 1 else "J3"]["peak_moving"]
        q, z, e = lock_case(j, pk, [0, 0, 0, 0, 0]); _, o = interface_loads(q, z, e)
        cases.append(dict(name=f"Power loss, J{j+1} lock impact", q_deg=[0] * 5, acc=f"tau{j+1}={pk:.1f} N*m", loads=o[link], weight=0.2))
        for c in cases: c["loads"] = {k: dict(F=np.round(v[0], 3).tolist(), M=np.round(v[1], 1).tolist()) for k, v in c["loads"].items()}
        res[link] = cases
    # payload-only increment, arm horizontal (deflection budget)
    g = globals(); full = LK; g["LK"] = link_model(payload=1e-9); _, o0 = interface_loads(np.zeros(5), np.zeros(5), np.zeros(5)); g["LK"] = full
    _, o1 = interface_loads(np.zeros(5), np.zeros(5), np.zeros(5))
    res["payload_only"] = {l: {k: dict(F=(o1[l][k][0] - o0[l][k][0]).round(3).tolist(), M=(o1[l][k][1] - o0[l][k][1]).round(1).tolist()) for k in o1[l]} for l in ("turret", "upper", "fore")}
    res["points"] = {k: v.tolist() for k, v in PT.items()}; res["evaluated"] = len(rec); res["max_belt_balance_error_Nmm"] = max(abs(o["_res"]) for _, _, o in rec)
    (A / "analysis/load_cases.json").write_text(json.dumps(res, indent=1))
    md = ["# Load cases for the topology-optimised links", "",
          f"Generated by `load_cases.py`: {len(rec):,} pose and acceleration combinations (6 x 7 x 5 x 2 poses, all 32 sign combinations), every joint at design speed and design acceleration at once, 1.0 kg at the tool point.",
          "Forces in N, moments in N·mm, in the link's own frame, at the interface point listed. The 'acc' column is the sign of the acceleration of J1..J5.", ""]
    for link, t in (("turret", "Turret: wrench on the EG23 face pad (0, 41, 210)"), ("upper", "Upper arm: wrench on the elbow web (300, 51, 0)"), ("fore", "Forearm: J4 motor web, 6806 bearing (-Y cheek), 608 bearing (+Y cheek)")):
        md += [f"## {t}", "", "| # | Case | Pose q1..q5 [deg] | acc | Interface | Fx | Fy | Fz | Mx | My | Mz |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for i, c in enumerate(res[link], 1):
            for k, v in c["loads"].items():
                md.append(f"| {i} | {c['name']} | {', '.join(map(str, c['q_deg']))} | {c['acc']} | {k} | " + " | ".join(f"{x:.1f}" for x in v["F"]) + " | " + " | ".join(f"{x:.0f}" for x in v["M"]) + " |")
        md.append("")
    md += ["Supports: the turret is held at its Ø56 spindle boss, the upper arm at the 14 mm coupling bolts, the forearm at the 8 mm coupling bolts.",
           "Own weight: half of each link's mass is applied at its loaded end (conservative; the tool does not apply distributed self-weight).",
           f"J4 belt: {T_PRE:.0f} N pretension per strand plus the strand difference that carries the joint torque; the pull loads both the motor web and the bearings."]
    (A / "analysis/load_cases.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md[34:60])); print("belt balance error", res["max_belt_balance_error_Nmm"])
if __name__ == "__main__": main()
