"""Interfaces of the three topology-optimised links (turret, upper arm, forearm).

add(link)  exact solids that must exist (bearing seats, flanges, motor webs)
cut(link)  exact cutters applied LAST, after the union with the optimised mesh, so bores,
           faces and clearances keep CAD dimensions
placeholder(link)  simple conventional link used before the optimised mesh exists
"""
from common import *
import parts as Q

TH3 = P.J3_MOTOR_ANGLE_DEG
SPLIT_X, SPLIT_T = 150.0, 8.0                # upper arm split plane and flange thickness each side
SPLIT_Z, SPLIT_BOLT_Z, SPLIT_DOWEL_Z = (20.0, 45.0), 37.0, 25.5      # flange pads above/below the axis
J4M_X = P.L2 - P.DRIVES["J4"].belts[0].centre   # J4 motor axis in the forearm frame
SWEEP_R, SWEEP_Y = 76.5, 23.6                # room for the wrist when it pitches
Y0, Y1 = P.Y_UPPER
PLATE_D = 100.0                              # turret plate over the ring pulley
HUB2_D, WEB3 = 62.0, 56.0

def hexcut(af, pts, y, depth, rot=0.0):
    """Hex pockets along Y from y toward +depth."""
    out = []
    for x, z in pts:
        h = extrude(RegularPolygon(af / 2, 6, major_radius=False, rotation=rot), amount=abs(depth))
        out.append(Pos(x, max(y, y + depth), z) * Rot(X=90) * h)
    return fuse(out)

def add_turret():
    return cyl(PLATE_D, 110, 118, axis="z") + cyl(Q.BOSS_D, 96, 124, axis="z") + box(-32, 32, 36, 46, P.H_SHOULDER - 32, P.H_SHOULDER + 32)

def cut_turret():
    H, g = P.H_SHOULDER, P.EG23
    c = cyl(18, 80, 130, axis="z") + holes(P.CLR["M5"], polar(14.5, 6), 80, 180, "z") + cyl(41, 124, H - 31, axis="z")
    c += holes(P.INSERT["M4"], polar(Q.RING_BC / 2, 6, 30), 109, 117, "z")
    c += ring(140, Q.BOSS_D, 60, 109.8, axis="z")                                   # ring pulley and belt below the plate
    c += cyl(g.pilot_d + 0.2, 30, 60, (0, H)) + box(-31, 31, -70, 36, H - 31, H + 31) + box(-95, -47.5, -60, 16, H - 23, H + 60)
    c += holes(P.CLR["M5"], polar(g.bolt_circle / 2, 4, 45, (0, H)), 30, 60) + holes(9.4, polar(g.bolt_circle / 2, 4, 45, (0, H)), 40.4, 60)
    c += box(-2.4, 2.4, 43, 47, H + 25, H + 29.5) + box(-1.5, 1.5, 44, 47, H + 25, H + 40)   # J2 hall sensor
    return c + box(-200, 200, 46, 90, 100, 300)

def add_upper():
    s = cyl(HUB2_D, Y0, Y1) + box(SPLIT_X - SPLIT_T, SPLIT_X + SPLIT_T, Y0, Y1, *SPLIT_Z) + box(SPLIT_X - SPLIT_T, SPLIT_X + SPLIT_T, Y0, Y1, -SPLIT_Z[1], -SPLIT_Z[0])
    w = Pos(P.L1, Y0 + P.J3_WEB, 0) * Rot(Y=-TH3) * Rot(X=90) * extrude(RectangleRounded(WEB3, WEB3, 6), amount=P.J3_WEB)
    return s + w

def cut_upper():
    c2, g = P.CPL14, P.EG17
    c = cyl(c2["flange_d"] + 0.6, Y1 - c2["flange_t"], 90) + cyl(c2["hub_d"] + 0.6, 40, 90)
    c += holes(P.CLR["M5"], polar(c2["bc"] / 2, 4, 45), 40, 90) + hexcut(8.1, polar(c2["bc"] / 2, 4, 45), Y0 - 0.01, 4.4)
    c += cyl(5, 0, 60, (0, 57), "z") + cyl(5, -60, 0, (57, 0), "x")            # coupling set-screw access
    c += cyl(6.2, Y0 - 1, Y0 + 3.2, (27, 0))                                  # J2 homing magnet
    e = (P.L1, 0)
    c += cyl(g.pilot_d + 0.2, 40, 60, e) + holes(P.CLR["M4"], polar(g.bolt_circle / 2, 4, TH3 + 45, e), 40, 70)
    for x, z in polar(g.bolt_circle / 2, 4, TH3 + 45, e): c += Pos(x, Y0 + 1.15, z) * Rot(X=90) * Cone(P.CLR["M4"] / 2, 4.2, 2.4)
    fr = Pos(P.L1, 0, 0) * Rot(Y=-TH3)                                        # elbow frame turned to the motor direction
    y = Y0 + P.J3_WEB
    c += fr * box(-21.6, 21.6, y, 140, -21.6, 21.6) + fr * box(35.5, 84, y + 0.6, 140, -23, 23)
    c += box(P.L1 - 2.4, P.L1 + 2.4, Y0 - 1, Y0 + 3, -22.8, -18.2) + box(P.L1 - 1.5, P.L1 + 1.5, Y0 - 1, Y0 + 2, -40, -18)   # J3 hall sensor
    pts = [(y_, z) for y_ in (54.5, 67.5) for z in (-SPLIT_BOLT_Z, SPLIT_BOLT_Z)]
    c += holes(P.CLR["M5"], pts, SPLIT_X - 20, SPLIT_X + 20, "x") + holes(4.0, [(61, -SPLIT_DOWEL_Z), (61, SPLIT_DOWEL_Z)], SPLIT_X - 6, SPLIT_X + 6, "x")
    c += holes(10.6, pts, SPLIT_X - SPLIT_T - 28, SPLIT_X - SPLIT_T, "x") + holes(10.6, pts, SPLIT_X + SPLIT_T, SPLIT_X + SPLIT_T + 28, "x")      # long enough to get an M5 x 25 in
    return c + box(-200, 500, 0, Y0, -200, 200) + box(-200, 260, Y1, 140, -200, 200)

def add_fore():
    j4 = (P.L2, 0)
    return (cyl(50, *P.Y_FOREARM_HUB) + box(J4M_X - 26, J4M_X + 26, -34, -29, -24, 24)
            + cyl(54, *P.Y_FORK_M, j4) + cyl(36, *P.Y_FORK_P, j4) + box(P.L2 - 44, P.L2 - 30, -34, -26, -7, 7))

def cut_fore():
    c8 = P.CPL8; j4 = (P.L2, 0); pb = polar(c8["bc"] / 2, 4, 45)
    c = cyl(c8["flange_d"] + 0.8, -40, 34) + cyl(c8["hub_d"] + 0.5, 30, 60) + holes(P.CLR["M4"], pb, 30, 60) + hexcut(7.1, pb, 46.01, -3.5)
    c += cyl(4.5, 0, 60, (0, 40), "z") + cyl(4.5, -60, 0, (40, 0), "x") + cyl(6.2, 42.8, 47, (20.5, 0))
    for k in (-2, 0, 2):
        c += cyl(23, -40, -20, (J4M_X + k, 0)) + holes(P.CLR["M3"], square(31, (J4M_X + k, 0)), -40, -20)
        c += holes(6.4, square(31, (J4M_X + k, 0)), -50, -34)
    c += box(J4M_X - 23.4, J4M_X + 23.4, -29, 60, -21.8, 21.8)
    b, n = P.BRG_6806, P.BRG_608
    c += cyl(b["D"] + P.FIT_BEARING, -60, -34 + b["B"], j4) + cyl(36.5, -40, -20, j4)
    c += cyl(n["D"] + P.FIT_BEARING, 34 - n["B"], 60, j4) + cyl(14, 20, 40, j4)
    c += cyl(2 * SWEEP_R, -SWEEP_Y, SWEEP_Y, j4)
    c += cyl(2 * 57.5, -28.2, 28.2, j4) - cyl(2 * 38.5, -29, 29, j4) - box(P.L2 - 60, P.L2 - 30, -29, 29, -9, 9)     # the 80T roll pulley is wider than the wrist body
    c += box(P.L2 - 39.4, P.L2 - 34.6, -35, -31, -2.3, 2.3) + box(P.L2 - 60, P.L2 - 34.6, -35, -32.4, -1.5, 1.5)   # J4 hall sensor
    return c + box(-200, 400, -90, -34, -200, 200) + box(-200, 400, 46, 120, -200, 200)

def placeholder(link):
    if link == "turret":
        s = add_turret() + box(-32, 32, 36, 46, 112, 180) + box(-32, -24, -30, 46, 112, 180) + box(24, 32, -30, 46, 112, 180)
        return s - cut_turret()
    if link == "upper": return add_upper() + box(20, 278, Y0, Y1, -24, 24) - box(32, 140, Y0 + 5, Y1 + 1, -17, 17) - box(160, 262, Y0 + 5, Y1 + 1, -17, 17) - cut_upper()
    s = add_fore() + box(14, P.L2 - 8, 24, 34, -30, 30) + box(40, P.L2 - 12, -34, -24, -24, 24) + box(36, 42, -34, 34, -24, 24) + box(94, 102, -34, 34, -24, 24)
    return s - cut_fore()

if __name__ == "__main__":
    for n in ("turret", "upper", "fore"):
        s = placeholder(n); b = s.bounding_box()
        print(n, "solids", len(s.solids()), s.is_valid, round(s.volume * P.ABS.rho / 1e6, 3), "kg", [round(v, 1) for v in (*b.min, *b.max)])
