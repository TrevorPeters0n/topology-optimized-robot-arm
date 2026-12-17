"""Simplified models of purchased parts. Local frame: mounting face at z = 0, shaft toward +Z."""
from common import *

def motor(m: P.Motor = P.MOTOR_48):
    s = P.MOTOR_SQ
    b = chamfer((Pos(0, 0, -m.body_len / 2) * Box(s, s, m.body_len)).edges().filter_by(Axis.Z), 4)
    b += Pos(0, 0, 1) * Cylinder(11, 2)
    return b + Pos(0, 0, m.shaft_len / 2) * Cylinder(m.shaft_d / 2, m.shaft_len)

def driver(m: P.Motor = P.MOTOR_48):
    return Pos(0, 0, -m.body_len - P.DRIVER_LEN / 2) * Box(42, 42, P.DRIVER_LEN)

def gearbox(g: P.Gearbox):
    s = g.size
    b = fillet((Pos(0, 0, -g.length / 2) * Box(s, s, g.length)).edges().filter_by(Axis.Z), 5)
    b += Pos(0, 0, g.pilot_h / 2) * Cylinder(g.pilot_d / 2, g.pilot_h)
    b += Pos(0, 0, g.shaft_len / 2) * Cylinder(g.shaft_d / 2, g.shaft_len)
    b += Pos(g.shaft_d / 2 - 0.2, 0, g.shaft_len * 0.55) * Box(g.key_w * 0.9, g.key_w, g.shaft_len * 0.7)
    return b - Pos(0, 0, -g.length) * Cylinder(g.in_pilot_d / 2, 6)

def coupling(c):
    """Flange at z = 0..flange_t, hub toward +Z."""
    b = Pos(0, 0, c["flange_t"] / 2) * Cylinder(c["flange_d"] / 2, c["flange_t"])
    b += Pos(0, 0, c["length"] / 2) * Cylinder(c["hub_d"] / 2, c["length"])
    b -= Pos(0, 0, c["length"] / 2) * Cylinder(c["bore"] / 2, c["length"] + 2)
    for x, y in polar(c["bc"] / 2, c["n"], 45): b -= Pos(x, y, 0) * Cylinder(c["hole"] / 2, 3 * c["flange_t"])
    return b

def bearing(b, a, axis="y", at=(0, 0)):
    o = ring(b["D"], b["D"] - 3, a, a + b["B"], at, axis) + ring(b["d"] + 3, b["d"], a, a + b["B"], at, axis)
    return o + ring(b["D"] - 3, b["d"] + 3, a + 1, a + b["B"] - 1, at, axis)

def pulley(teeth, width=10.0, hub=6.0, bore=5.0):
    """Purchased aluminium GT2 pulley, hub first, then belt zone; total = hub + width + 2."""
    R = teeth / math.pi - 0.254; hd = min(2 * R + 3, 18)
    b = Pos(0, 0, hub / 2) * Cylinder(hd / 2, hub) + Pos(0, 0, hub + 0.5) * Cylinder(R + 1.6, 1)
    b += Pos(0, 0, hub + 1 + width / 2) * Cylinder(R, width) + Pos(0, 0, hub + width + 1.5) * Cylinder(R + 1.6, 1)
    return b - Pos(0, 0, 10) * Cylinder(bore / 2, 80)

def belt(stage: P.BeltStage):
    """Closed belt in the XY plane centred on z = 0: input pulley at the origin, output at (+C, 0)."""
    r1, r2 = (P.pitch_dia(t, stage.pitch) / 2 for t in (stage.t_in, stage.t_out)); C = stage.centre
    def loop(off): return make_hull((Circle(r1 + off) + Pos(C, 0) * Circle(r2 + off)).edges())
    return Pos(0, 0, -stage.width / 2) * extrude(loop(0.6) - loop(-0.75), amount=stage.width)

def solenoid():
    """JF-0530B: body z = -30..0, plunger tip extended (locked) at z = +11."""
    return Pos(0, 0, -15) * Box(16, 15, 30) + Pos(0, 0, -10) * Cylinder(3, 42) 

def servo():
    """DS3218: shaft along +Z at the origin, case top at z = 0, long side along X."""
    b = box(-10, 30, -10, 10, -38, 0) + box(-17.5, 37.5, -10, 10, -10.5, -8)
    for x in (-14.75, 34.75):
        for y in (-5, 5): b -= cyl(4.4, -12, -6, (x, y), "z")
    return b + cyl(6, 0, 4, (0, 0), "z")
