"""Conventionally designed printed parts. Each function returns a build123d solid in the frame
of the link it belongs to (world for the base, see arm_params.py for link frames)."""
from common import *

# ------------------------------------------------------------------ base (world frame)
BASE = dict(x0=-112, x1=78, y0=-92, y1=78, t=8.0, hous_d=84.0, z_low=14.0, z_up=66.0, z_top=88.0,
            deck_z0=74.0, deck_z1=82.0, motor=(-76.0, -1.5), counter=(-80.0, -60.0),
            spindle_flange_z=96.0, belt1_z=89.5, belt2_z=102.8)
_c1 = P.DRIVES["J1"].belts[0].centre; _c2 = P.DRIVES["J1"].belts[1].centre
_a = math.atan2(-60, -80); BASE["counter"] = (_c2 * math.cos(_a), _c2 * math.sin(_a))
_dx = -76.0 - BASE["counter"][0]; BASE["motor"] = (-76.0, BASE["counter"][1] + math.sqrt(_c1**2 - _dx**2))
DECK_POSTS = [(-104, 37), (-104, -84), (-28, -84), (-50, 40)]
BENCH_HOLES = [(66, 66), (66, -80), (-100, 64), (-66, -83)]
RING_LUG_R, LUG_W = 39.0, 6.0
BOSS_D, RING_BC = 66.0, 84.0               # turret boss / spindle flange, ring pulley screw circle

def base_body():
    B = BASE; b = B["hous_d"]
    s = extrude(Pos((B["x0"] + B["x1"]) / 2, (B["y0"] + B["y1"]) / 2) * RectangleRounded(B["x1"] - B["x0"], B["y1"] - B["y0"], 12), amount=B["t"])
    s += cyl(b, 0, B["z_top"], axis="z")
    for a in (-60, -20, 20, 60, 100):                         # gussets housing -> plate
        g = make_face(Polyline((38, 4), (78 if abs(a) < 40 else 74, 4), (78 if abs(a) < 40 else 74, 12), (42, 64), (38, 64), close=True))
        s += Rot(Z=a) * (Rot(X=90) * extrude(g, amount=3, both=True))
    for p in DECK_POSTS: s += cyl(14, 4, B["deck_z0"], p, "z")
    # ventilated enclosure walls between the posts
    s += box(-108, -104, -84, 37, 4, 70) + box(-104, -28, -88, -84, 4, 70) + box(-104, -50, 37, 41, 4, 70)
    for y in range(-66, 5, 14): s -= box(-115, -100, y, y + 7, 18, 58)
    for x in range(-92, -38, 14): s -= box(x, x + 7, -95, -80, 18, 58)
    s -= cyl(20, -120, -90, (20, 32), "x")                    # cable gland, rear wall
    s -= cyl(68 + P.FIT_BEARING, -1, B["z_low"] + 19, axis="z") + cyl(60, 0, 80, axis="z") + cyl(68 + P.FIT_BEARING, B["z_up"], 100, axis="z")
    for p in BENCH_HOLES: s -= cyl(P.CLR["M6"], -1, 20, p, "z") + cyl(12.5, B["t"], 20, p, "z")
    for p in DECK_POSTS: s -= cyl(P.INSERT["M4"], B["deck_z0"] - 10, B["deck_z0"] + 1, p, "z")
    s += box(-RING_LUG_R - 3, -RING_LUG_R + 2.2, -LUG_W / 2, LUG_W / 2, B["z_top"] - 2, 94)   # J1 hard stop
    s += Rot(Z=15) * (box(40, 53, -6, 6, 60, 87) + box(42.6, 53, -6, 6, 60, 94.4)) - Rot(Z=15) * (box(43.8, 48.4, -2.4, 2.4, 91.4, 95) + box(48, 54, -1.5, 1.5, 92.4, 95))   # J1 hall sensor
    return s

def base_deck():
    """Slides along the counter-shaft direction to tension belt 2; motor slots tension belt 1."""
    B = BASE; z0, z1 = B["deck_z0"], B["deck_z1"]; c = B["counter"]; m = B["motor"]
    s = extrude(Pos(-65, -22) * RectangleRounded(92, 138, 7), amount=z1 - z0); s = Pos(0, 0, z0) * s
    s += cyl(32, 46, z1, c, "z")
    s -= cyl(92, 0, 100, axis="z")
    s -= cyl(22 + P.FIT_BEARING, 45, 53, c, "z") + cyl(18, 45, 90, c, "z") + cyl(22 + P.FIT_BEARING, z1 - 7, 90, c, "z")
    ux, uy = math.cos(_a), math.sin(_a)
    for p in DECK_POSTS:
        for k in (-2.5, 0, 2.5): s -= cyl(P.CLR["M4"], 60, 90, (p[0] + k * ux, p[1] + k * uy), "z")
    for k in (-2, 0, 2):
        s -= cyl(24, 60, 90, (m[0], m[1] + k), "z")
        for p in square(31, (m[0], m[1] + k)): s -= cyl(P.CLR["M3"], 60, 90, p, "z")
    return s

def spindle():
    s = cyl(40, 14.3, 85, axis="z") + cyl(54, 85, 96, axis="z") + cyl(BOSS_D, 89.5, 96, axis="z") - cyl(18, 0, 120, axis="z")
    return s - holes(P.CLR["M5"], polar(14.5, 6), 0, 120, "z")

def clamp_plate():
    s = cyl(50, 5, 14, axis="z") - cyl(18, 0, 20, axis="z") - holes(P.CLR["M5"], polar(14.5, 6), 0, 20, "z")
    for x, y in polar(14.5, 6): s -= Pos(x, y, 5) * extrude(RegularPolygon(4.1, 6, major_radius=False), amount=4.4)
    return s

def ring_pulley():
    z0 = BASE["belt2_z"] - 6.2; p, h = gt2_pulley(160, 10)
    s = Pos(0, 0, z0) * p - cyl(BOSS_D + 0.3, 80, 120, axis="z")
    s -= holes(P.CLR["M4"], polar(RING_BC / 2, 6, 30), 80, 120, "z")
    for x, y in polar(RING_BC / 2, 6, 30): s -= Pos(x, y, z0 + 1.2) * Cone(4.3, 2.2, 2.4)
    s -= holes(8, polar(41.5, 6, 0)[1:], 80, 120, "z")
    s += box(RING_LUG_R - 2, RING_LUG_R + 2, -LUG_W / 2, LUG_W / 2, 89, z0 + 2)
    return s - cyl(6.2, z0 - 1, z0 + 3.2, polar(46, 1, 15)[0], "z")      # homing magnet

# ----------------------------------------------- reducer input module (local: u = to motor, n = +Z)
LOCK_X = -46.4                  # solenoid front face; pin 6 x 16 sits 11 mm ahead of it

def module_dims(j):
    d = P.DRIVES[j]; g = d.gearbox
    return dict(g=g, C=d.belts[0].centre, shaft=g.in_shaft_d, brg=P.BRG_608 if j == "J2" else P.BRG_625,
                post=23.57 if j == "J2" else 25.0, scr="M5" if j == "J2" else "M4", t=6.0, n_top=38.0, n_end=46.0)

def module_plate(j):
    m = module_dims(j); g, C = m["g"], m["C"]; h = max(g.size / 2, m["post"] + 5.5)
    sk = make_hull((Pos(0, 0) * RectangleRounded(2 * h, 2 * h, 5) + Pos(C, 0) * RectangleRounded(47, 44, 4)).edges())
    s = extrude(sk, amount=m["t"])
    s -= cyl(m["shaft"] + 6, -1, 10, axis="z")
    s -= holes(P.CLR[m["scr"]], square(2 * m["post"]), -1, 10, "z")
    if j == "J3":
        s -= holes(P.CLR["M3"], square(g.in_hole_sq), -1, 10, "z")
        for x, y in square(g.in_hole_sq): s -= Pos(x, y, 4.2) * Cone(1.7, 3.6, 3.7)
        for x, y in square(2 * m["post"]): s -= Pos(x, y, -0.01) * extrude(RegularPolygon(3.6, 6, major_radius=False), amount=3.2)
    for k in (-1.5, 0, 1.5):
        s -= cyl(23, -1, 10, (C + k, 0), "z")
        s -= holes(P.CLR["M3"], square(31, (C + k, 0)), -1, 10, "z")
    return s

def module_cap(j):
    """Outboard bearing, four posts and the lock solenoid (pin points at the wheel from -u)."""
    m = module_dims(j); b = m["brg"]; p = m["post"]; h = p + 5.5; t, a, e = m["t"], m["n_top"], m["n_end"]
    s = Pos(0, 0, a) * extrude(RectangleRounded(2 * h, 2 * h, 5.5), amount=e - a)
    for q in square(2 * p): s += cyl(11, t, a + 1, q, "z")
    s += box(-80, -h + 5.5, -11, 11, 21.4, 42) + box(-h, -h + 11, -p, p, t, 12) + box(-h, -h + 6, -p, p, t, a + 1)
    s -= box(-81, LOCK_X, -8.2, 8.2, 23.8, 43) + box(LOCK_X - 1, -37, -5.5, 5.5, 26.5, 43)   # solenoid, then coupler room
    s -= cyl(6.1, -50, -18, (0, 32), "x")                         # guide for the 6 x 16 dowel pin
    s -= cyl(54, 26.5, a, axis="z")                               # lock wheel clearance
    s -= cyl(b["D"] + P.FIT_BEARING, a - 1, a + b["B"], axis="z") + cyl(b["D"] - 4, a, e + 1, axis="z")
    s -= holes(P.CLR[m["scr"]], square(2 * p), 0, 60, "z") + holes(P.HEAD[m["scr"]] + 0.6, square(2 * p), e - 5.2, 60, "z")
    for x in (-70, -54): s -= cyl(P.CLR["M3"], 20, 24.5, (x, 0), "z")
    return s

def lock_wheel():
    """Outer ring, 12 radial slots, engaged by the 6 mm pin. Mounts on lock_hub through lock_spring."""
    s = cyl(50, 28, 36, axis="z") - cyl(32, 20, 40, axis="z")
    for k in range(P.LOCK["slots"]):
        s -= Rot(Z=30 * k) * box(18.6, 30, -3.6, 3.6, 20, 40)
    for k in range(4): s += Rot(Z=45 + 90 * k) * (box(11.8, 16.6, -3, 3, 28, 36))
    return s

def lock_spring():
    s = cyl(31.8, 28, 36, axis="z") - cyl(17.2, 20, 40, axis="z")
    for k in range(4):
        s -= Rot(Z=45 + 90 * k) * box(11.6, 17, -3.1, 3.1, 20, 40)
        s -= Rot(Z=90 * k) * box(8, 13.2, -3.1, 3.1, 20, 40)
    return s

def lock_hub(j):
    s = cyl(17, 28, 36, axis="z")
    for k in range(4): s += Rot(Z=90 * k) * box(6, 13, -3, 3, 28, 36)
    return s - cyl(module_dims(j)["shaft"] + 0.1, 20, 40, axis="z") - cyl(3.3, 0, 20, (0, 32), "x")

# --------------------------------------------------------------------- wrist (frame at J4)
W = dict(x_face=24.5, belt_x=44.2, hub_x0=39.5, tool_x=49.0, c5=P.DRIVES["J5"].belts[0].centre)
BRG_6805 = dict(d=25.0, D=37.0, B=7.0, mass=0.022)

def j4_pulley():
    """128T pulley and hollow trunnion in one print, bolted to the wrist body through the 6806."""
    p, h = gt2_pulley(128, 9.6, flange=1.0, flange_h=1.2)
    s = to_y(p, -35.6)                                             # y -47.2 .. -35.6
    s += cyl(36, -36, -34.2) + cyl(30 - 0.05, -36, -22)
    s -= cyl(12, -60, 0) + holes(P.CLR["M4"], polar(11, 4, 45), -60, 0) + cyl(31, -60, -41)
    for a in range(0, 360, 60): s -= cyl(17, -60, 0, polar(27.5, 1, a + 30)[0])
    return s - cyl(6.2, -38.8, -35, polar(37, 1, 180)[0])

def to_y(part, y_top):
    """Local +Z becomes -Y, local z = 0 lands at y_top."""
    return Pos(0, y_top, 0) * Rot(X=90) * part

def wrist_body():
    s = fillet(box(-21, 36, -22, 22, -22, 22).edges().filter_by(Axis.X), 6)
    s += box(W["x_face"], W["x_face"] + 5, -22, 22, 15, W["c5"] + 23) + box(8, 25, -22, -18.4, 18, 34) + box(8, 25, 18.4, 22, 18, 34)
    s -= cyl(14, -30, 20, axis="x") + cyl(29.5, 6.8, 14, axis="x") + cyl(37 + P.FIT_BEARING, 12, 60, axis="x")
    s -= holes(P.INSERT["M4"], polar(11, 4, 45), -23, -12.5)
    s -= cyl(P.CLR["M8"], 8.5, 30) + box(-6.6, 6.6, 12.2, 19.2, -7.6, 30)         # M8 nut dropped in from the top
    for k in (-1.5, 0, 1.5):
        s -= cyl(23, 20, 40, (0, W["c5"] + k), "x") + holes(P.CLR["M3"], square(31, (0, W["c5"] + k)), 20, 40, "x")
    s -= box(-25, W["x_face"], -21.6, 21.6, W["c5"] - 22.6, 90)
    return s - holes(P.INSERT["M3"], square(34), 28, 40, "x")

def wrist_retainer():
    s = Pos(36, 0, 0) * Rot(Y=90) * Rot(Z=90) * extrude(RectangleRounded(44, 44, 6), amount=2.5)
    s -= cyl(33, 30, 45, axis="x") + holes(P.CLR["M3"], square(34), 30, 45, "x")
    return s - box(36.8, 40, 17.2, 23, -2.4, 2.4)               # J5 hall sensor slot

def outer_spacer(): return ring(36.9, 33, 19, 29, axis="x")
def roll_retainer():
    s = ring(29, 14, 7.5, 12, axis="x") - holes(P.CLR["M3"], polar(9.75, 4), 0, 20, "x")
    for y, z in polar(9.75, 4): s -= Pos(7.49, y, z) * Rot(Y=90) * extrude(RegularPolygon(2.8, 6, major_radius=False), amount=2.5)
    return s

def roll_hub():
    """80T pulley, tool flange and hollow roll shaft in one print (frame: tool, x along roll axis)."""
    p, h = gt2_pulley(80, 7.0); s = Pos(W["hub_x0"], 0, 0) * Rot(Y=90) * p
    s += cyl(25 - 0.04, 12.2, 42, axis="x") + cyl(28.5, 36, 42, axis="x")
    s -= cyl(14, 0, 60, axis="x") + holes(3.3, polar(9.75, 4), 0, 60, "x") + holes(6.0, polar(9.75, 4), 42.5, 60, "x")        # M3 x 35 into the retainer's nuts
    s -= holes(P.INSERT["M3"], polar(19, 4), 43.3, 60, "x")
    return s - cyl(6.2, 39, 42.7, (19.5, 0), "x")                     # homing magnet

# ---------------------------------------------------------------- gripper (tool frame, x = roll axis)
GR = dict(x0=49.0, top=92.0, rod_x=99.0, rod_z=19.0, rod_d=6.0, half=44.0, m=1.0, zp=18, stroke=19.0)

def gripper_frame():
    s = cyl(52, 49, 54, axis="x") + box(50, 88, -15, -10.6, -31, 17) + box(50, 88, 10.6, 15, -31, 17)
    s += box(49, 54, -15, 15, -31, 17)
    s += box(84.2, 91, -44, 44, -24.5, 24.5) + box(66, 81.4, -15, 15, 11.2, 18.5) + box(66, 81.4, -15, 15, -38.5, -31)
    s += box(81, 91, -15, 15, 18, 24.5) + box(60, 66, -15, 15, -33, -31)
    for sg in (-1, 1): s += box(90, 106, *sorted((sg * 40, sg * 44)), -24.5, 24.5)
    s -= box(54, 100, -10.4, 10.4, -30.4, 10.4) + box(81.4, 100, -10.6, 10.6, -38.2, 18.2)     # servo and ears, loaded from the front
    s -= box(60, 70, -9, 9, -45, -29)                            # lead exit
    for y in (-5, 5):
        for z in (14.75, -34.75): s -= cyl(3.3, 60, 90, (y, z), "x")      # 49.5 x 10 mm ear holes, VERIFY
    for z in (GR["rod_z"], -GR["rod_z"]): s -= cyl(GR["rod_d"] + 0.1, -60, 60, (GR["rod_x"], z), "y")
    s -= cyl(12, 40, 60, axis="x") + holes(P.CLR["M3"], polar(19, 4), 40, 60, "x")
    s -= holes(6.4, polar(19, 4), 54, 95, "x")                   # hex key reaches the four hub screws from the front
    return s

def _gear(z, m, h, x0):
    """Involute-like pinion (trapezoid teeth, 20 deg) along +X."""
    pts = []; rp, ra, rf = z * m / 2, z * m / 2 + m, z * m / 2 - 1.2 * m
    for k in range(z):
        c = 2 * math.pi * k / z; hp = math.pi / (2 * z)
        for r, f in ((rf, 1.65), (rp, 1.0), (ra, 0.52)): pts.append((r, c - hp * f * (0.97)))
        for r, f in ((ra, 0.52), (rp, 1.0), (rf, 1.65)): pts.append((r, c + hp * f * (0.97)))
    sk = make_face(Polyline(*[(r * math.cos(a), r * math.sin(a)) for r, a in pts], close=True))
    return Pos(x0, 0, 0) * Rot(Y=90) * extrude(sk, amount=h)

def pinion(): return _gear(GR["zp"], GR["m"], 7.5, 94.5) - cyl(5.9, 90, 98.5, axis="x") - cyl(3.2, 90, 110, axis="x")

def jaw(side=1, closed=0.0):
    """Jaw for +Y; side=-1 gives its partner (the same print turned 180 deg about the roll axis)."""
    rz, rx = GR["rod_z"], GR["rod_x"]; rp = GR["m"] * GR["zp"] / 2
    s = box(94, 104.5, 1, 20, 14.3, 24.2) + box(94, 104.5, 1, 20, -24.2, -14.3) + box(104, 109, 1, 20, -24.2, 24.2)
    s += box(94.5, 102, -22, 20, rp + 1.2, 13.8) + box(94.5, 102, 1, 20, rp + 1.2, 15)
    p = math.pi * GR["m"]
    for k in range(-7, 7):                                        # rack teeth, pitch line z = rp
        y0 = (k + 0.5) * p
        if -21.5 < y0 < 19:
            f = make_face(Polyline((y0 - 1.08, rp + 1.3), (y0 - 0.36, rp - 0.85), (y0 + 0.36, rp - 0.85), (y0 + 1.08, rp + 1.3), close=True))
            s += Pos(94.5, 0, 0) * (Plane(origin=(0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * extrude(f, amount=7.5))
    s += box(108, 143, 1, 9, -10, 10)
    s += box(108, 114, 1, 9, -20, 20)
    s -= holes(GR["rod_d"] + 0.35, [(rx, rz), (rx, -rz)], 0, 30)
    s -= Pos(130, 1, 0) * Rot(Z=45) * Box(5, 5, 60)          # V groove at the TCP
    s = Pos(0, closed, 0) * s
    return s if side > 0 else Rot(X=180) * s

if __name__ == "__main__":
    import time
    for f, a in [(base_body, ()), (base_deck, ()), (spindle, ()), (clamp_plate, ()), (ring_pulley, ()), (module_plate, ("J2",)),
                 (module_cap, ("J2",)), (module_plate, ("J3",)), (module_cap, ("J3",)), (lock_wheel, ()), (lock_spring, ()), (lock_hub, ("J2",)),
                 (j4_pulley, ()), (wrist_body, ()), (wrist_retainer, ()), (outer_spacer, ()), (roll_retainer, ()), (roll_hub, ()),
                 (gripper_frame, ()), (pinion, ()), (jaw, ())]:
        t = time.time(); s = f(*a); bb = s.bounding_box()
        print(f"{f.__name__:15s}{str(a):9s} solids {len(s.solids())} valid {s.is_valid} {s.volume/1000:7.1f} cm3  "
              f"{bb.size.X:6.1f} x {bb.size.Y:6.1f} x {bb.size.Z:6.1f}  {time.time()-t:.1f}s")
