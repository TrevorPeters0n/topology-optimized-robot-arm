"""Independent FE check of the merged links (exact bores included), all load cases.
Usage: fea_check.py [h_mm] [link ...]. Writes analysis/fea_results.json, topo/link_compliance.json, docs/img/fea_<link>.png"""
from __future__ import annotations
import json, sys
from pathlib import Path
A = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(A), str(A / "cad"), str(A / "analysis")]
import numpy as np, trimesh
import arm_params as P, links as L
from common import polar, square
from voxfe import Model, von_mises
LC = json.loads((A / "analysis/load_cases.json").read_text()); TCP = dict(turret=(P.REACH, 0, P.H_SHOULDER), upper=(P.REACH, 0, 0), fore=(P.L2 + P.L3, 0, 0))
H = P.H_SHOULDER

def bolts(pts, R, y0, y1):
    """Nodes under bolt heads / around bolts parallel to Y, within radius R."""
    return lambda x, y, z: (y >= y0 - 1e-6) & (y <= y1 + 1e-6) & (np.min([np.hypot(x - a, z - b) for a, b in pts], 0) <= R)
def seat(c, r, y0, y1, h): return lambda x, y, z: (y >= y0 - 0.3 * h) & (y <= y1 + 0.3 * h) & (np.hypot(x - c[0], z - c[1]) <= r + 1.05 * h)

def interfaces(link, h):
    j3 = (P.L1, 0)
    if link == "turret": return (lambda x, y, z: (z < 96 + 0.55 * h) & (np.hypot(x, y) < 33.5)), {"pad": bolts(polar(P.EG23.bolt_circle / 2, 4, 45, (0, H)), 7.5, 35, 41)}
    if link == "upper": return bolts(polar(P.CPL14["bc"] / 2, 4, 45), 7.0, 47, 69), {"web": bolts(polar(P.EG17.bolt_circle / 2, 4, L.TH3 + 45, j3), 6.0, 47, 54.6)}
    return bolts(polar(P.CPL8["bc"] / 2, 4, 45), 5.5, 33, 47), {"web": bolts(square(31, (L.J4M_X, 0)), 7.0, -34.5, -28.5), "brgM": seat((P.L2, 0), 21.05, -34, -27, h), "brgP": seat((P.L2, 0), 11.05, 27, 34, h)}

def run(link, h=1.5, stl=None, png=True):
    m = trimesh.load(stl or A / f"topo/merged/{link}.stl"); E = P.ABS; M = Model(m, h, E.E, E.nu); sup, ld = interfaces(link, h)
    sn = M.nodes(sup); nd = {k: M.nodes(f) for k, f in ld.items()}; M.fix(sn); pt = {k: np.array(LC["points"]["turret" if k == "pad" else "upper" if (k == "web" and link == "upper") else k]) for k in nd}
    # interface used for the tip-motion lever: gearbox face, or both J4 bearing seats together
    out_nodes = np.concatenate([nd[k] for k in nd if k.startswith("brg")]) if link == "fore" else nd[next(iter(nd))]
    at = np.array([P.L2, 0, 0]) if link == "fore" else pt[next(iter(nd))]; lever = np.array(TCP[link]) - at
    # stress is judged two voxels away from held or loaded nodes (singular there by construction)
    from scipy.spatial import cKDTree
    far = cKDTree(M.X[np.concatenate([sn] + list(nd.values()))]).query(M.centre)[0] > 2.0 * h; full = M.rho > 0.5; pick = far & full
    res = dict(h=h, elements=len(M.el), dof=3 * M.nn, mass_kg=M.volume * E.rho * 1e-6, cases=[]); worst = None
    cases = LC[link] + [dict(name="Payload only (1 kg)", loads=LC["payload_only"][link])]
    for c in cases:
        f = sum(M.load(nd[k], v["F"], v["M"], pt[k]) for k, v in c["loads"].items()); u = M.solve(f); t, r = M.motion(u, out_nodes, at); tip = t + np.cross(r, lever); s = M.stress(u); vm = von_mises(s)
        i = np.flatnonzero(pick)[np.argmax(vm[pick])]; n = 1                     # layers stacked along Y (printed flat)
        if link == "turret": n = 2
        sh = [(3, 4), (3, 4), (4, 5)][n]; sh = {1: (3, 4), 2: (4, 5)}[n]
        sn_ = np.maximum(s[:, n], 0); tau = np.hypot(s[:, sh[0]], s[:, sh[1]]); lay = np.sqrt(sn_**2 + 3 * tau**2)
        sf = min(E.yield_xy / vm[pick].max(), E.yield_z / lay[pick].max())
        res["cases"].append(dict(name=c["name"], vm_max=float(vm[pick].max()), vm_at=M.centre[i].round(1).tolist(), layer_max=float(lay[pick].max()), SF=float(sf), disp_mm=float(np.linalg.norm(t)), rot_mrad=(r * 1e3).round(4).tolist(), tip_mm=tip.round(4).tolist(), residual=float(M.relres)))
        if worst is None or sf < worst[0]: worst = (sf, c["name"], vm, u)
    res["SF_min"] = min(c["SF"] for c in res["cases"])
    st = next(c for c in res["cases"] if c["name"].startswith("Static")); py = res["cases"][-1]; res["tip_static_mm"] = abs(st["tip_mm"][2]); res["tip_payload_mm"] = abs(py["tip_mm"][2])
    if png: picture(link, M, worst)
    return res

def picture(link, M, worst):
    import pyvista as pv; pv.OFF_SCREEN = True
    sf, name, vm, u = worst; cells = np.hstack([np.full((len(M.conn), 1), 8), M.conn[:, [0, 4, 6, 2, 1, 5, 7, 3]]]).ravel()
    g = pv.UnstructuredGrid(cells, np.full(len(M.conn), pv.CellType.HEXAHEDRON), M.X); U = u.reshape(-1, 3); k = 12.0 / max(np.abs(U).max(), 1e-9); k = float(f"{min(k, 60):.1g}")
    g.points = M.X + k * U; g["von Mises [MPa]"] = vm; s = g.threshold(-1).cell_data_to_point_data().extract_surface(algorithm="dataset_surface").smooth(n_iter=40, relaxation_factor=0.12)
    pl = pv.Plotter(off_screen=True, window_size=(1500, 900)); pl.set_background("white"); top = float(np.percentile(vm, 99.7))
    pl.add_mesh(s, scalars="von Mises [MPa]", cmap=["#eef4fc", "#bcd6f5", "#78aeea", "#2a78d6", "#174a8b", "#0b2a55"], clim=(0, top), smooth_shading=True, scalar_bar_args=dict(color="#1a1a19", title="von Mises [MPa]", vertical=True, position_x=0.9, position_y=0.2, height=0.6, width=0.05, title_font_size=18, label_font_size=16))
    pl.view_vector({"turret": (1, 1.1, 0.6), "upper": (0.25, 1, 0.35), "fore": (0.5, -1, 0.55)}[link], (0, 0, 1)); pl.enable_parallel_projection(); pl.reset_camera(); pl.camera.zoom(1.25)
    pl.add_text(f"{link}: {name}, SF {sf:.1f}, deformation x{k:g}", font_size=12, color="#1a1a19"); pl.screenshot(str(A / f"docs/img/fea_{link}.png")); pl.close()

if __name__ == "__main__":
    h = float(sys.argv[1]) if len(sys.argv) > 1 else 1.5; ls = sys.argv[2:] or ["turret", "upper", "fore"]; f = A / "analysis/fea_results.json"; R = json.loads(f.read_text()) if f.exists() else {}
    for l in ls:
        r = R[l] = run(l, h); print(f"{l}: {r['elements']} elements, {r['dof']} dof, mass {r['mass_kg']:.3f} kg, SF_min {r['SF_min']:.2f}, tip static {r['tip_static_mm']:.3f} mm, payload only {r['tip_payload_mm']:.3f} mm")
        for c in r["cases"]: print(f"   {c['name']:34s} vM {c['vm_max']:6.2f}  layer {c['layer_max']:6.2f}  SF {c['SF']:6.2f}  interface {c['disp_mm']:.3f} mm  tip {c['tip_mm']}  res {c['residual']:.0e}")
    f.write_text(json.dumps(R, indent=1)); nm = dict(turret="Turret", upper="Upper arm", fore="Forearm")
    if all(k in R for k in nm): (A / "topo/link_compliance.json").write_text(json.dumps({nm[k]: [R[k]["tip_static_mm"], R[k]["tip_payload_mm"]] for k in nm}, indent=1))
