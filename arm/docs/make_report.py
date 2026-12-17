"""docs/report.pdf: numbers come from the result files, figures from docs/img.   python make_report.py"""
import html, json, re, subprocess, sys, tempfile, time
from pathlib import Path
A = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(A), str(A / "software"), str(A / "docs")]
import numpy as np
from PIL import Image
from latex2mathml.converter import convert
import arm_params as P, make_bom
from armlib.dynamics import link_model, LINKS
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"; TMP = Path(tempfile.gettempdir()) / "arm_report"; TMP.mkdir(exist_ok=True)
J = lambda p: json.loads((A / p).read_text(encoding="utf8"))
R, F, B0, MI, CV, CL = J("analysis/sizing_results.json"), J("analysis/fea_results.json"), J("topo/baseline/fea_baseline.json"), J("topo/merged/merge_info.json"), J("analysis/collision_validation.json"), J("analysis/clearance.json")
PP, PT = J("exports/print_parts.json"), J("exports/print_times.json")
D, df, dt, pl = R["drives"], R["deflection"], R["deflection_total"], R["power_loss"]
hours = sum(PT[r["name"]]["seconds"] * r["qty"] for r in PP) / 3600; kg = sum(PT[r["name"]]["grams"] * r["qty"] for r in PP) / 1000; npr = sum(r["qty"] for r in PP)
joints = df["J1 bearing stack"][1] + df["J2 gearbox + shaft"][1] + df["J3 gearbox + shaft"][1] + df["J4 belt"][1]; links = df["Turret"][1] + df["Upper arm"][1] + df["Forearm"][1]
base_links = sum(B0[k]["tip_payload_mm"] for k in ("turret", "upper", "fore"))
H, figs, secs = [], [0], []

def inline(t):
    t = re.sub(r"\$(?!\d)(.+?)\$", lambda m: convert(m[1]), t); t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t); t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
    return re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', t)
def p(*t): H.extend(f"<p>{inline(x)}</p>" for x in t)
def ul(*t): H.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in t) + "</ul>")
def ol(*t): H.append("<ol>" + "".join(f"<li>{inline(x)}</li>" for x in t) + "</ol>")
def h1(t): secs.append(t); H.append(f'<h1 id="s{len(secs)}">{len(secs)}&ensp;{t}</h1>')
def h2(t): H.append(f"<h2>{inline(t)}</h2>")
def eq(t): H.append(f'<div class="eq">{convert(t, display="block")}</div>')
def table(head, rows, cls="", cap=""):
    num = [all(re.match(r"^[\s*≤≥≈<>−+-]*[$£]?\d", str(r[i])) and len(str(r[i])) < 16 for r in rows) for i in range(len(head))]
    th = "".join(f'<th{" class=n" if n else ""}>{inline(h)}</th>' for h, n in zip(head, num))
    tb = "".join("<tr>" + "".join(f'<td{" class=n" if n else ""}>{inline(str(c))}</td>' for c, n in zip(r, num)) + "</tr>" for r in rows)
    H.append(f'<table class="{cls}">' + (f"<caption>{inline(cap)}</caption>" if cap else "") + f"<thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table>")
def img(f, px=1900):
    f, box = f if isinstance(f, tuple) else (f, None); s = Path(f) if Path(f).is_absolute() else A / "docs/img" / f; o = TMP / (s.parent.name + "_" + s.stem + ".jpg"); im = Image.open(s).convert("RGB")
    if box: im = im.crop(tuple(round(b * q) for b, q in zip(box, (*im.size, *im.size)))); o = o.with_name(o.stem + "_crop.jpg")
    if im.width > px: im = im.resize((px, round(im.height * px / im.width)), Image.LANCZOS)
    im.save(o, quality=88, subsampling=0); return o.name
def fig(f, cap, w=100, px=1900):
    fs = f if isinstance(f, list) else [f]; ws = w if isinstance(w, (list, tuple)) else [w / len(fs)] * len(fs); figs[0] += 1
    pics = "".join(f'<img src="{img(x, px)}" style="width:{q - (1 if len(fs) > 1 else 0)}%">' for x, q in zip(fs, ws))
    H.append(f"<figure><div class=row>{pics}</div><figcaption><b>Figure {figs[0]}.</b> {inline(cap)}</figcaption></figure>")
def note(t): H.append(f'<div class="note">{inline(t)}</div>')

# ============================================================== content
h1("Summary")
p(f"This is a complete design for a five-joint bench arm: {P.REACH:.0f} mm reach, 1 kg payload with the gripper included, NEMA 17 motors on every joint and three topology-optimised links. CAD, print files, wiring, firmware, control program, parts list and build guides are in the project folder. **Nothing has been printed, bought or powered yet.** Every number below is a calculation, a simulation or a catalogue value, and section 11 separates them.")
table(["Requirement", "Result", "Met?"], [
    ["Reach ~610 mm", f"{P.REACH:.0f} mm from the shoulder axis to the gripper's V-groove", "Yes"],
    ["Payload 1.0 kg with gripper", "Gripper 0.199 kg, so the object can weigh **0.80 kg**", "Yes"],
    ["NEMA 17 unless the sums say otherwise", f"NEMA 17 on all five joints. Torque safety factor {D['J2']['SF_dynamic']:.1f} at the shoulder, {D['J5']['SF_dynamic']:.2f} at the lowest joint (J5)", "Yes"],
    ["Tip deflection ≤ 2 mm from the payload", f"**{dt[1]:.2f} mm** raw. The control program can aim higher by the predicted sag to cancel it", "**No**, corrected in software"],
    ["Link strength, safety factor ≥ 2", f"Lowest {min(F[k]['SF_min'] for k in F):.1f}, in the turret during a power-loss catch", "Yes"],
    ["Budget $600-1,000", f"**${make_bom.tot:,.0f}** before shipping; ${make_bom.est:,.0f} of it is estimated prices", "Yes"],
    ["Every print fits the Voron 0.2 or P1S", f"{npr} pieces; the upper arm is split in two. {hours:.0f} h and {kg:.1f} kg of filament", "Yes"],
    ["Arm must not fall when power is lost", f"Spring pins lock J2 and J3 within {pl['J2']['drop_mm']:.0f} mm of tip movement", "Yes, on paper"],
    ["GUI runs without hardware", "Simulation and emulated-drive modes both run", "Yes"]], "wide3")
h2("What you should know before you spend money")
ol("**Measure five parts first.** StepperOnline's pages block automated reading, so the bolt patterns of the two gearboxes and the two couplings are typical catalogue values. Order those, one drive and one lock solenoid, then follow `docs/hardware_checklist.md` before printing a link.",
   "**The lock solenoid is the least certain purchase.** Sellers rate the same part number at 2.5 N and at 5 N. The lock needs more than 2.5 N at a 6 mm gap. Test it on a scale.",
   f"**The deflection target is missed by {dt[1] - 2:.2f} mm.** The gearboxes, belt and base bearing use {joints:.2f} mm of the 2 mm before any link bends. Section 7 gives the options.",
   "**The E-stop is a careful hobby design, not a certified one.** A welded relay contact and a jammed lock pin are not caught by hardware.")

h1("The design at a glance")
fig(["pose_reach.png", "pose_pick.png", "pose_park.png"], "Full reach, picking from the bench, and the parked pose. Blue, orange and green are the three optimised links: turret, upper arm and forearm. Parked, the weight sits over the base and the locks carry almost nothing.", [42, 33, 25])
names = (("base yaw", "two GT2 belt stages"), ("shoulder", "2:1 belt + EG23-G50 planetary"), ("elbow", "1:1 belt + EG17-G50 planetary"), ("wrist pitch", "GT2 belt"), ("wrist roll", "GT2 belt, pancake motor"))
table(["Joint", "Range", "Drive", "Ratio", "Top speed", "Home sensor at"], [[f"J{i+1} {n}", f"{P.Q_MIN_DEG[i]:.0f}° to {P.Q_MAX_DEG[i]:.0f}°", d, f"{D[f'J{i+1}']['ratio']:.0f}:1", f"{D[f'J{i+1}']['speed']:g} °/s", f"{P.HOME_DEG[i]:.0f}°"] for i, (n, d) in enumerate(names)])
table(["Moving part", "Mass [kg]", "Carries"], [[n, f"{R['link_mass'][k]:.2f}" if k != "tool" else "0.045 + 1.0", w] for n, k, w in (("Turret", "turret", "spindle, J2 gearbox, motor, lock"), ("Upper arm", "upper", "J3 gearbox, motor and lock at the elbow"), ("Forearm", "fore", "J4 motor"), ("Wrist", "wrist", "J5 motor, roll bearings"), ("Roll hub + payload", "tool", "gripper counted inside the 1 kg"))])
p("**Layout.** The upper arm runs beside the turret and the forearm steps back inside it, so the gripper moves in the plane of the J1 axis. That keeps the inverse kinematics closed-form, with no sideways offset. All five motors carry their own closed-loop drive, so only motor power, the two-wire CAN bus, the lock wires and the gripper's servo lead run up the arm.")
fig(["sec_base.png", "sec_shoulder.png"], "Cut through the base (left) and shoulder (right). Two taper roller bearings 52 mm apart carry the tipping moment, and six M5 × 120 bolts clamp turret, spindle and bearing preload together. At the shoulder the belt, the orange rubber-mounted lock wheel and the pin sit on the gearbox's fast input shaft.", [43, 45])

h1("Sizing")
h2("Static torque")
fig("p1_fbd.png", "Free-body diagram with the arm horizontal, the worst static case for the shoulder.", 92)
c = {n: l for n, l in zip(LINKS, link_model(1.0))}; xs = {"upper": 0, "fore": P.L1, "wrist": P.L1 + P.L2, "tool": P.L1 + P.L2}
arm_x = lambda k: xs[k] / 1000 + float(c[k]["com"][0])
X = {k: (c[k]["m"], arm_x(k)) for k in xs}
p("All weights act straight down, so each lever arm is a horizontal distance. Moments about the shoulder axis, with masses from the final CAD:")
eq(r"T_2 = g\sum_i m_i x_i = 9.81\,(" + " + ".join(f"{a:.3f}\\cdot {b:.3f}" for a, b in X.values()) + r") = " + f"{P.G * sum(a * b for a, b in X.values()):.1f}" + r"\ \mathrm{N\,m}")
eq(r"T_3 = g\sum_{i>2} m_i (x_i - L_1) = " + f"{R['static_full'][2]:.2f}" + r"\ \mathrm{N\,m} \qquad T_4 = g\sum_{i>3} m_i (x_i - L_1 - L_2) = " + f"{R['static_full'][3]:.2f}" + r"\ \mathrm{N\,m}")
p(f"The hand estimates in the brief were 13.5, 4.5 and about 1 N·m, so they hold: the shoulder is {(R['static_full'][1] / 13.5 - 1) * 100:.0f} % higher than the estimate with the final masses.")
h2("Torque with acceleration")
p("The recursive Newton-Euler algorithm adds inertia, centrifugal and gyroscopic terms. I ran it over 1,500 random poses with every joint at its speed and acceleration limit. Available torque is the motor's pull-out curve at that speed, derated by 20 %:")
eq(r"T_{avail} = 0.8\; T_{motor}(n)\; i\; \eta \qquad SF = T_{avail} / \max |T_{RNEA}|")
table(["Joint", "Available [N·m]", "Static [N·m]", "With acceleration [N·m]", "Safety factor"], [[j, f"{D[j]['T_avail']:.1f}", f"{R['worst_static'][i]:.2f}", f"{R['worst_dynamic'][i]:.2f}", f"**{D[j]['SF_dynamic']:.2f}**"] for i, j in enumerate(P.JOINTS)])
fig("p1_motor_curve.png", "Motor torque against speed, with the worst demand of each joint. The curve belongs to a near-identical Nanotec motor, because StepperOnline's own curve could not be read.", 72)
fig("p1_sf_speed.png", f"Safety factor against joint speed. At the shoulder NEMA 17 holds a factor of {D['J2']['SF_dynamic']:.1f} at {D['J2']['speed']:g} °/s, inside the brief's 18-30 °/s window, so NEMA 23 is not needed.", 100)
h2("Why a metal planetary gearbox and not a printed reducer")
fig("p1_reducers.png", "Tip movement from the shoulder reducer alone when the 1 kg payload is applied. The printed cycloidal values are measured stiffnesses from published tests; the planetary value is for its catalogue class.", 78)
p("A printed cycloidal drive is strong enough and cheap, but too soft: the best published one uses up the whole deflection target at one joint. A worm gear would hold the arm without power, but its 1° of play means 10 mm at the tip. Gravity closes the planetary gearbox's backlash in most poses. J1 and J5 have no such preload, so they use belts only.")
p(f"A balancing spring was also checked. It cuts the peak shoulder torque from {R['spring']['peak_without']:.1f} to {R['spring']['peak_with']:.1f} N·m, but the share of poses where the gearbox floats inside its backlash rises from {R['spring']['unloaded_share_without']:.0f} % to {R['spring']['unloaded_share_with']:.0f} %. It was rejected.")
fig("p1_spring.png", "Effect of a balancing spring at the shoulder.", 86)
h2("When the power goes")
p(f"A 50:1 planetary can be driven backwards. Without a brake the shoulder would fall through 90° in about {pl['J2']['t90']:.1f} s. Purchased brakes cost £150-290 each, so J2 and J3 get a spring-driven 6 mm pin that drops into a 12-slot wheel on the gearbox's input shaft. A solenoid holds it out while the arm works. The wheel sits on a TPU ring, because a rigid one would shock the gearbox. The peak torque follows from the energy balance:")
eq(r"T_{pk} = T + \sqrt{T^2 + 2K\left(T\theta + \tfrac{1}{2} I \omega^2\right)}")
table(["", "J2", "J3"], [["Furthest drop at the tip before the pin seats", f"{pl['J2']['drop_mm']} mm", f"{pl['J3']['drop_mm']} mm"], ["Peak gearbox torque, caught from rest", f"{pl['J2']['peak_rest']:.0f} N·m", f"{pl['J3']['peak_rest']:.0f} N·m"], ["Peak gearbox torque, caught at full speed", f"**{pl['J2']['peak_moving']:.0f} N·m**", f"**{pl['J3']['peak_moving']:.0f} N·m**"], ["Gearbox momentary rating", f"{pl['J2']['gearbox_peak']:.0f} N·m", f"{pl['J3']['gearbox_peak']:.0f} N·m"]])
note(f"The margin at full speed is thin ({(1 - pl['J2']['peak_moving'] / pl['J2']['gearbox_peak']) * 100:.0f} % and {(1 - pl['J3']['peak_moving'] / pl['J3']['gearbox_peak']) * 100:.0f} %) and depends on the stiffness of a printed rubber ring. The checklist has a test for that stiffness. The normal E-stop brakes the motors first, so this case only happens when mains power fails during a fast move.")

h1("Kinematics and workspace")
p(r"With $\phi$ as the tool's pitch, the closed-form inverse solution is:")
eq(r"q_1 = \mathrm{atan2}(y, x) \qquad r_w = \sqrt{x^2+y^2} - L_3\cos\phi \qquad z_w = z - H - L_3\sin\phi")
eq(r"\cos q_3 = \frac{r_w^2 + z_w^2 - L_1^2 - L_2^2}{2 L_1 L_2}")
eq(r"q_2 = \mathrm{atan2}(z_w, r_w) - \mathrm{atan2}(L_2 \sin q_3,\; L_1 + L_2\cos q_3) \qquad q_4 = \phi - q_2 - q_3")
p("The sign of $q_3$ gives elbow-up or elbow-down, and adding 180° to $q_1$ gives a backward-reaching pair. The solver tests all of them against the joint limits and keeps the one nearest the present pose. Tests confirm that forward and inverse kinematics undo each other and that the URDF gives the same tool position.")
fig("p2_workspace.png", "Reachable area from 220,000 random poses that pass the collision check. Darker cells can be reached with more tool angles.", 100)
p(f"**Collision check.** The control program uses capsules and boxes around the parts. I compared it with the real part meshes in {CV['poses']:,} random poses: it missed {CV['missed']} collisions and gave {CV['false_alarm']} false alarms ({CV['false_alarm'] / CV['poses'] * 100:.1f} %). The smallest gap between moving links over the full wrist and elbow range is {CL['forearm to wrist and gripper']['gap_mm']:.1f} mm, between the forearm and the roll pulley.")

h1("Mechanical design")
p("Everything is drawn in build123d from one parameter file, `arm_params.py`. The same numbers feed the torque calculation, the inverse kinematics, the URDF and the GUI.")
fig(["sec_elbow.png", "sec_wrist.png"], "Cut through the elbow (left) and wrist (right), seen from above. The forearm hangs on the gearbox shaft through a clamped flange coupling. At the wrist the cable path runs through the hollow roll shaft to the gripper.", [42, 56])
fig("ex_base.png", "Base, exploded.", 66)
fig("ex_shoulder.png", "Shoulder drive, exploded. The same module, with a smaller gearbox, drives the elbow.", 94)
fig("ex_elbow.png", "Elbow drive, exploded. The gearbox, motor and lock ride on the upper arm.", 84)
fig("ex_fore.png", "Forearm and wrist pitch, exploded. The J4 belt runs outside the forearm on the large purple pulley.", 84)
fig("ex_wrist.png", "Wrist roll and gripper, exploded. One printed pinion drives both jaws, so they stay centred.", 92)
p("**Conventional parts.** The base, wrist, pulleys and gripper were not optimised: bearings and gear teeth already fix their shape. The printed pulleys use the true GT2 tooth profile.")
p("**Found while writing the assembly guide.** Going through the build screw by screw exposed faults that the interference check cannot see. Roll-retainer screws engaged their nuts by 0.1 mm, the gripper's hub screws had no tool access, the servo's ear holes were 2.5 mm too close, and the upper-arm bolts were longer than the pockets they go in through. All are fixed in the files.")

h1("Topology optimisation")
p("The links were generated with Topology Optimizer (`github.com/TrevorPeters0n/topology-optimizer`), a public GPU program, through its command line. It was used as it is, without changes.")
h2("Method for each link")
ol("**Load cases.** 13,440 combinations of pose and acceleration through the dynamics code. The extremes of each force and moment component become load cases, plus the power-loss catch: seven for the turret and forearm, eight for the upper arm.",
   "**Design space.** The free volume around motors, belts and neighbouring links. Bearing seats, bolt faces and bores are fixed.",
   "**Optimise** for least compliance at a fixed amount of material, 3 mm minimum wall.",
   "**Merge** the result with the exact CAD interfaces, so bores and faces are true circles and planes.",
   "**Verify** with a separate finite-element program on the merged part, under every load case.")
fig("topo_fore.png", "Forearm: design space, raw result, and the part after the merge.", 100)
fig("topo_turret.png", "Turret. The optimiser built a closed box around the gearbox.", 76)
fig("topo_upper.png", "Upper arm. It chose a hollow closed section, which is also what a textbook would pick for bending plus twist.", 41)
fig("topo_compare.png", "Hand-drawn first-pass plates (top) and the optimised links that replaced them (bottom). Both have the same interfaces.", 86)
h2("First round: strong but not stiff")
V1 = dict(turret=0.175, upper=0.260, fore=0.125)
p(f"Round 1 weighted the motion load cases. The links came out light and strong, but the payload sag of the three together was 2.1 mm. So in round 2 the payload alone became a load case with 65 % of the weight. Its compliance equals the payload force times the tip sag this link causes, which is exactly the quantity to reduce. The sag fell to {links:.2f} mm for {1000 * (sum(F[k]['mass_kg'] for k in F) - sum(V1.values())):.0f} g more material.")
fig("p4_compare.png", f"Mass and tip sag of each link. The hand-drawn plates have the same interfaces but were never tuned, so treat them as a starting point rather than a fair rival. Together they sagged {base_links:.1f} mm.", 80)
h2("How much material")
fig("p4_vf_sweep.png", "Sag against mass for five material fractions per link, on a coarser grid. Circles mark the chosen fraction. For the turret and upper arm 36 % is the knee. The forearm still gains above 19 %, but each gram there also loads the elbow and shoulder.", 100)
fig("p4_convergence.png", "Convergence. Each run starts on a coarse grid and finishes on a fine one. The steps come from the tool tightening its material penalty and edge sharpness in stages, so the curve is not expected to fall steadily.", 96)
h2("Results")
st = {"turret": ("Turret", 1.409), "upper": ("Upper arm", 5.720), "fore": ("Forearm", 2.309)}   # payload compliance [N mm] from topo/runs/*_v2/log.txt
table(["Link", "Mass", "Lowest safety factor", "In load case", "Payload sag", "Payload sag, optimiser", "Payload + arm weight"], [[n, f"{MI[k]['mass_kg'] * 1000:.0f} g", f"**{F[k]['SF_min']:.1f}**", min(F[k]["cases"], key=lambda c: c["SF"])["name"], f"{F[k]['tip_payload_mm']:.2f} mm", f"{q / P.G:.2f} mm", f"{F[k]['tip_static_mm']:.2f} mm"] for k, (n, q) in st.items()])
p("The sag columns give the tip movement this link causes. The two programs agree within 4 % on the upper arm and 11 % on the forearm. They differ on the turret because the optimiser holds the whole spindle boss rigid, while my check holds only its lower face and loads only the four bolts. This report uses my values throughout.")
fig("p4_sf.png", "Safety factor in every load case. Each is the lower of two values: von Mises stress against 33 MPa, and the stress pulling layers apart against 24 MPa.", 84)
box = (0.1, 0.04, 1, 0.98)
fig([("fea_turret.png", box), ("fea_fore.png", box)], "Stress in the power-loss catch, turret (left) and forearm (right). Deformation is exaggerated; the thin dark seams come from smoothing the picture, not from the part.", 100)
fig(("fea_upper.png", (0, 0.15, 1, 0.83)), "Stress in the upper arm in the same event.", 74)
p("**Printing.** All three merged links are watertight. The optimised forearm needs support and patient clean-up. Two repairs followed the merge: 1 mm of clearance to the roll pulley, and a turret roof thickened from 1.4 back to 3 mm.")
p("**Notes on the tool** are in `docs/topo_feature_requests.md`: seven items. The most useful fix would be to write the result files even when the thickness check fails.")

h1("Tip deflection")
eq(r"\delta = \sum_j \frac{\tau_j}{K_j}\, L_j + \sum_{links} \delta_k \qquad \text{payload only: } \tau_j \rightarrow \tau_j^{1\,kg} - \tau_j^{0}")
fig("p1_deflection.png", f"Where the tip movement comes from at full reach. The payload adds {dt[1]:.2f} mm; the arm's own weight accounts for the rest of the {dt[0]:.1f} mm.", 88)
p(f"The metal parts alone reach {joints:.2f} mm, so shape optimisation could not realistically meet 2 mm by itself. Three ways forward:")
ul("**Correct it in software (done).** The program computes the sag for the present pose and payload and aims higher. Tick *Correct for sag*. If the real stiffness is 20 % off, about 1 mm of error remains at full reach, so do the dial-gauge test in the bring-up guide and enter the measured values.".replace("*Correct for sag*", "“Correct for sag”"),
   f"**Stiffer elbow gearbox.** J3 is the largest single item ({df['J3 gearbox + shaft'][1]:.2f} mm). The shoulder's larger EG23 size there would cut it, at the price of more weight at the elbow and a lower shoulder margin. I have not worked that variant through.",
   f"**Stiffer filament for the links.** They contribute {links:.2f} mm in ABS. A filament twice as stiff would halve that, which still leaves about {joints + links / 2:.1f} mm.")
note("The gearbox stiffness is the least certain number in this report. StepperOnline does not publish it, so I used the catalogue class of the same size. Backlash is not included.")

h1("Electronics")
fig(A / "electronics/out/block_diagram.png", "System block diagram.", 100, 2300)
table(["", "MKS SERVO42D, CAN", "TMC5160 + microcontroller", "Octopus Pro + Klipper"], [["Lost steps", "**Encoder on every motor**", "No detection", "No detection"], ["Motor wiring up the arm", "**4 wires, shared by all motors**", "4 per motor", "4 per motor"], ["Drives and control", "**≈ $165**", "≈ $180", "≈ $250"], ["Multi-axis timing", "20 ms frames over CAN", "Best", "Very good"], ["Work needed", "One small helper board", "All motion firmware", "New kinematics module"]], "wide4", "Control options compared (full version in `electronics/comparison.md`)")
p("**Choice: SERVO42D over CAN.** Two joints hold a load against gravity, so noticing a lost step matters more than perfect path timing.")
p("**Position after power-up.** The drives forget their position, so each joint has a hall sensor and a magnet and must home after every power-up. Encoders on the joint outputs would avoid that but add $60-90 and three more bus nodes.")
p("**A safety finding from the manual.** When a SERVO42D detects a stall it *releases* the motor. On the shoulder that would drop the arm. This protection is therefore switched off on J2, J3 and J4. The PC watches the following error instead, and reacts by stopping, holding and locking.".replace("*releases*", "<i>releases</i>"))
h2("E-stop sequence")
ol("The button's first contact tells the base node, which broadcasts a stop to all drives.", "The lock solenoids switch off and springs push the pins in.", "The second contact opens the relay coil. A capacitor holds the relay for about 0.25 s so the motors can brake, then motor power drops.")
p("The gripper supply stays on, so the object is not dropped. If the laptop dies, the base node notices within 0.5 s. If the base node dies, the second contact still cuts the power and the pins still fall.")
table(["Fuse", "Feeds", "Worst current", "Fuse size", "Wire"], [["F1", "J1 drive", "0.43 A", "3 A", "20 AWG"], ["F2", "J2 drive", "0.60 A", "3 A", "20 AWG"], ["F3", "J3, J4, J5 drives", "1.13 A", "5 A", "18 AWG"], ["F4", "Lock solenoids", "0.60 A", "2 A", "22 AWG"], ["F5", "Base node and gripper, always on", "0.76 A", "3 A", "22 AWG"]], "", "The 24 V, 8.8 A supply is loaded to 40 % in the worst case")
fig((A / "electronics/out/harness_arm.png", (0, 0.475, 1, 1)), "Power and gripper part of the arm harness. The CAN chain and home sensors are on the other drawings in `electronics/out`. All 82 wires, with colour, gauge, length and pins, are in `wire_list.csv`.", 100, 2600)
fig([A / "exports/renders/control_box_open.png", A / "exports/renders/control_box_closed.png"], "Control box and E-stop pod. Mains parts sit behind a wall of their own in one corner. No custom circuit board is needed: the helper circuit fits on perfboard.", 78)

h1("Software")
fig("gui_line.png", "The control program in simulation. The blue line is the path of the tool.", 92)
p("The program has joint and Cartesian jogging, straight-line moves, teach and playback, homing, E-stop, live torque and sag estimates, and saved programs. Moves are time-synchronised: all joints start and stop together, and each stays inside its own speed and acceleration limits. The whole path is checked for limits and collisions before it starts.")
top = (0.688, 0.005, 0.995, 0.215)
fig([("gui_blocked.png", top), ("gui_estop.png", top)], "The status panel in two situations. Left: a move that would hit the bench is refused before it starts. Right: after an E-stop.", 94)
table(["Backend", "What it talks to", "Use"], [["`sim`", "An ideal arm in memory", "Try programs, teach offline"], ["`emulated`", "Software copies of the five drives and the base node, speaking the CAN protocol from the manual", "Test the communication layer without hardware"], ["`can`", "The real arm through the CANable", "Operation"]], "", "The three interchangeable backends")
p("**Firmware.** One ESP32 runs the E-stop, locks, relay and gripper. Its logic is plain C++, so the tests compile it on the PC and step through button bounce, lost heartbeat, voltage loss and clock rollover.")
p("**Tests.** All 50 automated tests pass. They cover kinematics, dynamics, motion limits, protocol bytes from the manual, homing, E-stop, a crashed PC, a silent drive, a blocked joint and long moves at real speed. The last one was added after the emulator exposed a fault: each drive was polled about every 500 ms, the same as its own time-out, so long moves could stop short. All drives are now polled every 100 ms.")

h1("Printing, cost and assembly")
fig("prints_a.png", "Printed parts in their print orientation (1 of 2).", 96)
fig("prints_b.png", "Printed parts in their print orientation (2 of 2).", 96)
p(f"Slicing every file with OrcaSlicer gives **{hours:.0f} h and {kg:.2f} kg** in total on one printer. Parts that also fit the Voron can run in parallel. The longest single print is the turret, at {PT['turret']['seconds'] / 3600:.0f} h. Only the two rubber lock rings are TPU; the rest is ABS.")
table(["Group", "Cost"], [[g, f"${sum(b[3] * b[4] for b in r):,.0f}"] for g, r in make_bom.G.items()] + [["**Total, before shipping**", f"**${make_bom.tot:,.0f}**"]])
p("`docs/BOM.md` has part numbers, suppliers, quantities and links. `docs/assembly_guide.md` goes through the build step by step, with the exploded views from section 5.")

h1("What is checked and what is not")
table(["Item", "How it was checked", "Result"], [
    ["Joint torques", "Hand formula, Newton-Euler and energy gradient", "All three agree"], ["Link strength and stiffness", "Two separate FE programs", "Stiffness within 4-11 %; the turret differs for a known reason"],
    ["Parts fit together", "Solid intersection at home and 14 extreme poses", "Only intended overlaps (belts on pulleys, press fits)"], ["Collision model", f"{CV['poses']:,} poses against real meshes", "None missed"],
    ["Print fit, watertight", "All 30 files against the printer sizes", "All pass"], ["Slicing", "OrcaSlicer on all files", "All slice"], ["Communication and stop logic", "Automated tests on emulated hardware", "All pass"]], "wide3", "Checked by calculation or simulation")
sf_margin = min(F[k]["SF_min"] for k in F) / 2
table(["Item", "Why it matters", "How to settle it"], [
    ["Gearbox and coupling bolt patterns", "Wrong holes in a 15 h print", "Measure before printing; change `arm_params.py`"], ["Solenoid force", "The lock may not release", "Luggage scale"], ["Gearbox stiffness", "Sets about half of the deflection", "Dial-gauge test"],
    ["TPU ring stiffness", "Sets the shock in the gearbox", "Weight test in the checklist"], ["ABS strength: 33 and 24 MPa, E = 2,100 MPa", "Typical values, not measured on the printer used", f"Margins are at least {sf_margin:.1f} times the required factor"], ["ESP32 sketch", "Its logic is tested on the PC, but it was **not compiled with the ESP32 tools**, which are not installed", "Compile in the Arduino IDE; expect small fixes"],
    ["Real CAN hardware", "The emulator follows the manual; a real drive may differ", "Bench scan in the bring-up guide, one drive first"],
    ["J1 tuning", "The load is about 150 times the motor's rotor inertia, so J1 may overshoot or ring", "Start at 30 % speed, then tune the drive's gains"], ["Wrist without power", "J4 has no lock and can sag", "Park before switching off"], ["Fatigue, creep and heat", "Not analysed", "Check the J1 preload and screws after the first day and first month"]], "wide3", "Not verified yet")

h1("Design decisions")
p("The main choices. The full log with alternatives is `docs/decisions.md`.")
table(["Decision", "Reason"], [["Metal planetary gearboxes at J2 and J3, belts elsewhere", "Stiffness; gravity hides the gearbox backlash only at J2 and J3"], ["Pin locks in place of purchased brakes", "About $10 per joint against £150 or more"], ["Deflection target of 2 mm from the payload, kept although it is missed", "It is the honest measure of what a user will notice"], ["Payload sag as the main optimisation goal", "Strength was never the limit"], ["ABS for the links", "Both printers handle it, and it tolerates warm motors. PLA creeps"], ["Upper arm split 150 mm from the shoulder", "Fits the P1S; two dowels and four M5 bolts"], ["Hall sensors, no output encoders", "Cheaper and simpler. Bus addresses are reserved for adding them later"], ["One helper board in the control box", "Keeps electronics off the forearm"], ["E-stop on its own pod", "It belongs on the operator's side of the bench, outside the arm's reach"],
    ["build123d without its MCP server", "The library was used directly, and renders of every part were inspected"]], "wide2")
h2("Next steps, in order")
ol(r"Run the simulation: `.\.venv\Scripts\python.exe arm\software\gui.py`.", "Order the parts at the top of `docs/hardware_checklist.md` and measure them.", "Correct `arm_params.py`, run `cad/build_all.py`, and print the small parts first, then the links.", "Build one joint module (J3) and test its lock on the bench before anything else.", "Assemble, wire and follow `electronics/bring_up_guide.md`.")
h2("Where to find things")
table(["Folder", "Content"], [["`arm_params.py`", "Every dimension, ratio, mass and limit"], ["`analysis/`", "Sizing with derivations, load cases, finite-element and collision checks"], ["`cad/`, `exports/`", "Part scripts; STL, STEP, assembly STEP and renders"], ["`topo/`", "Optimiser setups, logs, merged links, sweep"], ["`electronics/`", "Comparison, harness, block diagram, power and safety, CAN protocol, bring-up guide"], ["`software/`, `urdf/`", "GUI, kinematics, motion, drivers, firmware, tests; robot description"], ["`docs/`", "This report, decisions, BOM, print list, assembly guide, hardware checklist"]], "files long")
h2("Main sources")
p("[MKS SERVO42D/57D CAN manual V1.0.9](https://github.com/makerbase-motor/MKS-SERVO42D-57D) · [Omron G2R relay datasheet](https://omronfs.omron.com/en_US/ecb/products/pdf/en-g2r.pdf) · [Motor torque curve, PrintDB](https://github.com/Jumpybeetroot/PrintDB/pull/5) · printed cycloidal stiffness: ResearchGate publications 382981952 and 396394421 · [Mean Well LRS-200](https://octopart.com/part/mean-well/LRS-200-24) · [JF-0530B, 2.5 N listing](https://fluxelectronix.com/?p=85878) · prices: linked line by line in `docs/BOM.md`.")

h1("Appendix: every load case")
p("Own finite-element check on the final merged parts, 1.5 mm elements. Forces and moments of each case are in `analysis/load_cases.md`. Stresses within two elements of a held or loaded face are left out, because a rigid support makes them artificially high.")
nm = {"turret": "Turret", "upper": "Upper arm", "fore": "Forearm"}
table(["Link", "Load case", "Von Mises [MPa]", "Between layers [MPa]", "Safety factor", "Tip, vertical [mm]"], [[nm[k], x["name"], f"{x['vm_max']:.1f}", f"{x['layer_max']:.1f}", f"{x['SF']:.1f}", f"{x['tip_mm'][2]:+.2f}".replace("-", "−")] for k in nm for x in F[k]["cases"]], "long")
p("In the power-loss cases the tip moves furthest for an instant and then returns. The last column is in the link's own frame.")

# ============================================================== layout
CSS = """@page{size:Letter;margin:17mm 17mm 18mm;@bottom-right{content:counter(page);font:9pt 'Segoe UI';color:#666}@bottom-left{content:'Robot arm v1: design report';font:9pt 'Segoe UI';color:#666}}
@page:first{margin:0;@bottom-right{content:''}@bottom-left{content:''}}
*{box-sizing:border-box}body{font:10.3pt/1.5 'Segoe UI',sans-serif;color:#1b1b1a;margin:0}p{margin:0 0 8pt}a{color:#1f5fae;text-decoration:none}code{font:9.2pt Consolas,monospace;background:#f1f2f4;padding:0 3px;border-radius:3px}
h1{font-size:19pt;line-height:1.2;margin:22pt 0 9pt;padding-top:9pt;border-top:2.5pt solid #1b1b1a;break-after:avoid}h2{font-size:12.5pt;margin:14pt 0 5pt;break-after:avoid}ul,ol{margin:0 0 9pt;padding-left:17pt}li{margin-bottom:4pt}
figure{margin:9pt 0 13pt;break-inside:avoid;text-align:center}.row{display:flex;justify-content:center;align-items:center;gap:1%}img{display:block;max-height:205mm;object-fit:contain}figcaption{font-size:9pt;line-height:1.4;color:#4c4c4a;text-align:left;margin:6pt 4%}
table{border-collapse:collapse;width:100%;margin:7pt 0 12pt;font-size:9.3pt;line-height:1.38;break-inside:avoid}th{text-align:left;border-bottom:1.2pt solid #1b1b1a;padding:3.5pt 7pt 3.5pt 0;vertical-align:bottom}td{border-bottom:.5pt solid #d4d6d9;padding:3.8pt 7pt 3.8pt 0;vertical-align:top}th.n,td.n{text-align:right;font-variant-numeric:tabular-nums;padding-right:12pt}caption{text-align:left;font-weight:600;padding-bottom:4pt}
td.n{white-space:nowrap}.long{break-inside:auto!important}.long tr{break-inside:avoid}.files td:first-child{width:24%}.wide3 td:first-child{width:27%}.wide3 td:last-child{width:25%}.wide2 td:first-child{width:46%}.eq{margin:7pt 0 10pt;break-inside:avoid;font-size:11pt}.note{border-left:3pt solid #f2a600;background:#fff9ea;padding:7pt 10pt;margin:8pt 0 12pt;break-inside:avoid}
.cover{height:279mm;padding:24mm 20mm 14mm;display:flex;flex-direction:column;break-after:page}.cover h1{border:0;font-size:36pt;margin:0 0 4mm;padding:0}.cover .sub{font-size:13.5pt;color:#4c4c4a;margin:0 0 6mm;max-width:150mm}.cover img{flex:1;min-height:0;margin:0 auto;max-width:100%}.kp{display:flex;gap:9mm;margin:7mm 0 5mm}.kp div{flex:1;border-top:1.5pt solid #1b1b1a;padding-top:2.5mm;font-size:9.2pt;color:#4c4c4a}.kp b{display:block;font-size:17pt;color:#1b1b1a;line-height:1.25}.by{font-size:9.5pt;color:#4c4c4a}
.toc{columns:2;column-gap:12mm;margin:0 0 6pt;font-size:10pt}.toc a{display:flex;color:#1b1b1a;padding:2.2pt 0;break-inside:avoid}.toc i{flex:1;border-bottom:.8pt dotted #aaa;margin:0 5pt 4pt}"""
def page(pages=None):
    toc = "<div class=toc>" + "".join(f'<a href="#s{i}">{i}&ensp;{s}<i></i>{(pages or {}).get(i, "")}</a>' for i, s in enumerate(secs, 1)) + "</div>"
    cover = f"""<div class=cover><h1>Robot arm v1</h1><div class=sub>Design report: a 5-axis, 610 mm bench arm with topology-optimised links</div><img src="{img('hero.png')}"><div class=kp>
<div><b>610 mm</b>reach</div><div><b>1.0 kg</b>payload, gripper included</div><div><b>{min(F[k]['SF_min'] for k in F):.1f}</b>lowest safety factor of an optimised link</div><div><b>{dt[1]:.2f} mm</b>payload sag, before software correction</div><div><b>${make_bom.tot:,.0f}</b>parts, before shipping</div></div><div class=by>17 December 2026. Written by Claude, Anthropic's AI model. Design and simulation only: nothing has been built yet.</div></div>"""
    return f"<!doctype html><html lang=en><meta charset=utf8><title>Robot arm v1: design report</title><style>{CSS}</style>{cover}{toc}{''.join(H)}"
def render(pages=None):
    f = TMP / "report.html"; f.write_text(page(pages), encoding="utf8"); o = A / "docs/report.pdf"; o.unlink(missing_ok=True)
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={TMP / 'prof'}", "--no-pdf-header-footer", "--virtual-time-budget=8000", f"--print-to-pdf={o}", f.as_uri()], capture_output=True, timeout=180)
    for _ in range(100):
        if o.exists() and o.stat().st_size: return o
        time.sleep(0.2)
    raise RuntimeError("no pdf")
if __name__ == "__main__":
    import pypdfium2 as pdfium
    o = render(); d = pdfium.PdfDocument(str(o)); T = [d[i].get_textpage().get_text_range().replace("\r", "") for i in range(len(d))]; pg = {}
    for i, s in enumerate(secs, 1):
        pg[i] = next((k + 1 for k, t in enumerate(T) if re.search(rf"(?m)^\s*{i}\s+{re.escape(html.unescape(s))}\s*$", t) and not (k == 1 and i > 1)), "")
    d.close(); o = render(pg); d = pdfium.PdfDocument(str(o)); n = len(d); print(n, "pages", f"{o.stat().st_size / 1e6:.1f} MB", pg, "figures", figs[0])
    for f in TMP.glob("pg_*.png"): f.unlink()
    for i in range(n): d[i].render(scale=1.1).to_pil().save(TMP / f"pg_{i + 1:02d}.png")
