"""Full assembly: every printed and purchased part, placed in its link frame, with masses.

COMPONENTS is a list of dicts: name, link, part (build123d, in the link frame) or mesh, mass [kg],
kind ('printed' / 'bought'), colour. `at_pose(q)` places link frames in the world."""
from common import *
import pickle, hashlib, numpy as np, trimesh
import parts as Q, hardware as H, links as L
from render import COL
sys.path.insert(0, str(A / "software"))
from armlib.kinematics import frames
CACHE = A / "exports/_cache"; CACHE.mkdir(parents=True, exist_ok=True)
MERGED = A / "topo/merged"            # <link>.stl once optimised
LINK_NAMES = ["base", "turret", "upper", "fore", "wrist", "tool"]
RHO = P.ABS.rho * 1e-6                # kg/mm3
TPU_RHO = 1.21e-6

def place(origin, x_dir, z_dir, part): return Plane(origin=origin, x_dir=x_dir, z_dir=z_dir) * part
def cyl_mass(d, L, rho=7.85e-6): return math.pi * d * d / 4 * L * rho

def build(use_topology=True):
    C = []
    def add(name, link, part, mass=None, kind="printed", colour=None, rho=RHO, qty=1):
        m = part if isinstance(part, trimesh.Trimesh) else mesh(part)
        C.append(dict(name=name, link=link, part=None if isinstance(part, trimesh.Trimesh) else part, mesh=m,
                      mass=mass if mass is not None else abs(m.volume) * rho, kind=kind, colour=colour or COL[link], qty=qty))
    buy = lambda n, l, p, m, c="metal": add(n, l, p, m, "bought", COL.get(c, c))
    B = Q.BASE; m48, dl = P.MOTOR_48, P.DRIVER_LEN
    # ---- base
    add("base_body", "base", Q.base_body()); add("base_deck", "base", Q.base_deck())
    for n, a in (("brg_32008_low", 14.0), ("brg_32008_up", 66.0)): buy(n, "base", H.bearing(P.BRG_32008, a, "z"), P.BRG_32008["mass"])
    mp = Pos(B["motor"][0], B["motor"][1], B["deck_z0"])
    buy("J1 motor", "base", mp * H.motor(), m48.mass, "motor"); buy("J1 driver", "base", mp * H.driver(), P.DRIVER_MASS, "driver")
    cp = B["counter"]
    buy("J1 countershaft", "base", cyl(8, 45, 113, cp, "z"), cyl_mass(8, 68))
    for a in (46, 75): buy(f"brg_608_{a}", "base", H.bearing(P.BRG_608, a, "z", cp), P.BRG_608["mass"])
    buy("pulley 20T J1 motor", "base", Pos(B["motor"][0], B["motor"][1], B["belt1_z"] - 12) * H.pulley(20), 0.010)
    buy("pulley 60T", "base", Pos(cp[0], cp[1], B["belt1_z"] + 6) * Rot(X=180) * (Cylinder(18.8, 12, align=(Align.CENTER, Align.CENTER, Align.MIN)) - Cylinder(4, 50)), 0.040)
    buy("pulley 20T counter", "base", Pos(cp[0], cp[1], B["belt2_z"] - 6) * Rot(X=0) * Pos(0, 0, 18) * Rot(X=180) * H.pulley(20, bore=8), 0.009)
    d1, d2 = P.DRIVES["J1"].belts
    a1 = math.degrees(math.atan2(cp[1] - B["motor"][1], cp[0] - B["motor"][0])); a2 = math.degrees(math.atan2(-cp[1], -cp[0]))
    buy("belt J1 a", "base", Pos(*B["motor"], B["belt1_z"]) * Rot(Z=a1) * H.belt(d1), 0.004, "belt")
    buy("belt J1 b", "base", Pos(*cp, B["belt2_z"]) * Rot(Z=a2) * H.belt(d2), 0.008, "belt")
    # ---- turret
    add("spindle", "turret", Q.spindle()); add("clamp_plate", "turret", Q.clamp_plate()); add("ring_pulley_160T", "turret", Q.ring_pulley())
    link_part(C, add, "turret", use_topology)
    sc = fuse([cyl(5, 4, 124, p, "z") + cyl(8.5, 124, 129, p, "z") for p in polar(14.5, 6)]); buy("6x M5x120", "turret", sc, 6 * 0.0185)
    HZ = P.H_SHOULDER
    gp = lambda part, y, o=(0, 0): place((o[0], y, o[1]), (1, 0, 0), (0, 1, 0), part)     # shaft toward +Y
    buy("EG23-G50", "turret", gp(H.gearbox(P.EG23), P.Y_J2_FACE, (0, HZ)), P.EG23.mass, "gearbox")
    module(add, buy, "J2", "turret", (0, P.Y_J2_FACE - P.EG23.length, HZ), (-1, 0, 0), (0, -1, 0))
    # ---- upper arm
    link_part(C, add, "upper", use_topology)
    buy("coupling 14 mm", "upper", place((0, P.Y_UPPER[1], 0), (1, 0, 0), (0, -1, 0), H.coupling(P.CPL14)), 0.085, "brass")
    yf = P.Y_UPPER[0] + P.J3_WEB; t = math.radians(P.J3_MOTOR_ANGLE_DEG); u = (math.cos(t), 0, math.sin(t))
    buy("EG17-G50", "upper", place((P.L1, yf, 0), u, (0, -1, 0), H.gearbox(P.EG17)), P.EG17.mass, "gearbox")
    module(add, buy, "J3", "upper", (P.L1, yf + P.EG17.length, 0), u, (0, 1, 0))
    buy("upper arm fasteners", "upper", fuse([cyl(8.5, 137, 142, p, "x") + cyl(8.5, 158, 162, p, "x") for p in [(y, z) for y in (54.5, 67.5) for z in (-L.SPLIT_BOLT_Z, L.SPLIT_BOLT_Z)]]), 0.055)
    # ---- forearm
    link_part(C, add, "fore", use_topology)
    buy("coupling 8 mm", "fore", place((0, 30, 0), (1, 0, 0), (0, 1, 0), H.coupling(P.CPL8)), 0.030, "brass")
    jm = lambda p: place((L.J4M_X, -29, 0), (1, 0, 0), (0, -1, 0), p)
    buy("J4 motor", "fore", jm(H.motor()), m48.mass, "motor"); buy("J4 driver", "fore", jm(H.driver()), P.DRIVER_MASS, "driver")
    yb = -41.4
    buy("pulley 16T J4", "fore", place((L.J4M_X, yb - 12, 0), (1, 0, 0), (0, 1, 0), H.pulley(16)), 0.007)
    buy("belt J4", "fore", place((L.J4M_X, yb, 0), (1, 0, 0), (0, -1, 0), H.belt(P.DRIVES["J4"].belts[0])), 0.007, "belt")
    buy("brg_6806_J4", "fore", H.bearing(P.BRG_6806, -34, "y", (P.L2, 0)), P.BRG_6806["mass"])
    buy("brg_608_J4", "fore", H.bearing(P.BRG_608, 27, "y", (P.L2, 0)), P.BRG_608["mass"])
    # ---- wrist
    add("j4_pulley_128T", "wrist", cached("j4_pulley")); add("wrist_body", "wrist", Q.wrist_body()); add("wrist_retainer", "wrist", Q.wrist_retainer())
    add("outer_spacer", "wrist", Q.outer_spacer())
    buy("M8x45 axle", "wrist", cyl(8, 10, 34) + cyl(13, 34, 42) + cyl(12, 22.2, 27), 0.030)
    for a in (12, 29): buy(f"brg_6805_{a}", "wrist", H.bearing(Q.BRG_6805, a, "x"), Q.BRG_6805["mass"])
    c5 = Q.W["c5"]; wm = lambda p: place((Q.W["x_face"], 0, c5), (0, 0, -1), (1, 0, 0), p)
    pm = P.MOTOR_PANCAKE
    buy("J5 motor", "wrist", wm(H.motor(pm)), pm.mass, "motor"); buy("J5 driver", "wrist", wm(H.driver(pm)), P.DRIVER_MASS, "driver")
    bx = Q.W["belt_x"]
    buy("pulley 16T J5", "wrist", place((bx - 10, 0, c5), (0, 0, -1), (1, 0, 0), H.pulley(16, 7.0, 5.5)), 0.006)
    buy("belt J5", "wrist", place((bx, 0, c5), (0, 0, -1), (1, 0, 0), H.belt(P.DRIVES["J5"].belts[0])), 0.003, "belt")
    # ---- tool (gripper)
    add("roll_hub_80T", "tool", cached("roll_hub")); add("roll_retainer", "tool", Q.roll_retainer())
    add("gripper_frame", "tool", Q.gripper_frame()); add("pinion", "tool", Rot(X=-math.degrees(GRIP / (Q.GR["m"] * Q.GR["zp"] / 2))) * Q.pinion(), colour=COL["metal"])
    add("jaw_a", "tool", Q.jaw(1, GRIP)); add("jaw_b", "tool", Q.jaw(-1, GRIP))
    buy("DS3218 servo", "tool", place((Q.GR["top"], 0, 0), (0, 0, -1), (1, 0, 0), H.servo()), 0.067, "motor")
    for s in (1, -1): buy(f"rod {s}", "tool", cyl(6, -44, 44, (Q.GR["rod_x"], s * Q.GR["rod_z"])), cyl_mass(6, 88))
    buy("M3 hardware", "tool", fuse([cyl(3, 7.5, 42.5, p, "x") + cyl(5.5, 42.5, 45.5, p, "x") for p in polar(9.75, 4)]), 0.018)
    return C

GRIP = 10.0       # jaw opening per side shown in the assembly, mm

_built = {}
def cached(fn):
    """Toothed pulleys are slow to build; keep them as BREP keyed by the source text."""
    key = hashlib.md5((Path(Q.__file__).read_text() + (A / "cad/common.py").read_text() + (A / "arm_params.py").read_text()).encode()).hexdigest()[:10]
    f = CACHE / f"{fn}_{key}.brep"
    if f.exists(): return import_brep(str(f))
    p = getattr(Q, fn)(); export_brep(p, str(f)); return p

def link_part(C, add, link, use_topology):
    f = MERGED / f"{link}.stl"
    if use_topology and f.exists(): add(f"{link}_link", link, trimesh.load(f))
    else: add(f"{link}_link", link, L.placeholder(link))

def module(add, buy, j, link, o, u, n):
    """Reducer input module: plate, pulleys, lock, cap, motor folded back beside the gearbox."""
    d = P.DRIVES[j]; st = d.belts[0]; m = Q.module_dims(j)
    W = lambda p: place(o, u, n, p); col = COL[link]
    add(f"{j} input plate", link, W(Q.module_plate(j))); add(f"{j} input cap", link, W(Q.module_cap(j)))
    add(f"{j} lock wheel", link, W(Q.lock_wheel()), colour=COL["metal"]); add(f"{j} lock spring (TPU)", link, W(Q.lock_spring()), colour=COL["tpu"], rho=TPU_RHO)
    add(f"{j} lock hub", link, W(Q.lock_hub(j)), colour=COL["brass"])
    M = Pos(m["C"], 0, 0)
    buy(f"{j} motor", link, W(M * H.motor()), d.motor.mass, "motor"); buy(f"{j} driver", link, W(M * H.driver()), P.DRIVER_MASS, "driver")
    buy(f"{j} stub shaft", link, W(cyl(m["shaft"], -22, 45, axis="z")), cyl_mass(m["shaft"], 67))
    buy(f"{j} brg", link, W(H.bearing(m["brg"], m["n_top"], "z")), m["brg"]["mass"])
    up = Pos(0, 0, 26.5) * Rot(X=180)                              # hub outward, belt zone n 8.5 .. 18.5
    buy(f"{j} pulley {st.t_out}T", link, W(up * H.pulley(st.t_out, bore=m["shaft"])), 0.022 if st.t_out == 40 else 0.010)
    buy(f"{j} pulley {st.t_in}T", link, W(M * up * H.pulley(st.t_in)), 0.010)
    buy(f"{j} belt", link, W(Pos(0, 0, 14.5) * Rot(Z=180) * Pos(-m["C"], 0, 0) * H.belt(st)), 0.004, "belt")
    buy(f"{j} lock solenoid", link, W(Pos(Q.LOCK_X - 0.1, 0, 32) * Rot(Y=90) * H.solenoid()), 0.040)
    buy(f"{j} lock pin 6x16", link, W(cyl(6, -35.4, -19.4, (0, 32), "x")), cyl_mass(6, 16), "brass")
    buy(f"{j} module screws", link, W(fuse([cyl(P.HEAD[m["scr"]], 41, 45.8, p, "z") for p in square(2 * m["post"])])), 0.030)

def at_pose(C, q_deg=(0, 0, 0, 0, 0)):
    F = [np.eye(4)] + frames(np.radians(q_deg))[:5]
    T = dict(zip(LINK_NAMES, F)); out = []
    for c in C:
        m = c["mesh"].copy(); m.apply_transform(T[c["link"]]); out.append((c, m))
    return out

def load(use_topology=True, refresh=False):
    """Built components as meshes (cached on the CAD sources)."""
    src = "".join((A / "cad" / f).read_text() for f in ("common.py", "parts.py", "hardware.py", "links.py", "assembly.py")) + (A / "arm_params.py").read_text()
    src += "".join(str(f.stat().st_mtime_ns) for f in sorted(MERGED.glob("*.stl"))) if use_topology and MERGED.exists() else ""
    f = CACHE / f"asm_{hashlib.md5((src + str(use_topology)).encode()).hexdigest()[:12]}.pkl"
    if f.exists() and not refresh: return pickle.loads(f.read_bytes())
    C = build(use_topology)
    for c in C: c["part"] = None
    f.write_bytes(pickle.dumps(C)); return C
