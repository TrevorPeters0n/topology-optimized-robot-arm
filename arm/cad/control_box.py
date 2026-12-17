"""Control box: supply, relay, base node, fuses, USB-CAN, E-stop. Tray and lid print flat on the P1S.
Frame: x along the 240 mm side, y depth, z up; the mains end is at -x, the arm connector at +x."""
from common import *
LX, LY, HT, WALL, FLOOR = 244.0, 206.0, 58.0, 3.0, 3.0         # outside; lid adds 3 mm
PSU = dict(x0=-109, y0=-18, L=215.0, W=115.0, H=30.0, holes=[(32.5, 0), (182.5, 0)], side=52.0)   # LRS-200-24; mounting holes VERIFY
BOARD = (6, -94, 100, 70); FUSE = (-58, -94, 58, 50)               # base-node perfboard and fuse block: x0, y0, size x, size y

def tray():
    s = Pos(0, 0, HT / 2) * Box(LX, LY, HT); s = fillet(s.edges().filter_by(Axis.Z), 6)
    i = Pos(0, 0, FLOOR + HT / 2) * Box(LX - 2 * WALL, LY - 2 * WALL, HT); s -= fillet(i.edges().filter_by(Axis.Z), 4)
    for x in (-1, 1):
        for y in (-1, 1): s += box(*sorted((x * (LX / 2 - 12), x * (LX / 2 - 1))), *sorted((y * (LY / 2 - 12), y * (LY / 2 - 1))), 0, HT)
    s -= holes(P.INSERT["M3"], [(x * (LX / 2 - 7), y * (LY / 2 - 7)) for x in (-1, 1) for y in (-1, 1)], HT - 8, HT + 1, "z")
    bx, by, bw, bh = BOARD
    for x, y in ((4, 4), (bw - 4, 4), (4, bh - 4), (bw - 4, bh - 4)): s += cyl(8, FLOOR, 11, (bx + x, by + y), "z") - cyl(P.INSERT["M3"], 4, 12, (bx + x, by + y), "z")
    s += box(-LX / 2 + 2, 100, -22, -19.5, 0, 38)                     # divider: mains and supply behind, low voltage in front
    s += box(-64, -61, -LY / 2 + 2, -20, 0, 38)                             # mains corner
    s -= box(-100, -80, -23, -18, 24, 40) + box(-40, 0, -23, -18, 24, 40)                      # mains and 24 V wires pass here
    # supply screws through the floor, countersunk
    for hx, _ in PSU["holes"]: s -= cyl(4.5, -1, 5, (PSU["x0"] + hx, PSU["y0"] + PSU["side"]), "z") + cyl(9, -1, 1.6, (PSU["x0"] + hx, PSU["y0"] + PSU["side"]), "z")
    for hx, hy in ((6, 8), (52, 8), (6, 42), (52, 42)): s -= cyl(3.4, -1, 5, (FUSE[0] + hx, FUSE[1] + hy), "z")
    # panel cut-outs: IEC inlet (mains corner), arm connector, J1 cable, USB
    s -= box(-LX / 2 - 1, -LX / 2 + 5, -84, -36, 14, 42) + holes(3.4, [(-95 + 0, 28), (-25, 28)], -LX / 2 - 1, -LX / 2 + 5, "x")
    s -= cyl(20.4, LX / 2 - 5, LX / 2 + 1, (-60, 32), "x") + cyl(12.5, LX / 2 - 5, LX / 2 + 1, (-30, 32), "x") + cyl(12.5, LX / 2 - 5, LX / 2 + 1, (-86, 32), "x") + cyl(8.5, LX / 2 - 5, LX / 2 + 1, (-30, 15), "x")   # arm, J1, USB, E-stop
    for k in range(9): s -= box(-84 + 20 * k, -74 + 20 * k, LY / 2 - 5, LY / 2 + 1, 10, 48)                                  # vents behind the supply
    for k in range(7): s -= box(-84 + 26 * k, -78 + 26 * k, 8, 92, -1, 5) if k not in (1, 2, 5) else box(-84 + 26 * k, -78 + 26 * k, 60, 92, -1, 5)
    for x in (-1, 1):
        for y in (-1, 1): s += ring(14, 5, -4, 0.5, (x * (LX / 2 - 16), y * (LY / 2 - 16)), "z")
    return s

def lid():
    s = Pos(0, 0, 1.5) * Box(LX, LY, 3); s = fillet(s.edges().filter_by(Axis.Z), 6)
    r = box(-LX / 2 + 13, LX / 2 - 13, -LY / 2 + 3.3, LY / 2 - 3.3, -3, 0.5) + box(-LX / 2 + 3.3, LX / 2 - 3.3, -LY / 2 + 13, LY / 2 - 13, -3, 0.5)
    r -= box(-LX / 2 + 15, LX / 2 - 15, -LY / 2 + 5.3, LY / 2 - 5.3, -4, 0) + box(-LX / 2 + 5.3, LX / 2 - 5.3, -LY / 2 + 15, LY / 2 - 15, -4, 0); s += r
    s -= holes(P.CLR["M3"], [(x * (LX / 2 - 7), y * (LY / 2 - 7)) for x in (-1, 1) for y in (-1, 1)], -5, 5, "z")
    for k in range(9): s -= box(-84 + 20 * k, -74 + 20 * k, 20, 78, -5, 5)
    return s

def estop_pod():
    """Hand-held size box for the mushroom, 0.8 m of cable away from the control box and out of the arm's reach."""
    s = Pos(0, 0, 26) * Box(72, 72, 52); s = fillet(s.edges().filter_by(Axis.Z), 8); s = chamfer(s.faces().sort_by(Axis.Z)[-1].edges(), 2)
    i = Pos(0, 0, 22) * Box(66, 66, 54); s -= fillet(i.edges().filter_by(Axis.Z), 5)
    for x in (-1, 1):
        for y in (-1, 1): s += box(*sorted((x * 24, x * 34)), *sorted((y * 24, y * 34)), 3, 51) - cyl(P.INSERT["M3"], 2, 12, (x * 28, y * 28), "z")
    return s - cyl(22.5, 40, 60, (0, 0), "z") - cyl(8.5, -40, -30, (0, 14), "y")

def estop_plate():
    s = Pos(0, 0, 1.5) * Box(65, 65, 3); s = fillet(s.edges().filter_by(Axis.Z), 4.5); h = [(x * 28, y * 28) for x in (-1, 1) for y in (-1, 1)]
    s -= holes(P.CLR["M3"], h, -1, 5, "z") + holes(6.5, h, -1, 1.2, "z"); return s - holes(4.5, [(0, 20), (0, -20)], -1, 5, "z")     # two bench screws

def contents():
    """Purchased parts as simple blocks, for pictures and clearance."""
    bx, by, bw, bh = BOARD; out = [("supply LRS-200-24", box(PSU["x0"], PSU["x0"] + PSU["L"], PSU["y0"], PSU["y0"] + PSU["W"], FLOOR, FLOOR + PSU["H"]), "#b9bfc7"),
        ("base node board", box(bx, bx + bw, by, by + bh, 11, 12.6), "#1f6f54"), ("ESP32", box(bx + 8, bx + 36, by + 10, by + 62, 13, 20), "#33373d"), ("relay K1", box(bx + 70, bx + 99, by + 8, by + 21, 12.6, 38), "#e8e2d0"),
        ("servo regulator", box(bx + 44, bx + 62, by + 40, by + 58, 13, 21), "#2a78d6"), ("logic regulator", box(bx + 66, bx + 84, by + 40, by + 58, 13, 21), "#2a78d6"), ("CAN transceiver", box(bx + 44, bx + 66, by + 12, by + 24, 13, 18), "#2a78d6"),
        ("CANable", box(bx + 74, bx + 98, by + 26, by + 36, 13, 18), "#1baf7a"), ("fuse block", box(FUSE[0], FUSE[0] + FUSE[2], FUSE[1], FUSE[1] + FUSE[3], FLOOR, 36), "#26282b"),
        ("IEC inlet", box(-LX / 2 - 3, -LX / 2 + 32, -83, -37, 15, 41), "#26282b"), ("arm connector", cyl(20, LX / 2 - 22, LX / 2 + 14, (-60, 32), "x"), "#b9bfc7")]
    for k in range(6): out.append((f"fuse {k}", box(FUSE[0] + 6 + 8 * k, FUSE[0] + 11 + 8 * k, FUSE[1] + 14, FUSE[1] + 33, 36, 42), ["#8a5cc9", "#8a5cc9", "#c98a3c", "#9aa1aa", "#8a5cc9", "#e5e7ea"][k]))
    return out

if __name__ == "__main__":
    for f in (tray, lid, estop_pod, estop_plate): s = f(); b = s.bounding_box().size; print(f.__name__, len(s.solids()), s.is_valid, f"{s.volume / 1000:.0f} cm3", [round(v, 1) for v in (b.X, b.Y, b.Z)])
    from render import scene, COL
    c = [(p, k) for _, p, k in contents()]; t = tray(); l = Pos(0, 0, HT) * lid()
    pl = scene([(t, COL["base"])] + c, size=(1500, 1050), view=(0.5, -1.0, 1.25), zoom=1.25); pl.screenshot(str(A / "exports/renders/control_box_open.png")); pl.close()
    pl = scene([(t, COL["base"]), (l, "#8793a3"), (Pos(0, -175, 0) * estop_pod(), "#e0b400"), (Pos(0, -175, 0) * (cyl(40, 62, 76, axis="z") + cyl(22, 20, 64, axis="z")), "#c62828")] + c, size=(1500, 1050), view=(-0.7, -1.0, 0.75), zoom=1.2); pl.screenshot(str(A / "exports/renders/control_box_closed.png")); pl.close()
    import itertools; S = contents(); S = [(n, p) for n, p, _ in S] + [("tray", t), ("lid", l)]
    for (a, p), (b, q) in itertools.combinations(S, 2):
        i = p & q; v = sum(x.volume for x in i.solids()) if i else 0
        if v > 5: print("overlap", a, b, round(v))
