"""Merge the optimiser's mesh with the exact B-rep interfaces:  (optimised + add) - cut.
Usage: merge.py <link> <optimised.stl>   -> topo/merged/<link>.stl (+ split halves for the upper arm)."""
from common import *
import links as L, numpy as np, trimesh, manifold3d as mf
OUT = A / "topo/merged"; OUT.mkdir(parents=True, exist_ok=True)

def man(m): return mf.Manifold(mf.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))
def tri(M):
    g = M.to_mesh(); return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=True)
def largest(M):
    c = sorted(M.decompose(), key=lambda k: -k.volume()); return c[0], sum(k.volume() for k in c[1:])

def merge(link, stl, tol=0.04):
    t = trimesh.load(stl); opt = man(t)
    if opt.status() != mf.Error.NoError: raise RuntimeError(f"optimised mesh is not manifold: {opt.status()}")
    add, cut = (man(mesh(f(), 0.02, 0.1)) for f in (getattr(L, "add_" + link), getattr(L, "cut_" + link)))
    body = opt.simplify(tol)
    if link == "turret":                              # the gearbox clearance thins the roof to 1.4 mm: grow it outward to 3 mm
        roof = body ^ mf.Manifold.cube((200, 200, 40)).translate((-100, -100, P.H_SHOULDER + 31))
        for dz in (0.55, 1.1, 1.6): body += roof.translate((0, 0, dz))
    M, lost = largest((body + add) - cut); m = tri(M)
    m.export(OUT / f"{link}.stl"); info = dict(triangles_in=len(t.faces), triangles_out=len(m.faces), watertight=bool(m.is_watertight), volume_mm3=m.volume, mass_kg=m.volume * P.ABS.rho * 1e-6,
        lost_mm3=lost, bounds=m.bounds.round(2).tolist(), interface_volume_mm3=add.volume())
    if link == "upper":
        for n, s in (("a", -1), ("b", 1)):
            half = mf.Manifold.cube((600, 400, 400)).translate((L.SPLIT_X - 600 if s < 0 else L.SPLIT_X, -200, -200)); h, lost = largest(M ^ half); hm = tri(h); hm.export(OUT / f"upper_{n}.stl")
            info[f"half_{n}"] = dict(size=(hm.bounds[1] - hm.bounds[0]).round(1).tolist(), watertight=bool(hm.is_watertight), lost_mm3=lost)
    return m, info

if __name__ == "__main__":
    import json; m, i = merge(sys.argv[1], sys.argv[2]); print(json.dumps(i, indent=1))
    f = OUT / "merge_info.json"; d = json.loads(f.read_text()) if f.exists() else {}; i["source"] = str(Path(sys.argv[2]).resolve().relative_to(A)); d[sys.argv[1]] = i; f.write_text(json.dumps(d, indent=1))
