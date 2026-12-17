"""System block diagram -> out/block_diagram.svg and .png"""
import sys
from pathlib import Path
H = Path(__file__).resolve().parent; sys.path[:0] = [str(H / "tools"), str(H.parent)]
from shot import svg_png
import arm_params as P
INK, MUT, CAN, MOT, LOG, SIG, MEC = "#1c2430", "#5b6675", "#2a78d6", "#c62828", "#c77700", "#1b8a5a", "#7a8594"
W_, H_ = 1560, 846; s = []
def box(x, y, w, h, title, lines=(), fill="#ffffff", edge="#b9c2cd", tw=700):
    s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="{fill}" stroke="{edge}" stroke-width="1.4"/>')
    s.append(f'<text x="{x + w / 2}" y="{y + 22}" text-anchor="middle" font-size="15" font-weight="{tw}" fill="{INK}">{title}</text>')
    for i, l in enumerate(lines): s.append(f'<text x="{x + w / 2}" y="{y + 41 + 17 * i}" text-anchor="middle" font-size="12.5" fill="{MUT}">{l}</text>')
def wire(pts, c, w=2.6, dash="", arrow=False):
    s.append(f'<polyline points="{" ".join(f"{a},{b}" for a, b in pts)}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" {f"stroke-dasharray={chr(34)}{dash}{chr(34)}" if dash else ""} {f"marker-end={chr(34)}url(#a{c[1:]}){chr(34)}" if arrow else ""}/>')
def dot(x, y, c): s.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="{c}"/>')
def tag(x, y, t, c=MUT, anchor="start", size=12.5, w=400): s.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" text-anchor="{anchor}" font-weight="{w}">{t}</text>')

s.append(f'<rect x="20" y="66" width="1000" height="296" rx="12" fill="#f5f7fa" stroke="#dde3ea"/>'); tag(36, 88, "CONTROL BOX AND BENCH", MUT, w=700)
s.append(f'<rect x="20" y="432" width="1520" height="396" rx="12" fill="#f5f7fa" stroke="#dde3ea"/>'); tag(36, 818, "ON THE ARM (J1 drive sits in the base)", MUT, w=700)
tag(20, 38, "Robot arm: system block diagram", INK, size=21, w=700)

# buses
CANY, MOTY, LOGY = 470, 500, 530
# bench row
box(40, 104, 190, 96, "Windows laptop", ["GUI, IK, trajectories", "python-can"], "#eaf2fc", "#a9c6ea"); box(40, 262, 190, 78, "CANable 2.0", ["USB to CAN, 120 Ω on"], "#eaf2fc", "#a9c6ea")
wire([(135, 200), (135, 262)], CAN, 2.6, arrow=True); tag(144, 236, "USB", CAN)
box(270, 262, 220, 78, "Base node (ESP32)", ["E-stop, locks, relay, watchdog,", "gripper servo"], "#e9f5ef", "#a7d3bd")
box(270, 104, 220, 96, "E-stop mushroom", ["contact A: tells the base node", "contact B: cuts the relay coil"], "#fdecec", "#e7a9a9")
box(560, 104, 200, 96, "24 V supply", ["LRS-200-24, 8.8 A", "mains, T5A fuse, earth"], "#fff", "#b9c2cd"); box(560, 262, 200, 78, "Relay K1", ["G2R-1A-E, 16 A DC", "holds ≈0.25 s after a stop"], "#fdecec", "#e7a9a9")
box(820, 184, 180, 108, "Fuses", ["F1, F2: 3 A   J1, J2", "F3: 5 A   arm trunk", "F4: 2 A   locks", "F5: 3 A   logic"])
wire([(660, 200), (660, 262)], MOT, 3.4, arrow=True); tag(669, 236, "24 V", MOT); wire([(760, 301), (790, 301), (790, 270), (820, 270)], MOT, 3.4, arrow=True); wire([(760, 150), (790, 150), (790, 206), (820, 206)], LOG, 2.8, arrow=True); tag(798, 168, "always on", LOG)
wire([(380, 200), (380, 262)], SIG, 2, "6 4", True); tag(389, 236, "A", SIG, w=700); wire([(490, 160), (525, 160), (525, 290), (560, 290)], SIG, 2, "6 4", True); tag(532, 228, "B", SIG, w=700); wire([(490, 318), (560, 318)], SIG, 2, "6 4", True)
# buses to the arm
wire([(135, 340), (135, CANY)], CAN, 3.2); wire([(60, CANY), (1500, CANY)], CAN, 3.2); dot(135, CANY, CAN); wire([(880, 292), (880, MOTY), (1500, MOTY)], MOT, 3.6); wire([(880, MOTY), (60, MOTY)], MOT, 3.6); wire([(820, 278), (806, 278), (806, 374), (410, 374), (410, 340)], LOG, 2.8, arrow=True); dot(380, CANY, CAN); wire([(380, 340), (380, CANY)], CAN, 2.6)
tag(150, CANY - 9, "CAN bus, 500 kbit/s, shielded pair", CAN, w=700); tag(400, MOTY + 17, "24 V motor bus, switched", MOT, w=700); tag(560, 367, "24 V logic: stays on", LOG, w=700)
# joints
red = dict(J1="belts 24:1", J2="belt 2:1 + EG23 50:1", J3="belt 1:1 + EG17 50:1", J4="belt 8:1", J5="belt 5:1"); nm = dict(zip(P.JOINTS, ["base yaw", "shoulder", "elbow", "wrist pitch", "wrist roll"]))
for k, j in enumerate(P.JOINTS):
    x = 40 + 244 * k; box(x, 566, 212, 62, f"SERVO42D  {j}", [f"CAN ID {P.DRIVES[j].can_id}, {P.DRIVES[j].motor.amps:.0f} A" + (", 120 Ω on" if j == "J5" else "")], "#eef0f3"); wire([(x + 60, CANY), (x + 60, 566)], CAN, 2.4, arrow=True); dot(x + 60, CANY, CAN); wire([(x + 106, MOTY), (x + 106, 566)], MOT, 2.6, arrow=True); dot(x + 106, MOTY, MOT)
    box(x, 660, 130, 78, f"{nm[j].capitalize()}", ["NEMA 17" + (" pancake" if j == "J5" else ""), red[j].split(" + ")[0]], "#fff"); wire([(x + 65, 628), (x + 65, 660)], MEC, 2.4, arrow=True)
    if "+" in red[j]: tag(x + 65, 752, red[j].split(" + ")[1], MUT, "middle", 12)
    box(x + 140, 660, 72, 50, "Hall", ["home"]); wire([(x + 176, 660), (x + 176, 628)], SIG, 2, arrow=True)
    if P.DRIVES[j].brake: box(x + 140, 718, 72, 68, "Lock", ["pin, 24 V", "spring-in"], "#fdecec", "#e7a9a9")
x = 40 + 244 * 5; box(x, 660, 212, 60, "Gripper servo", ["DS3218, 6 V, 0-38 mm"]); wire([(440, 340), (440, 392), (x + 106, 392), (x + 106, 660)], SIG, 2.2, "6 4", True); tag(x + 114, 612, "PWM + 6 V", SIG)
# lock note + legend
box(1060, 66, 480, 122, "What happens on an E-stop", ["1. Contact A opens: the base node broadcasts “stop” to every drive", "2. Lock coils switch off; springs push the pins into J2 and J3", "3. Contact B drops relay K1; motor power ends ≈0.25 s later", "Works without the laptop. Step 3 also works without the base node."], "#fffdf6", "#e6d9a8")
lx, ly = 1066, 222
for c, t, d, w in ((CAN, "CAN / USB data", "", 3), (MOT, "24 V motor power (switched)", "", 3.4), (LOG, "24 V logic power (always on)", "", 2.8), (SIG, "Sensing and control signals", "6 4", 2)): wire([(lx, ly), (lx + 46, ly)], c, w, d); tag(lx + 58, ly + 4.5, t, INK, size=13.5); ly += 26
tag(1066, ly + 10, "Both lock coils run from the switched 24 V (fuse F4) and are", MUT); tag(1066, ly + 27, "grounded by the base node, so either one can drop them.", MUT)
defs = "".join(f'<marker id="a{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>' for c in (CAN, MOT, LOG, SIG, MEC))
(H / "out/block_diagram.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W_}" height="{H_}" viewBox="0 0 {W_} {H_}" font-family="Segoe UI, Arial, sans-serif"><defs>{defs}</defs><rect width="{W_}" height="{H_}" fill="#fff"/>{"".join(s)}</svg>', encoding="utf8")
svg_png(H / "out/block_diagram.svg", 1.5)
