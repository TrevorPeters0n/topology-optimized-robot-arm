"""Supply, fuse, wire, hold-up and CAN bus-load numbers. Writes electrical_sizing.json and power_and_safety.md (tables only)."""
import json, math, sys
from pathlib import Path
A = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(A))
import arm_params as P
R = json.loads((A / "analysis/sizing_results.json").read_text())["power"]
AWG = {18: (21.0, 10.0), 20: (33.3, 7.5), 22: (53.0, 5.0), 24: (84.2, 3.0)}          # mOhm/m, chassis-wiring limit used here (A)
V = P.BUS_V; out = {}

# ---- currents. Bound: every motor at its full phase current (two sine phases: P = I^2 R) plus the peak joint power, at 92 % driver efficiency
cu = {j: d.motor.amps**2 * d.motor.ohm for j, d in P.DRIVES.items()}; mech = {j: R["joints"][j]["mech"] for j in P.JOINTS}
amp = {j: (cu[j] + mech[j]) / 0.92 / V for j in P.JOINTS}; trunk = amp["J3"] + amp["J4"] + amp["J5"]
coil = V / P.LOCK["coil_ohm"]; sol = 2 * coil; servo_W = R["aux"]["gripper_servo"]; logic = (servo_W + R["aux"]["nodes"]) / 0.88 / V + 0.022
out["amps"] = dict(amp, arm_trunk=trunk, solenoids_pull=sol, logic=logic, total=sum(amp.values()) + sol + logic)
out["psu_A"] = 8.8; out["psu_use"] = out["amps"]["total"] / 8.8

# ---- fuses protect the wire. At least 1.5 x the bound and 3 A (5 A for the trunk), so charging the drives' input capacitors does not blow them
def blade(i, lo=3): return next(f for f in (1, 2, 3, 5, 7.5, 10) if f >= max(1.5 * i, lo))
F = [("F1", "J1 drive", amp["J1"], 20, 0.5), ("F2", "J2 drive", amp["J2"], 20, 0.9), ("F3", "arm motor trunk (J3, J4, J5)", trunk, 18, 1.8), ("F4", "lock solenoids", sol, 22, 1.2), ("F5", "logic and gripper (always on)", logic, 22, 0.3)]
out["fuses"] = [dict(id=i, load=n, amps=a, fuse=blade(a, dict(F3=5, F4=2).get(i, 3)), awg=g, wire_limit=AWG[g][1], length=L, drop=2 * L * AWG[g][0] / 1e3 * a) for i, n, a, g, L in F]
assert all(f["fuse"] <= f["wire_limit"] for f in out["fuses"])

# ---- relay hold-up: Omron G2R-1A-E DC24 (datasheet: 1100 ohm, releases between 70 % and 15 % of 24 V)
Rc, C, Rs = 1100.0, 220e-6, 47.0; V0 = V * Rc / (Rc + Rs); t = lambda frac, kc=1.0: Rc * C * kc * math.log(V0 / (frac * V))
out["holdup"] = dict(C_uF=220, R_series=Rs, V0=V0, t_min=t(0.70, 0.8), t_typ=t(0.35), t_max=t(0.15, 1.2), inrush_A=V / Rs)
th = math.radians(P.DRIVES["J2"].vmax_deg); out["holdup"]["j2_stop_s"] = P.DRIVES["J2"].vmax_deg / (2 * P.DRIVES["J2"].accel_deg)

# ---- energy returned to the bus
J1 = json.loads((A / "analysis/sizing_results.json").read_text())["inertia_J1_J2"]; J = J1[0] if isinstance(J1, (list, tuple)) else J1
w1 = math.radians(P.DRIVES["J1"].vmax_deg); Ek = 0.5 * float(J) * w1**2; lower = 14.55 * th
out["regen"] = dict(J1_kinetic_J=Ek, J2_lowering_W=lower, copper_W=sum(cu.values()), bus_V_if_all_kept=math.sqrt(V**2 + 2 * Ek / 1.5e-3))

# ---- CAN load at 500 kbit/s: 11-bit frame = 47 bits + 8 n, worst-case stuffing (34 + 8 n - 1) / 4
bits = lambda n: 47 + 8 * n + (34 + 8 * n - 1) // 4
fr = [("position reports, 5 drives", 250, 8), ("speed reports, 5 drives", 100, 4), ("position targets, 5 drives", 250, 8), ("replies to targets", 250, 3), ("sync trigger", 50, 2), ("PC heartbeat", 10, 3), ("drive poll and reply", 100, 3), ("node status", 20, 6)]
out["can"] = dict(rows=[(n, hz, b, hz * bits(b) / 1e3) for n, hz, b in fr]); out["can"]["kbit_s"] = sum(r[3] for r in out["can"]["rows"]); out["can"]["load"] = out["can"]["kbit_s"] / 500

# ---- cable bundle through the 18 mm spindle bore: 2x18, 2x20 J2, 3x20 servo, 3x22 locks (silicone OD), one shielded pair
ods = [2.3] * 2 + [1.8] * 5 + [1.7] * 3 + [4.6]; out["bundle"] = dict(fill=sum(d * d for d in ods) / 18.0**2, wires=len(ods))
i_s = servo_W / 6.0; R_s = 2 * 1.9 * AWG[20][0] / 1e3; out["servo"] = dict(A=i_s, drop=i_s * R_s, V=6.0 - i_s * R_s); assert out["servo"]["V"] > 4.8
(A / "electronics/electrical_sizing.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))
