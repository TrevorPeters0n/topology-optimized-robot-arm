"""Writes analysis/01_sizing.md from sizing_results.json so the text can never drift from the numbers."""
import json, sys
from pathlib import Path
A = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(A))
import arm_params as P
R = json.loads((A / "analysis/sizing_results.json").read_text()); d = R["drives"]; pl = R["power_loss"]; df = R["deflection"]
sf, se = R["static_full"], R["static_empty"]
rows = "\n".join(f"| {j} | {v['ratio']:g}:1 | {v['speed']:g} °/s at {v['rpm']:g} rpm | {v['T_avail']:.1f} | {R['worst_static'][i]:.2f} | {R['worst_dynamic'][i]:.2f} | **{v['SF_dynamic']:.2f}** | {v['inertia_ratio']:g} |"
                 for i, (j, v) in enumerate(d.items()))
defl = "\n".join(f"| {k} | {t:.2f} | {p:.2f} |" for k, (t, p) in df.items())
m = R["link_mass"]
txt = f"""# Phase 1: sizing and architecture

Masses used: **{R['mass_source']}** (upper arm with elbow drive {m['upper']} kg, forearm with J4 motor {m['fore']} kg, wrist {m['wrist']} kg, payload 1.0 kg at the tool point, gripper included).
Regenerate with `python analysis/sizing.py && python analysis/write_sizing_doc.py`.

## 1. Static torque, derived

![](../docs/img/p1_fbd.png)

Sum of moments about the shoulder axis with the arm horizontal (every weight acts straight down, so each lever arm is its horizontal distance):

$$T_2 = g\\sum_i m_i x_i \\qquad T_3 = g\\sum_{{i \\in \\text{{beyond elbow}}}} m_i (x_i - L_1) \\qquad T_4 = g\\sum_{{i \\in \\text{{beyond wrist}}}} m_i (x_i - L_1 - L_2)$$

| Joint | This calculation | Your estimate | Empty gripper-less arm |
|---|---|---|---|
| J2 shoulder | **{sf[1]:.1f} N·m** | 13.5 N·m | {se[1]:.1f} N·m |
| J3 elbow | **{sf[2]:.1f} N·m** | 4.5 N·m | {se[2]:.1f} N·m |
| J4 wrist pitch | **{sf[3]:.2f} N·m** | ~1 N·m | {se[3]:.2f} N·m |

The same numbers come out of the recursive Newton-Euler code, which is unit-tested against the gradient of potential energy. Agreement with your hand estimate is within {abs(sf[1]/13.5-1)*100:.0f} % at the shoulder.

## 2. Torque with acceleration, and the safety factor

Newton-Euler over 1,500 random poses with every joint at its speed limit and ± its acceleration limit. "Available" is the motor curve × {P.TORQUE_DERATE:g} × ratio × efficiency.

| Joint | Ratio | Speed limit | Available [N·m] | Worst static | Worst with acceleration | Safety factor | Load/rotor inertia |
|---|---|---|---|---|---|---|---|
{rows}

![](../docs/img/p1_motor_curve.png)
![](../docs/img/p1_sf_speed.png)

**Motor curve source.** Nanotec ST4118L1804-A at 24 V (48.5 mm NEMA 17, 1.8 A, 3.3 mH, 0.50 N·m), as tabulated in the PrintDB project from Nanotec's product page. StepperOnline's own curve page refuses automated access, so I could not read it. The transfer is justified by the electrical corner speed, which scales with V/(I·L): 24/(1.8·3.3) = 4.04 for Nanotec and 24/(2.0·3.0) = 4.00 for the 17HS19-2004S1. I did **not** scale the curve up by the motor's higher holding torque (0.59 vs 0.50 N·m), which leaves about 15 % in hand on top of the {1-P.TORQUE_DERATE:.0%} derating.

**NEMA 17 vs NEMA 23 at the shoulder.** NEMA 17 at 100:1 reaches a safety factor of {d['J2']['SF_dynamic']:.2f} at {d['J2']['speed']:g} °/s, inside your 18-30 °/s window, so by your own rule NEMA 23 is not needed.

## 3. Ways to reduce shoulder torque

* **Elbow motor at the shoulder:** saves only {R['elbow_motor_at_shoulder_saves_Nm']:.1f} N·m ({R['elbow_motor_at_shoulder_saves_Nm']/sf[1]*100:.0f} %) because the gearbox must stay at the elbow, and adds a 300 mm torque belt whose stretch would add sag. Rejected.
* **Gravity spring:** the best spring ({R['spring']['best_Nm']:g} N·m) cuts peak J2 torque from {R['spring']['peak_without']:.1f} to {R['spring']['peak_with']:.1f} N·m. But the share of poses where the shoulder gearbox is nearly unloaded or reversed rises from {R['spring']['unloaded_share_without']:.0f} % to {R['spring']['unloaded_share_with']:.0f} %. Gravity is what holds a planetary gearbox against one tooth flank; take it away and its 20 arcmin of backlash (3.5 mm at the tip) becomes real play. Rejected.

![](../docs/img/p1_spring.png)

## 4. What happens when power is lost

A 50:1 planetary is backdrivable. Motor detent (0.022 N·m assumed) and friction hold about {pl['J2']['passive']:.1f} N·m at J2 against {pl['J2']['static']:.1f} N·m of gravity, so the arm would fall through 90° in about {pl['J2']['t90']:.1f} s, and the forearm in {pl['J3']['t90']:.1f} s.

**Solution: a spring-applied pin lock on the gearbox input shaft of J2 and J3**, the same principle as the brakes in UR cobots. A solenoid holds a 6 mm pin out of a {P.LOCK['slots']}-slot wheel; lose power and the spring drops the pin in. It sits after the belt, so it also catches a broken belt.

| | J2 | J3 |
|---|---|---|
| Pin shear force at full load | {pl['J2']['pin_N']:.0f} N | {pl['J3']['pin_N']:.0f} N |
| Largest drop before the pin seats | {pl['J2']['drop_deg']}° = {pl['J2']['drop_mm']} mm at the tip | {pl['J3']['drop_deg']}° = {pl['J3']['drop_mm']} mm |
| Peak gearbox torque, caught from rest | {pl['J2']['peak_rest']:.0f} N·m | {pl['J3']['peak_rest']:.0f} N·m |
| Peak gearbox torque, caught at full speed | {pl['J2']['peak_moving']:.0f} N·m | {pl['J3']['peak_moving']:.0f} N·m |
| Gearbox momentary rating | {pl['J2']['gearbox_peak']:.0f} N·m | {pl['J3']['gearbox_peak']:.0f} N·m |

Peak torque uses the energy balance $T_{{pk}} = T + \\sqrt{{T^2 + 2K(T\\theta + \\tfrac12 I\\omega^2)}}$. The wheel hub is rubber (K = {P.LOCK['hub_K']['J2']:g} and {P.LOCK['hub_K']['J3']:g} N·m/rad at the input shaft); with a rigid hub the full-speed case would exceed the momentary rating.

## 5. Deflection

**Target: ≤ {P.TIP_DEFLECTION_PAYLOAD_MM:g} mm of tip movement when the 1 kg payload is applied at full reach, excluding backlash.** Sag from the arm's own weight is repeatable, so the controller subtracts it; what the payload adds is what you notice.

| Source | Weight + payload [mm] | Payload only [mm] |
|---|---|---|
{defl}
| **Total** | **{R['deflection_total'][0]:.2f}** | **{R['deflection_total'][1]:.2f}** |

Link rows: {R['deflection_links_from']}. Gearbox stiffness is the catalogue value for the PLE 60/40 class (2.3 and 0.7 N·m/arcmin); StepperOnline does not publish it for the EG series, so **this is the least certain number here** and the bring-up guide has a test for it.

![](../docs/img/p1_deflection.png)
![](../docs/img/p1_reducers.png)

## 6. Power

Every joint at its worst torque and speed at once, plus the gripper, locks and nodes: {R['power']['all_joints_peak_W']:.0f} W, or {R['power']['amps_24V']:.1f} A at 24 V. With every motor also drawing full rated current it is {R['power']['rated_current_bound_W']:.0f} W. The 211 W supply (LRS-200-24) covers that {211/R['power']['rated_current_bound_W']:.1f}×.

**24 V, not 48 V:** the SERVO42D and SERVO57D manual (V1.0.9, section 1.3 and 14.1) limits the supply to 12-24 V. The speed lost to 24 V is already in the motor curve above.
"""
(A / "analysis/01_sizing.md").write_text(txt, encoding="utf8"); print("wrote analysis/01_sizing.md")
