"""Whole arm as one STEP file, in the display pose. Exact solids for modelled and purchased parts; the optimised links go in
as faceted bodies simplified to about 2,500 triangles, because free-form organic surfaces have no exact B-rep."""
from assembly import *
import manifold3d as mf
from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeSolid
from build123d.topology import Shape
from OCP.gp import gp_Pnt
from OCP.TopoDS import TopoDS
from OCP.TopAbs import TopAbs_SHELL
from OCP.TopExp import TopExp_Explorer

def faceted(m, n=2500):
    M = mf.Manifold(mf.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32))); tol = 0.1
    while M.num_tri() > n and tol < 2.5: M = M.simplify(tol); tol *= 1.35
    g = M.to_mesh(); v, f = np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts); sew = BRepBuilderAPI_Sewing(0.01)
    for t in f:
        pl = BRepBuilderAPI_MakePolygon(*[gp_Pnt(*map(float, v[i])) for i in t], True); mk = BRepBuilderAPI_MakeFace(pl.Wire(), True)
        if mk.IsDone(): sew.Add(mk.Face())
    sew.Perform(); e = TopExp_Explorer(sew.SewedShape(), TopAbs_SHELL); return Solid(BRepBuilderAPI_MakeSolid(TopoDS.Shell(e.Current())).Solid()), len(f)

if __name__ == "__main__":
    C = build(True); F = dict(zip(LINK_NAMES, [np.eye(4)] + frames(np.radians((0, 60, -75, -30, 0)))[:5])); kids = []
    for c in C:
        p = c["part"]
        if p is None: p, n = faceted(c["mesh"]); print(c["name"], n, "facets")
        T = F[c["link"]]; loc = Location(Plane(origin=tuple(T[:3, 3]), x_dir=tuple(T[:3, 0]), z_dir=tuple(T[:3, 2]))); q = loc * (p if isinstance(p, Shape) else Compound(list(p))); q.label = c["name"]
        try: q.color = Color(c["colour"])
        except Exception: pass
        kids.append(q)
    a = Compound(label="robot_arm", children=kids); out = A / "exports/robot_arm_assembly.step"; export_step(a, str(out)); print(out.name, f"{out.stat().st_size / 1e6:.1f} MB", len(kids), "bodies")
