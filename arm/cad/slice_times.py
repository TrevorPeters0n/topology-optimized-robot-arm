"""Print time and filament for every printed part, from OrcaSlicer's own slicing engine (Bambu P1S, 0.4 mm nozzle, Generic ABS).
    python slice_times.py      reads exports/print_parts.json and exports/stl, writes exports/print_times.json
OrcaSlicer's own settings are not touched: it runs with a separate data folder in the temp directory."""
import json, re, subprocess, sys, tempfile, zipfile
from pathlib import Path
A = Path(__file__).resolve().parents[1]; ORCA = Path(r"C:\Program Files\OrcaSlicer"); PR = ORCA / "resources/profiles/BBL"
W = Path(tempfile.gettempdir()) / "robot_arm_slicing"; W.mkdir(exist_ok=True)

def resolve(kind, name):
    """Flatten a profile: the command line does not follow 'inherits'."""
    d = json.loads((PR / kind / f"{name}.json").read_text(encoding="utf8")); base = resolve(kind, d["inherits"]) if d.get("inherits") else {}
    base.update(d); base.pop("inherits", None); return base
def save(d, n): p = W / f"{n}.json"; p.write_text(json.dumps(d), encoding="utf8"); return str(p)

def slice_one(r, machine):
    fine = "0.12 mm" in r["note"]; tpu = r["material"].startswith("TPU")
    p = resolve("process", "0.12mm Fine @BBL P1P" if fine else "0.20mm Standard @BBL P1P"); p["compatible_printers"] = [machine["name"]]
    p.update(wall_loops=str(r["walls"]), sparse_infill_density=f"{r['infill']}%", sparse_infill_pattern="gyroid" if r["infill"] < 100 else "zig-zag",
             enable_support="0" if r["support"] == "no" else "1", support_type="tree(auto)", support_threshold_angle="35", brim_type="auto_brim", curr_bed_type="Textured PEI Plate")
    f = resolve("filament", "Generic TPU" if tpu else "Generic ABS"); f["compatible_printers"] = [machine["name"]]
    # the command line crashes on two-variant profiles (OrcaSlicer 2.3.2), so keep the standard nozzle only
    p.update(print_extruder_id=["1"], print_extruder_variant=["Direct Drive Standard"], filament_map=["1"], filament_map_mode="Auto For Flush"); f.update(filament_self_index=["1"], filament_extruder_variant=["Direct Drive Standard"])
    out = W / r["name"]; out.mkdir(exist_ok=True); [q.unlink() for q in out.glob("*")]
    c = [str(ORCA / "orca-slicer.exe"), "--datadir", str(W / "data"), "--load-settings", save(machine, "machine") + ";" + save(p, "process"), "--load-filaments", save(f, "filament"),
         "--arrange", "1", "--slice", "0", "--outputdir", str(out), "--export-3mf", "o.3mf", str(A / f"exports/stl/{r['name']}.stl")]
    q = subprocess.run(c, capture_output=True, text=True, cwd=W, timeout=900); z = out / "o.3mf"
    if not z.exists(): return dict(error=(q.stdout + q.stderr)[-400:], code=q.returncode)
    with zipfile.ZipFile(z) as k:
        g = [n for n in k.namelist() if n.endswith(".gcode")]; t = k.read(g[0]).decode("utf8", "ignore"); info = k.read("Metadata/slice_info.config").decode("utf8", "ignore")
    tm = re.search(r"total estimated time: (.*)", t) or re.search(r"estimated printing time.*= (.*)", t); w = re.search(r'key="weight" value="([\d.]+)"', info); s = re.search(r'key="prediction" value="(\d+)"', info)
    return dict(time=tm.group(1).strip() if tm else None, seconds=int(s.group(1)) if s else None, grams=float(w.group(1)) if w else None)

if __name__ == "__main__":
    mc = resolve("machine", "Bambu Lab P1S 0.4 nozzle"); mc.update(nozzle_volume_type=["Standard"], extruder_variant_list=["Direct Drive Standard"], printer_extruder_id=["1"], printer_extruder_variant=["Direct Drive Standard"]); only = sys.argv[1:]; R = json.loads((A / "exports/print_parts.json").read_text()); P = A / "exports/print_times.json"; T = json.loads(P.read_text()) if P.exists() else {}
    for r in R:
        if only and r["name"] not in only: continue
        T[r["name"]] = slice_one(r, mc); print(r["name"], T[r["name"]], flush=True); P.write_text(json.dumps(T, indent=1))
