"""Fast capsule collision model (software/armlib/collision.py) against the exact CAD meshes.
Random poses over the full joint ranges; the mesh test is a boolean intersection per link pair plus the lowest vertex.
A pose the capsules call free but the meshes call a hit is dangerous; the opposite only costs workspace."""
import json, sys
from pathlib import Path
import numpy as np, manifold3d as mf, trimesh
A = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(A), str(A / "software"), str(A / "cad")]
import arm_params as P
from armlib import collision as K
from armlib.kinematics import frames
from assembly import load

def links():
    C = load(); out = {}
    for c in C:
        if c["link"] in K.ORDER: out.setdefault(c["link"], []).append(c["mesh"])
    R = {}
    for k, ms in out.items():
        M = mf.Manifold.batch_boolean([mf.Manifold(mf.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32))) for m in ms], mf.OpType.Add).simplify(0.15); R[k] = M
    return R

def main(n=4000, seed=3):
    L = links(); V = {k: np.asarray(m.to_mesh().vert_properties)[:, :3] for k, m in L.items()}; print({k: m.num_tri() for k, m in L.items()})
    rng = np.random.default_rng(seed); lo, hi = np.radians(P.Q_MIN_DEG), np.radians(P.Q_MAX_DEG); tab = np.zeros((2, 2), int); bad = []; worst = {}
    for i in range(n):
        q = rng.uniform(lo, hi); fast = K.collisions(q); T = dict(zip(K.ORDER, [np.eye(4)] + frames(q)[:5])); W = {k: L[k].transform(T[k][:3, :4]) for k in L}; hits = []
        for a, b in K.PAIRS:
            ba, bb = np.array(W[a].bounding_box()), np.array(W[b].bounding_box())
            if np.any(ba[:3] > bb[3:]) or np.any(bb[:3] > ba[3:]): continue
            v = (W[a] ^ W[b]).volume()
            if v > 20: hits.append((a, b, round(v)))
        for k in K.FLOOR_LINKS:
            z = (V[k] @ T[k][2, :3] + T[k][2, 3]).min()
            if z < 0: hits.append((k, "bench", round(-z, 1)))
        tab[int(bool(hits)), int(bool(fast))] += 1
        if hits and not fast: bad.append((np.degrees(q).round(1).tolist(), hits)); [worst.__setitem__(h[:2], worst.get(h[:2], 0) + 1) for h in hits]
    r = dict(poses=n, both_free=int(tab[0, 0]), false_alarm=int(tab[0, 1]), missed=int(tab[1, 0]), both_hit=int(tab[1, 1]), missed_poses=bad[:20])
    print({k: v for k, v in r.items() if k != "missed_poses"}); print({f"{a}-{b}": n for (a, b), n in worst.items()}); [print("  ", *x) for x in bad[:14]]
    (A / "analysis/collision_validation.json").write_text(json.dumps(r, indent=1)); return r

if __name__ == "__main__": main(int(sys.argv[1]) if len(sys.argv) > 1 else 4000)
