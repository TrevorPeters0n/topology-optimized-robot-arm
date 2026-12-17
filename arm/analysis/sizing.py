"""Phase 1 sizing: torque, speed, safety factors, power loss, deflection, power.

Run:  python analysis/sizing.py    -> docs/img/*.png, analysis/sizing_results.json
Uses CAD masses when exports/mass_properties.json exists, otherwise estimates.
"""
import json, math, sys
from pathlib import Path
import numpy as np
A = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(A), str(A / "software"), str(A / "analysis")]
import arm_params as P
from armlib.dynamics import rnea, link_model, mass_matrix, LINKS
from armlib.kinematics import fk, frames
from plotstyle import *
R = {}                                    # everything the report quotes
D = P.DRIVES
src = "CAD" if P.cad_masses() else "estimate"
full, empty = link_model(1.0), link_model(0.0)
q0 = np.zeros(5)

# ---------------------------------------------------------------- 1 statics
tau, tau_e = rnea(q0, links=full), rnea(q0, links=empty)
R["mass_source"] = src
R["static_full"], R["static_empty"] = tau.round(3).tolist(), tau_e.round(3).tolist()
R["link_mass"] = {n: round(l["m"], 3) for n, l in zip(LINKS, full)}
R["inertia_J1_J2"] = [round(mass_matrix(q0, full)[i, i], 3) for i in range(4)]

# --------------------------------- 2 worst case over workspace + acceleration
rng = np.random.default_rng(1)
acc = np.radians([D[j].accel_deg for j in P.JOINTS]); vel = np.radians([D[j].vmax_deg for j in P.JOINTS])
qmin, qmax = np.radians(P.Q_MIN_DEG), np.radians(P.Q_MAX_DEG)
worst = np.zeros(5); worst_static = np.zeros(5)
poses = [q0] + [rng.uniform(qmin, qmax) for _ in range(1500)]
import itertools
signs = list(itertools.product((-1, 1), repeat=4))
for q in poses:
    worst_static = np.maximum(worst_static, np.abs(rnea(q, links=full)))
    for s in (signs if q is q0 else [signs[rng.integers(16)] for _ in range(3)]):
        s5 = np.array([*s, 1.0])
        worst = np.maximum(worst, np.abs(rnea(q, vel * s5, acc * s5, full)))
# J5: object held 35 mm off the roll axis, plus acceleration
obj, off = 0.65, 0.035
t5s = obj * P.G * off; t5 = t5s + obj * off**2 * acc[4] + 2e-4 * acc[4]
worst_static[4], worst[4] = t5s, t5
fric = np.array([0.5, 0, 0, 0, 0.02]); worst = worst + fric      # bearing + belt drag on the unloaded joints
R["worst_static"], R["worst_dynamic"] = worst_static.round(3).tolist(), worst.round(3).tolist()
R["drives"] = {}
for i, j in enumerate(P.JOINTS):
    d = D[j]; T = d.torque_at(d.rpm_design)
    inert = mass_matrix(q0, full)[i, i] if i < 4 else obj * off**2 + 2e-4
    R["drives"][j] = dict(ratio=round(d.ratio, 2), eff=round(d.eff, 3), rpm=d.rpm_design, speed=round(d.vmax_deg, 1),
        T_avail=round(T, 2), SF_static=round(T / worst_static[i], 2) if worst_static[i] > 1e-6 else None,
        SF_dynamic=round(T / worst[i], 2), inertia_ratio=round(inert / d.ratio**2 / (d.motor.rotor_gcm2 * 1e-7), 1),
        T_motor_hold=round(worst_static[i] / d.ratio / d.eff, 3))

# ---------------------------------------------------------- figure: free body
fig, ax = plt.subplots(figsize=(10, 4.3))
ax.axis("off"); ax.set_aspect("equal"); ax.set_xlim(-95, 720); ax.set_ylim(-235, 150)
xs = [0, P.L1, P.L1 + P.L2, P.REACH]
ax.plot(xs, [0] * 4, color="#c9ccd1", lw=14, solid_capstyle="round", zorder=1)
for x, n in zip(xs[:3], ("J2 shoulder", "J3 elbow", "J4 wrist")):
    ax.plot(x, 0, "o", ms=17, mfc="white", mec=INK, mew=2, zorder=3)
    ax.text(x + (80 if x == 0 else 0), 30 if x else 34, n, ha="center", fontsize=10, weight="bold")
ax.plot(P.REACH, 0, "s", ms=13, color=S[1], zorder=3); ax.text(P.REACH + 14, 8, "TCP", va="center", weight="bold")
loads = [(full[1]["com"][0] * 1e3, full[1]["m"], "upper arm +\nelbow drive"),
         (P.L1 + full[2]["com"][0] * 1e3, full[2]["m"], "forearm +\nJ4 motor"),
         (P.L1 + P.L2 + full[3]["com"][0] * 1e3, full[3]["m"], "wrist +\nJ5 drive"), (P.REACH, 1.0, "payload\n(with gripper)")]
for x, m, n in loads:
    F = m * P.G; L = 40 + 4.5 * F
    ax.annotate("", (x, -10 - L), (x, -10), arrowprops=dict(arrowstyle="-|>", lw=2.2, color=S[0]))
    ax.text(x, -16 - L, f"{n}\n{m:.2f} kg = {F:.1f} N\nat {x:.0f} mm", ha="center", va="top", fontsize=8.5, color=INK2)
th = np.linspace(-50, 230, 60) * math.pi / 180
ax.plot(38 * np.cos(th), 38 * np.sin(th), color=S[1], lw=2.2)
ax.annotate("", (38 * math.cos(th[-1]), 38 * math.sin(th[-1])), (38 * math.cos(th[-4]), 38 * math.sin(th[-4])), arrowprops=dict(arrowstyle="-|>", color=S[1], lw=2.2))
ax.text(-50, 62, f"$T_2$ = {tau[1]:.1f} N·m", fontsize=11, weight="bold", ha="left")
for a, b, n in ((0, P.L1, "L1 = 300"), (P.L1, P.L1 + P.L2, "L2 = 180"), (P.L1 + P.L2, P.REACH, "L3 = 130")):
    ax.annotate("", (a, 88), (b, 88), arrowprops=dict(arrowstyle="<->", color="#999", lw=1)); ax.text((a + b) / 2, 94, n + " mm", ha="center", fontsize=9, color=INK2)
ax.set_title(f"Free-body diagram: arm horizontal at full reach, 1 kg payload (masses: {src})")
save(fig, "p1_fbd.png")

# ----------------------------------------------- figure: motor curve and points
fig, ax = plt.subplots(figsize=(8.2, 4.4))
rpm = np.linspace(0, 1500, 300); m = P.MOTOR_48
ax.plot(rpm, [m.pullout(r) for r in rpm], color=S[0], label="Nanotec ST4118L1804-A pull-out, 24 V (published points)")
ax.plot([r for r in m.curve_rpm if r <= 1500], [t for r, t in zip(m.curve_rpm, m.curve_Nm) if r <= 1500], "o", ms=6, color=S[0], mec="white", mew=1.2)
ax.plot(rpm, [m.pullout(r) * P.TORQUE_DERATE for r in rpm], color=S[2], label=f"Design curve = {P.TORQUE_DERATE:.0%} of it")
for j in ("J1", "J2", "J3", "J4"):
    i = P.JOINTS.index(j); d = D[j]; y = worst[i] / d.ratio / d.eff
    ax.plot(d.rpm_design, y, "D", ms=9, color=S[1], mec="white", mew=1.5, zorder=5)
    ax.annotate(f"{j}: {y:.2f} N·m", (d.rpm_design, y), (-78, -4) if j == "J1" else (9, 3), textcoords="offset points", fontsize=9)
ax.plot([], [], "D", color=S[1], label="Worst-case demand at the motor (gravity + acceleration)")
ax.set(xlabel="Motor speed [rpm]", ylabel="Torque [N·m]", ylim=(0, 0.62), xlim=(0, 1500), title="Motor torque available vs needed, 24 V bus")
ax.legend(loc="upper right", fontsize=8.5); save(fig, "p1_motor_curve.png")

# ------------------------------------------------ figure: SF vs joint speed
fig, axs = plt.subplots(1, 4, figsize=(12, 3.2), sharey=True)
for a, j in zip(axs, ("J1", "J2", "J3", "J4")):
    i = P.JOINTS.index(j); d = D[j]; r = np.linspace(20, 900, 200)
    a.plot([d.speed_deg_s(x) for x in r], [d.torque_at(x) / worst[i] for x in r], color=S[0])
    a.plot(d.vmax_deg, d.torque_at(d.rpm_design) / worst[i], "o", ms=9, color=S[1], mec="white", mew=1.5)
    a.axhline(2, color=INK2, lw=1.5, ls=(0, (6, 4))); a.set_title(f"{j}  ({d.ratio:g}:1)"); a.set_xlabel("joint speed [°/s]"); a.set_ylim(0, 6)
    a.annotate(f"{d.torque_at(d.rpm_design)/worst[i]:.1f} at {d.vmax_deg:.0f}°/s", (d.vmax_deg, d.torque_at(d.rpm_design) / worst[i]), (6, 8), textcoords="offset points", fontsize=9)
axs[0].set_ylabel("torque safety factor"); axs[0].text(0.02, 2.08, "required 2.0", transform=axs[0].get_yaxis_transform(), fontsize=8.5, color=INK2)
fig.suptitle("Safety factor on worst-case torque (gravity + acceleration) vs joint speed", x=0.01, ha="left", weight="bold"); fig.tight_layout()
save(fig, "p1_sf_speed.png")

# ------------------------------------------------ 3 spring / elbow-motor trades
q2 = np.radians(np.linspace(P.Q_MIN_DEG[1], 90, 60)); q3 = np.radians(np.linspace(P.Q_MIN_DEG[2], P.Q_MAX_DEG[2], 80))
T2 = {n: np.array([[rnea(np.array([0, a, b, 0, 0]), links=L)[1] for b in q3] for a in q2]) for n, L in (("full", full), ("empty", empty))}
S_sweep = np.linspace(0, 12, 49); cos = np.cos(q2)[:, None]
peak = [max(np.abs(T2["full"] - s * cos).max(), np.abs(T2["empty"] - s * cos).max()) for s in S_sweep]
def crossing(s):      # share of front-workspace poses where J2's net torque is < 1 N*m or reversed
    return 100 * np.mean(np.concatenate([(T2["full"] - s * cos).ravel(), (T2["empty"] - s * cos).ravel()]) < 1.0)
cross = [crossing(s) for s in S_sweep]
best = S_sweep[int(np.argmin(peak))]
R["spring"] = dict(best_Nm=float(best), peak_without=round(peak[0], 2), peak_with=round(min(peak), 2), unloaded_share_without=round(cross[0], 1), unloaded_share_with=round(crossing(best), 1))
fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 3.7))
a.plot(S_sweep, peak, color=S[0]); a.set(xlabel="spring torque with arm horizontal [N·m]", ylabel="worst |J2 torque| [N·m]", title="A spring cuts the peak torque…", ylim=(0, 16))
a.plot(best, min(peak), "o", ms=9, color=S[1], mec="white"); a.annotate(f"best: {min(peak):.1f} N·m", (best, min(peak)), (6, -14), textcoords="offset points")
b.plot(S_sweep, cross, color=S[0]); b.set(xlabel="spring torque with arm horizontal [N·m]", ylabel="share of poses [%]", title="…but unloads the gearbox into its backlash", ylim=(0, 100))
b.plot([0, best], [cross[0], crossing(best)], "o", ms=9, color=S[1], mec="white")
b.annotate(f"{cross[0]:.0f} % without", (0, cross[0]), (2, 12), textcoords="offset points"); b.annotate(f"{crossing(best):.0f} % with best spring", (best, crossing(best)), (-120, 8), textcoords="offset points")
fig.tight_layout(); save(fig, "p1_spring.png")
alt = link_model(1.0, use_cad=True)
m_elb = P.MOTOR_48.mass + P.DRIVER_MASS
R["elbow_motor_at_shoulder_saves_Nm"] = round(m_elb * P.G * 0.275, 2)

# ------------------------------------------------------ 4 power loss and brake
DETENT = 0.022            # N*m, typical 48 mm NEMA 17 (assumption)
SLOTS, R_PIN = P.LOCK["slots"], P.LOCK["r_pin"] / 1e3
R["power_loss"] = {}
for i, j, lev in ((1, "J2", P.REACH), (2, "J3", P.L2 + P.L3)):
    d = D[j]; passive = DETENT * d.ratio / d.eff + 0.04 * tau[i]
    I = mass_matrix(q0, full)[i, i] + P.MOTOR_48.rotor_gcm2 * 1e-7 * d.ratio**2
    al = max(0, (tau[i] - passive) / I); t = math.sqrt(2 * math.radians(90) / al) if al > 0 else None
    th = math.radians(360 / SLOTS) / d.gearbox.ratio
    K = 1 / (1 / d.gearbox.K + 1 / (P.LOCK["hub_K"][j] * d.gearbox.ratio**2))
    v = math.radians(d.vmax_deg); E0 = 0.5 * I * v * v
    R["power_loss"][j] = dict(static=round(tau[i], 2), passive=round(passive, 2), t90=round(t, 2) if t else None,
        drop_mm=round(th * lev, 1), drop_deg=round(math.degrees(th), 2), pin_N=round(tau[i] / d.gearbox.ratio / R_PIN, 1),
        peak_rest=round(tau[i] + math.sqrt(tau[i]**2 + 2 * K * tau[i] * th), 1),
        peak_moving=round(tau[i] + math.sqrt(tau[i]**2 + 2 * K * (tau[i] * th + E0)), 1), gearbox_peak=d.gearbox.T_peak)

# ------------------------------------------------------------- 5 deflection
def series(*k): return 1 / sum(1 / x for x in k)
def shaft_K(d, L): return 80e3 * math.pi * d**4 / 32 / L / 1e3
K = {"J1 bearing stack": 17000.0, "J2 gearbox + shaft": series(P.EG23.K, shaft_K(14, 15)),
     "J3 gearbox + shaft": series(P.EG17.K, shaft_K(8, 13)), "J4 belt": D["J4"].belts[0].stiffness_out()}
R["K"] = {k: round(v) for k, v in K.items()}
lever = {"J1 bearing stack": (1, P.REACH), "J2 gearbox + shaft": (1, P.REACH), "J3 gearbox + shaft": (2, P.L2 + P.L3), "J4 belt": (3, P.L3)}
links_fe = json.loads((A / "topo/link_compliance.json").read_text()) if (A / "topo/link_compliance.json").exists() else None
LINK_ASSUMED = {"Turret": (0.25, 0.12), "Upper arm": (0.45, 0.22), "Forearm": (0.15, 0.10)}
rows = []
for k, v in K.items():
    i, L = lever[k]; rows.append((k, tau[i] / v * L, (tau[i] - tau_e[i]) / v * L))
for k, (t, p) in (links_fe or LINK_ASSUMED).items(): rows.append((k, t, p))
R["deflection"] = {k: [round(t, 3), round(p, 3)] for k, t, p in rows}
R["deflection_total"] = [round(sum(r[1] for r in rows), 2), round(sum(r[2] for r in rows), 2)]
R["deflection_links_from"] = "FE" if links_fe else "assumed"
order = ["J1 bearing stack", "Turret", "J2 gearbox + shaft", "Upper arm", "J3 gearbox + shaft", "Forearm", "J4 belt"]
rd = {k: (t, p) for k, t, p in rows}; y = np.arange(len(order))[::-1]
fig, ax = plt.subplots(figsize=(8.8, 4))
ax.barh(y + 0.19, [rd[k][0] for k in order], 0.34, color=S[0], label=f"arm weight + payload: {R['deflection_total'][0]:.2f} mm total")
ax.barh(y - 0.19, [rd[k][1] for k in order], 0.34, color=S[1], label=f"payload only: {R['deflection_total'][1]:.2f} mm total (target ≤ {P.TIP_DEFLECTION_PAYLOAD_MM:g})")
for yy, k in zip(y, order):
    ax.text(rd[k][0] + .015, yy + .19, f"{rd[k][0]:.2f}", va="center", fontsize=9); ax.text(rd[k][1] + .015, yy - .19, f"{rd[k][1]:.2f}", va="center", fontsize=9)
ax.set_yticks(y, order); ax.set(xlabel="vertical movement at the tool point [mm]", title=f"Tip deflection by source, full reach (links: {R['deflection_links_from']})"); ax.grid(axis="y", visible=False); ax.legend(loc="lower right", fontsize=9)
save(fig, "p1_deflection.png")
# reducer alternatives for J2, payload-only sag at the tip from the reducer alone
alts = [("Printed cycloidal, low (242 N·m/rad)", 242.7), ("Printed cycloidal, REEPLA (764)", 764.4), ("Printed cycloidal, best found (1468)", 1468.0), ("EG23 planetary, PLE60 class (7907)", P.EG23.K)]
R["reducer_sag"] = {n: round((tau[1] - tau_e[1]) / k * P.REACH, 2) for n, k in alts}
fig, ax = plt.subplots(figsize=(8.4, 2.5)); y = np.arange(4)[::-1]; v = list(R["reducer_sag"].values())
ax.barh(y, v, 0.5, color=[S[0]] * 3 + [S[1]]); ax.set_yticks(y, list(R["reducer_sag"])); ax.grid(axis="y", visible=False)
for yy, x in zip(y, v): ax.text(x + .15, yy, f"{x:.1f} mm", va="center", fontsize=9)
ref(ax, P.TIP_DEFLECTION_PAYLOAD_MM, "", axis="x"); ax.set_ylim(-0.95, 3.5); ax.text(2.1, -0.72, "2 mm: target for the whole arm", fontsize=8.5, color=INK2); ax.set(xlabel="tip movement from the J2 reducer alone, 1 kg payload [mm]", title="Why the shoulder reducer is metal"); save(fig, "p1_reducers.png")

# ----------------------------------------------------------------- 6 power
rowsP = {}; tot = 0
for i, j in enumerate(P.JOINTS):
    d = D[j]; Tm = worst[i] / d.ratio / d.eff; w = d.rpm_design * 2 * math.pi / 60
    I = min(d.motor.amps, d.motor.amps * Tm / (d.motor.hold_Nm)); cu = I * I * d.motor.ohm
    rowsP[j] = dict(mech=round(Tm * w, 1), copper=round(cu, 1), total=round(Tm * w + cu + 1.5, 1)); tot += Tm * w + cu + 1.5
aux = dict(gripper_servo=6.0 * 2.0 / 0.88, brakes_hold=2 * 7.2 * 0.35**2 + 1, nodes=2.0)
R["power"] = dict(joints=rowsP, aux={k: round(v, 1) for k, v in aux.items()}, all_joints_peak_W=round(tot + sum(aux.values()), 1), rated_current_bound_W=round(4 * 2.0**2 * 1.6 * 1 + 1.0**2 * 3.6 + tot + sum(aux.values()), 1), psu_W=211)
R["power"]["amps_24V"] = round(R["power"]["all_joints_peak_W"] / 24, 2)
(A / "analysis/sizing_results.json").write_text(json.dumps(R, indent=1)); print(json.dumps(R, indent=1))
