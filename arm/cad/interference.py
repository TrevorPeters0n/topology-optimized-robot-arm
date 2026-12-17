"""Pairwise solid interference (manifold3d booleans) within and between links."""
from assembly import *
import manifold3d as mf, itertools

def man(m):
    return mf.Manifold(mf.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))

def clashes(C, q, between_only=False, min_mm3=4.0, skip=()):
    P_ = at_pose(C, q); M = [man(m) for _, m in P_]; bb = [m.bounds for _, m in P_]; out = []
    for i, j in itertools.combinations(range(len(P_)), 2):
        a, b = P_[i][0], P_[j][0]
        if between_only and a["link"] == b["link"]: continue
        if np.any(bb[i][0] > bb[j][1]) or np.any(bb[j][0] > bb[i][1]): continue
        v = (M[i] ^ M[j]).volume()
        if v > min_mm3 and not any(s in a["name"] or s in b["name"] for s in skip): out.append((a["name"], b["name"], round(v, 1)))
    return sorted(out, key=lambda t: -t[2])

if __name__ == "__main__":
    C = load()
    print("home pose"); [print("  ", *c) for c in clashes(C, (0, 0, 0, 0, 0))]
    seen = {}
    Q_ = [(0, 90, 0, 0, 0), (0, 100, -145, 0, 0), (0, 165, -150, 0, 90), (0, -15, 150, 0, 90), (0, 60, 150, 0, 45), (0, 45, 0, 110, 0), (0, 45, 0, -110, 90),
          (170, 0, 0, 0, 0), (-170, 60, 0, 60, 0), (0, 0, -150, 110, 0), (0, 0, -150, 110, 90), (0, 90, -150, -110, 90), (90, 20, 0, 0, 180), (0, 165, 0, 0, 0)]
    for q in Q_:
        c = clashes(C, q, True); print(q, len(c)); [print("     ", *x) for x in c[:12]]
