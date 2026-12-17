"""Volume-fraction sweep on coarse voxels: how much stiffness does each extra gram buy?
    python sweep.py          runs the tool for 3 links x 5 fractions (about 20 min), writes sweep/results.json and docs/img/p4_vf_sweep.png
    python sweep.py plot     only redraws the figure
The load-carrying faces and everything else are as in the final setups; only voxel size (1.5x) and minimum thickness differ, so read it as a trend."""
import json, os, re, subprocess, sys
from pathlib import Path
A = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(A), str(A / "analysis"), str(A / "topo")]
TOOL = os.environ.get("TOPOPT_CLI", str(A.parents[1] / "Topology Optimizer/build/topopt_cli.exe")); O = A / "topo/sweep"; O.mkdir(exist_ok=True); F = O / "results.json"
VFS = dict(upper=(0.22, 0.29, 0.36, 0.44, 0.52), turret=(0.22, 0.29, 0.36, 0.44, 0.52), fore=(0.11, 0.15, 0.19, 0.24, 0.30))
if "plot" not in sys.argv:
    import make_setups as S; R = json.loads(F.read_text()) if F.exists() else {}
    for l, vs in VFS.items():
        for v in vs:
            k = f"{l}_{v:g}"
            if k in R: continue
            p = O / f"{k}.generate.json"; p.write_text(json.dumps(S.setup(l, vf=v, min_t=1.5 * S.DEF[l]()["min_t"]), indent=1))
            q = subprocess.run([TOOL, "generate", str(p), "--out", str(O / k), "--max-iter", "80", "--no-buckling"], capture_output=True, text=True); (O / f"{k}.log").write_text(q.stdout + q.stderr, encoding="utf8")
            c = re.findall(r"Payload only \(1 kg\)\s+([\d.e+-]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", q.stdout); m = re.findall(r"mass ([\d.]+) g", q.stdout); s = re.findall(r"Lowest safety factor ([\d.]+)", q.stdout)
            R[k] = dict(link=l, vf=v, exit=q.returncode, compliance=float(c[0][0]) if c else None, mass_g=float(m[-1]) if m else None, sf=float(s[0]) if s else None); print(k, R[k], flush=True); F.write_text(json.dumps(R, indent=1))
            for b in (O / k).glob("*.bin"): b.unlink()
