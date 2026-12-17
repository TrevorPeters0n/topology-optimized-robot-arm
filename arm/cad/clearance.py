"""Smallest gap between neighbouring links while J4/J5 and J3 move through their whole range -> analysis/clearance.json"""
from interference import *
import json
if __name__ == "__main__":
    C = load(); B = {c["name"]: c for c in C}; out = {}
    def gap(link_a, link_b, joint, sweep, cap=12.0, skip=()):
        A_ = [c for c in C if c["link"] == link_a and not any(s in c["name"] for s in skip)]; B_ = [c for c in C if c["link"] in link_b and not any(s in c["name"] for s in skip)]; best = (cap, None, None, None)
        MA = [(c["name"], man(c["mesh"]), c["mesh"].bounds) for c in A_]
        for q in sweep:
            F = dict(zip(LINK_NAMES, [np.eye(4)] + frames(np.radians(q))[:5]))
            for c in B_:
                m = c["mesh"].copy(); m.apply_transform(np.linalg.inv(F[link_a]) @ F[c["link"]]); mb = man(m); bb = m.bounds
                for n, ma, ba in MA:
                    if np.any(bb[0] > ba[1] + best[0]) or np.any(ba[0] > bb[1] + best[0]): continue
                    g = ma.min_gap(mb, best[0])
                    if g < best[0]: best = (g, n, c["name"], q)
        return dict(gap_mm=round(float(best[0]), 2), a=best[1], b=best[2], pose=best[3])
    MATE = ("belt", "pulley", "brg", "axle", "M8", "M3", "spacer", "coupling", "hardware", "screw", "bolt", "M5")      # parts that touch across the joint by design
    out["forearm to wrist and gripper"] = gap("fore", ("wrist", "tool"), 3, [(0, 0, 0, a, b) for a in range(-110, 111, 10) for b in (0, 30, 60, 90)], skip=MATE + ("wrist_body",)); print(out, flush=True)
    out["upper arm to forearm and wrist"] = gap("upper", ("fore", "wrist", "tool"), 2, [(0, 0, a, b, 0) for a in range(-150, 151, 15) for b in (-110, -55, 0, 55, 110)], skip=MATE + ("EG17",)); print(out, flush=True)
    (A / "analysis/clearance.json").write_text(json.dumps(out, indent=1))
