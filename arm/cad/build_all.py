"""Regenerate everything that depends on arm_params.py: part STL and STEP files, mass properties, URDF, assembly STEP.
    python build_all.py            everything (about 3 minutes)
Optimised links are taken from topo/merged; run topo/run_topo.sh and cad/merge.py to make new ones."""
import json, subprocess, time
from common import *
import numpy as np, trimesh
import parts as Q, links as L, control_box as B
from assembly import MERGED, cached
OUT = A / "exports"; (OUT / "stl").mkdir(parents=True, exist_ok=True); (OUT / "step").mkdir(parents=True, exist_ok=True)
X, Y, Z, NZ = (1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1)
# name: (builder, args, quantity, material, build direction in the part's frame, support?, walls, infill %, note)
ABS, TPU = "ABS", "TPU 95A"
PRINTS = {
    "base_body": (Q.base_body, (), 1, ABS, Z, "yes, belt window", 4, 30, "40 mm bench footprint bolts in the corners"),
    "base_deck": (Q.base_deck, (), 1, ABS, NZ, "no", 4, 40, ""), "spindle": (Q.spindle, (), 1, ABS, (0, 0, -1), "no", 6, 100, "print flange down"),
    "clamp_plate": (Q.clamp_plate, (), 1, ABS, Z, "no", 5, 60, ""), "ring_pulley_160T": (Q.ring_pulley, (), 1, ABS, NZ, "no", 4, 50, "0.12 mm layers for clean teeth"),
    "j2_input_plate": (Q.module_plate, ("J2",), 1, ABS, Z, "no", 4, 40, ""), "j2_input_cap": (Q.module_cap, ("J2",), 1, ABS, NZ, "small, lock pocket", 4, 40, ""),
    "j3_input_plate": (Q.module_plate, ("J3",), 1, ABS, Z, "no", 4, 40, ""), "j3_input_cap": (Q.module_cap, ("J3",), 1, ABS, NZ, "small, lock pocket", 4, 40, ""),
    "lock_wheel": (Q.lock_wheel, (), 2, ABS, Z, "no", 6, 100, ""), "lock_spring": (Q.lock_spring, (), 2, TPU, Z, "no", 3, 100, "sets the impact torque: test first"),
    "lock_hub_j2": (Q.lock_hub, ("J2",), 1, ABS, Z, "no", 6, 100, ""), "lock_hub_j3": (Q.lock_hub, ("J3",), 1, ABS, Z, "no", 6, 100, ""),
    "j4_pulley_128T": (Q.j4_pulley, (), 1, ABS, (0, 1, 0), "yes, under the pulley", 5, 60, "0.12 mm layers"), "wrist_body": (Q.wrist_body, (), 1, ABS, X, "yes", 4, 50, ""),
    "wrist_retainer": (Q.wrist_retainer, (), 1, ABS, X, "no", 4, 100, ""), "outer_spacer": (Q.outer_spacer, (), 1, ABS, X, "no", 4, 100, ""), "roll_retainer": (Q.roll_retainer, (), 1, ABS, X, "no", 4, 100, ""),
    "roll_hub_80T": (Q.roll_hub, (), 1, ABS, (-1, 0, 0), "no", 5, 100, "0.12 mm layers"), "gripper_frame": (Q.gripper_frame, (), 1, ABS, X, "yes", 4, 50, ""),
    "pinion": (Q.pinion, (), 1, ABS, X, "no", 6, 100, "or resin"), "jaw": (Q.jaw, (), 2, ABS, X, "yes, under the rod guides", 4, 100, "pads: 2 mm TPU or rubber"),
    "control_box_tray": (B.tray, (), 1, ABS, Z, "no", 3, 20, "PETG works too"), "control_box_lid": (B.lid, (), 1, ABS, (0, 0, -1), "no", 3, 20, "print top face down"),
    "estop_pod": (B.estop_pod, (), 1, ABS, (0, 0, -1), "no", 3, 30, "yellow"), "estop_plate": (B.estop_plate, (), 1, ABS, Z, "no", 3, 40, ""),
}
LINKS = {"turret": ("turret", 1, Z), "upper_a": ("upper_a", 1, Y), "upper_b": ("upper_b", 1, Y), "forearm": ("fore", 1, Y)}
VORON, P1S = 115.0, 250.0

def align(d):
    """Rotation that turns build direction d to +Z."""
    return trimesh.geometry.align_vectors(np.asarray(d, float), (0, 0, 1))
def fit(m):
    e = np.sort(m.bounds[1] - m.bounds[0]); s = m.bounds[1] - m.bounds[0]
    return "Voron 0.2 or P1S" if s.max() <= VORON else ("P1S" if s.max() <= P1S else "DOES NOT FIT")
def flat(m, d):
    m = m.copy(); m.apply_transform(align(d)); m.apply_translation([*(-m.bounds.mean(0)[:2]), -m.bounds[0][2]]); return m
def overhang(m):
    """Share of the surface that faces down steeper than 45 deg and is not on the plate."""
    n, a, c = m.face_normals, m.area_faces, m.triangles_center; return float(a[(n[:, 2] < -0.7072) & (c[:, 2] > 0.3)].sum() / a.sum())

def main():
    rows = []; t0 = time.time()
    for n, (f, a, qty, mat, up, sup, walls, inf, note) in PRINTS.items():
        p = cached(f.__name__) if f in (Q.j4_pulley, Q.roll_hub) else f(*a); export_step(p, str(OUT / f"step/{n}.step")); m = flat(mesh(p, 0.03, 0.12), up); m.export(OUT / f"stl/{n}.stl")
        rows.append(dict(name=n, qty=qty, material=mat, size=(m.bounds[1] - m.bounds[0]).round(1).tolist(), printer=fit(m), volume_cm3=m.volume / 1e3, support=sup, overhang=overhang(m), walls=walls, infill=inf, note=note, watertight=bool(m.is_watertight)))
    for n, (f, qty, up) in LINKS.items():
        s = MERGED / f"{f}.stl"
        if not s.exists(): print("missing", s.name); continue
        m = trimesh.load(s); m = flat(m, up); m.export(OUT / f"stl/{n}.stl")
        rows.append(dict(name=n, qty=qty, material=ABS, size=(m.bounds[1] - m.bounds[0]).round(1).tolist(), printer=fit(m), volume_cm3=m.volume / 1e3, support="yes", overhang=overhang(m), walls=6, infill=100, note="topology-optimised, print solid", watertight=bool(m.is_watertight)))
    (OUT / "print_parts.json").write_text(json.dumps(rows, indent=1))
    for r in rows: print(f"{r['name']:18s} x{r['qty']} {str(r['size']):24s} {r['printer']:17s} {r['volume_cm3']:6.1f} cm3  overhang {r['overhang']:.1%}  {'ok' if r['watertight'] else 'NOT WATERTIGHT'}")
    for s in ("cad/mass_properties.py", "urdf/make_urdf.py", "cad/export_assembly.py"): print("--", s); print("\n".join(subprocess.run([sys.executable, str(A / s)], capture_output=True, text=True, cwd=str((A / s).parent)).stdout.splitlines()[-3:]))
    print(f"{time.time() - t0:.0f} s")

if __name__ == "__main__": main()
