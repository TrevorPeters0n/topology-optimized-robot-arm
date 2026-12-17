"""Write the topology-tool setup files (<link>.generate.json) from arm_params, the CAD interface
constants (cad/links.py) and analysis/load_cases.json. Usage: make_setups.py [outdir] [link=volfrac ...]"""
import json, sys
from pathlib import Path
A = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(A), str(A / "cad")]
import links as L, parts as Q, arm_params as P
LC = json.loads((A / "analysis/load_cases.json").read_text())
MAT = dict(name=P.ABS.name, E_MPa=P.ABS.E, nu=P.ABS.nu, yield_MPa=P.ABS.yield_xy, density_g_cm3=P.ABS.rho,
           yield_across_layers_MPa=P.ABS.yield_z, interlayer_shear_MPa=0, print_wall_mm=1.6, print_infill=1.0)
H = P.H_SHOULDER

def tube(n, p, e, od, id_, clear=False): return dict(name=n, kind="tube", pos_mm=p, end_mm=e, boss_mm=od, hole_mm=id_, keep_clear=clear)
def block(n, p, ax, a, b, h): return dict(name=n, kind="block", pos_mm=p, axis=ax, angle_deg=0, size_a_mm=a, size_b_mm=b, height_mm=h)
def kcyl(n, p, ax, d, h): return dict(name=n, kind="cylinder", pos_mm=p, axis=ax, angle_deg=0, size_a_mm=d, size_b_mm=d, size_c_mm=h)
def kbox(n, p, ax, a, b, c, ang=0): return dict(name=n, kind="box", pos_mm=p, axis=ax, angle_deg=ang, size_a_mm=a, size_b_mm=b, size_c_mm=c)
Y, X, Z = [0, 1, 0], [1, 0, 0], [0, 0, 1]

def upper():
    y0, y1 = P.Y_UPPER; e = P.L1; c2, g = P.CPL14, P.EG17; s = L.SPLIT_X; yf = y0 + P.J3_WEB
    t = P.J3_MOTOR_ANGLE_DEG; import math
    ux, uz = math.cos(math.radians(t)), math.sin(math.radians(t)); ang = (180 - t)       # tool frame on +Y: u0 = -X, v0 = +Z
    zc = sum(L.SPLIT_Z) / 2; zh = L.SPLIT_Z[1] - L.SPLIT_Z[0]
    F = [tube("J2 hub (coupling)", [0, y0, 0], [0, y1 - 6, 0], 50, c2["hub_d"] + 0.6, True),
         tube("J2 hub rim", [0, y0, 0], [0, y1, 0], L.HUB2_D, c2["flange_d"] + 0.6),
         dict(name="J3 web", kind="pad", pos_mm=[e, y0 + P.J3_WEB / 2, 0], axis=Y, angle_deg=ang, size_a_mm=L.WEB3, size_b_mm=L.WEB3, height_mm=P.J3_WEB, keep_clear=False)]
    for sg in (1, -1): F.append(block(f"split flange {sg:+d}", [s, (y0 + y1) / 2, sg * zc], X, y1 - y0, zh, 2 * L.SPLIT_T))
    K = [kcyl("coupling flange", [0, y1 - 2.5, 0], Y, c2["flange_d"] + 0.8, 7), kcyl("EG17 pilot", [e, yf - 3, 0], Y, g.pilot_d + 0.4, 8),
         kbox("EG17 body", [e, (yf + y1 + 1) / 2, 0], Y, 43.2, 43.2, y1 + 1 - yf, ang),
         kbox("J3 motor", [e + 59.75 * ux, (yf + 0.6 + y1 + 1) / 2, 59.75 * uz], Y, 48.5, 46, y1 + 0.4 - yf, ang)]
    for y in (54.5, 67.5):
        for z in (-L.SPLIT_BOLT_Z, L.SPLIT_BOLT_Z):
            for d in (-1, 1): K.append(kcyl(f"bolt access {y} {z:+.0f} {d:+d}", [s + d * (L.SPLIT_T + 12), y, z], X, 10.6, 24))
    return dict(F=F, K=K, margin=[0, 0, 0, 0, 1, 1], support=[0], loads={"web": 2}, min_t=3.0)

def turret():
    g = P.EG23
    F = [tube("spindle boss", [0, 0, 110], [0, 0, 124], Q.BOSS_D, 18, True), tube("ring pulley plate", [0, 0, 110], [0, 0, 118], L.PLATE_D, 18, True),
         dict(name="EG23 pad", kind="pad", pos_mm=[0, 41, H], axis=[0, -1, 0], angle_deg=0, size_a_mm=64, size_b_mm=64, height_mm=10, keep_clear=True)]
    K = [kcyl("EG23 pilot", [0, 41, H], Y, g.pilot_d + 0.4, 12), kcyl("spindle bolt access", [0, 0, 151.5], Z, 41, 55), kbox("J2 motor", [-71.2, -22, H + 4], Z, 76, 47.4, 54)]
    return dict(F=F, K=K, margin=[2, 2, 2, 0, 0, 2], support=[0], loads={"pad": 2}, min_t=3.0)

def fore():
    c8 = P.CPL8; j = P.L2; m = L.J4M_X; b, n = P.BRG_6806, P.BRG_608
    F = [tube("J3 hub (coupling)", [0, 34, 0], [0, 46, 0], 34, c8["hub_d"] + 0.5, True), tube("J3 hub rim", [0, 24, 0], [0, 46, 0], 50, c8["flange_d"] + 0.8),
         block("J4 motor web", [m, -31.5, 0], Y, 52, 48, 5), tube("6806 seat", [j, -34, 0], [j, -24, 0], 54, b["D"]), tube("608 seat", [j, 24, 0], [j, 34, 0], 36, n["D"]),
         block("J4 sensor pad", [j - 37, -30, 0], Y, 14, 14, 8)]
    K = [kcyl("coupling access", [0, -0.5, 0], Y, c8["flange_d"] + 0.8, 69), kbox("J4 motor", [m, 9, 0], Y, 46.8, 43.6, 76), kcyl("J4 motor pilot", [m, -32, 0], Y, 25, 8),
         kcyl("wrist sweep", [j, 0, 0], Y, 2 * L.SWEEP_R, 2 * L.SWEEP_Y), kcyl("6806 bore", [j, -30, 0], Y, 36, 12), kcyl("608 bore", [j, 30, 0], Y, 14, 14)]
    return dict(F=F, K=K, margin=[0, 0, 0, 0, 11, 11], support=[0], loads={"web": 2, "brgM": 3, "brgP": 4}, min_t=3.0)

DEF = dict(upper=upper, turret=turret, fore=fore)
VF = dict(upper=0.36, turret=0.36, fore=0.19)
FEA = json.loads((A / "analysis/fea_results.json").read_text()) if (A / "analysis/fea_results.json").exists() else {}
PAYLOAD_SHARE = 0.65        # share of the objective given to the payload-only case

def weights(link, cases):
    """The compliance of the payload-only case is payload force x tip sag caused by this link, so it is
    the quantity to minimise. The other cases share the rest equally, each scaled by its own compliance."""
    d = DEF[link](); C = []
    for c in cases:                                   # compliance estimate ~ force and moment magnitude squared, from the last FE check
        r = next((x for x in FEA.get(link, {}).get("cases", []) if x["name"] == c["name"]), None); f = [v for v in c["loads"].values()]
        C.append(sum(sum(x * x for x in v["F"]) * 1e4 + sum(x * x for x in v["M"]) for v in f))
    n = len(cases) - 1; return [PAYLOAD_SHARE if i == n else (1 - PAYLOAD_SHARE) / n * C[-1] / C[i] for i in range(n + 1)]

def setup(link, vf=None, min_t=None, overhang=-1, sf=0.0, max_iter=250):
    d = DEF[link](); cases = LC[link] + [dict(name="Payload only (1 kg)", loads=LC["payload_only"][link])]; w = weights(link, cases); loads = []
    for i, c in enumerate(cases):
        for s in d["support"]: loads.append(dict(kind="support", feature=s, load_case=i, fix=[True] * 3))
        for k, v in c["loads"].items():
            loads.append(dict(kind="force", feature=d["loads"][k], load_case=i, force_N=v["F"]))
            if any(abs(x) > 0.5 for x in v["M"]): loads.append(dict(kind="torque", feature=d["loads"][k], load_case=i, torque_Nmm=v["M"]))
    mt = min_t or d["min_t"]
    return dict(format="topopt-generate-1", voxel_size_mm=round(mt / 3, 3), margin_mm=d["margin"], material=MAT, export_upsample=2, smooth_iters=8,
                features=d["F"], keep_outs=d["K"], load_cases=[dict(name=c["name"], weight=round(x / w[-1], 6), enabled=True, g_load=[0, 0, -1]) for c, x in zip(cases, w)], loads=loads,
                settings=dict(formulation="min_compliance", volfrac=vf or VF[link], safety_factor=sf, min_thickness_mm=mt, overhang_dir=overhang, max_iter=max_iter, coarse_to_fine=True))

if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else A / "topo/setups"; out.mkdir(parents=True, exist_ok=True)
    for l in DEF: (out / f"{l}.generate.json").write_text(json.dumps(setup(l), indent=1)); print("wrote", out / f"{l}.generate.json")
