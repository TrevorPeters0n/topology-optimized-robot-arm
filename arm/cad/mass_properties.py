"""Link masses, centres of mass and inertias from the assembly -> exports/mass_properties.json.
The gripper ('tool' bodies beyond the roll hub) counts toward the 1 kg payload requirement."""
from assembly import *
import json
GRIPPER = ("gripper_frame", "pinion", "jaw_a", "jaw_b", "DS3218 servo", "rod 1", "rod -1")

def body(c):
    """Uniform density scaled to the component mass (mm, kg -> kg m2)."""
    m = c["mesh"]; k = c["mass"] / abs(m.volume)
    return dict(m=c["mass"], com=m.center_mass.copy(), I=m.moment_inertia * k)

def combine(bs):
    M = sum(b["m"] for b in bs); c = sum(b["m"] * b["com"] for b in bs) / M; I = np.zeros((3, 3))
    for b in bs:
        d = b["com"] - c; I += b["I"] + b["m"] * (d @ d * np.eye(3) - np.outer(d, d))
    return M, c, I

def main(write=True, wiring=dict(upper=0.06, fore=0.05, wrist=0.02)):
    C = load(); out = {"links": {}, "components": []}
    for ln in LINK_NAMES:
        bs = [body(c) for c in C if c["link"] == ln and not (ln == "tool" and c["name"] in GRIPPER)]
        if ln in wiring:                                   # cable allowance spread along the link
            x = {"upper": 150, "fore": 90, "wrist": 0}[ln]; bs.append(dict(m=wiring[ln], com=np.array([x, 10.0, 0]), I=np.zeros((3, 3))))
        M, c, I = combine(bs); out["links"][ln] = dict(mass_kg=M, com_mm=c.tolist(), inertia_kgm2=(I * 1e-6).tolist())
    g = [body(c) for c in C if c["name"] in GRIPPER]; M, c, I = combine(g)
    out["gripper"] = dict(mass_kg=M, com_mm=c.tolist(), inertia_kgm2=(I * 1e-6).tolist())
    out["components"] = [dict(name=c["name"], link=c["link"], kind=c["kind"], mass_kg=float(c["mass"]), com_mm=c["mesh"].center_mass.tolist()) for c in C]
    if write: P.MASS_JSON.write_text(json.dumps(out, indent=1))
    return out

if __name__ == "__main__":
    o = main()
    for k, v in o["links"].items(): print(f"{k:7s} {v['mass_kg']:.3f} kg  com {np.round(v['com_mm'],1)}")
    print("gripper", round(o["gripper"]["mass_kg"], 3), "-> object limit", round(P.PAYLOAD_KG - o["gripper"]["mass_kg"], 3), "kg")
