"""Renders for the report and the assembly guide -> docs/img/.   python report_figures.py [hero explode section topo sheet ...]"""
from assembly import *
from render import scene, sheet, to_pv, INK
from control_box import tray, lid, estop_pod, contents, HT
import pyvista as pv, manifold3d as mf
from PIL import Image, ImageChops, ImageDraw, ImageFont
IMG = A / "docs/img"; CC = {}
def comps():
    if not CC: CC["c"] = load()
    return CC["c"]
def man(m): return mf.Manifold(mf.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))
def tri(M): g = M.to_mesh(); return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=False)
def moved(m, t=(0, 0, 0), T=None):
    m = m.copy()
    if T is not None: m.apply_transform(T)
    m.apply_translation(t); return m
def font(s, b=False): return ImageFont.truetype(f"C:/Windows/Fonts/segoeui{'b' if b else ''}.ttf", s)
def trim(p, pad=24):
    im = Image.open(p).convert("RGB")
    b = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox(); im.crop((max(b[0] - pad, 0), max(b[1] - pad, 0), min(b[2] + pad, im.width), min(b[3] + pad, im.height))).save(p)

def posed(q): return [(m, c["colour"]) for c, m in at_pose(comps(), q)]
def hero():
    T = trimesh.Trimesh(*[np.array(v) for v in (((-420, -420, -3), (620, -420, -3), (620, 420, -3), (-420, 420, -3)), ((0, 1, 2), (0, 2, 3)))])
    box_ = [(moved(mesh(p), (-150, 300, 0)), k) for _, p, k in contents()] + [(moved(mesh(tray()), (-150, 300, 0)), COL["base"]), (moved(mesh(lid()), (-150, 300, HT)), "#8793a3")]
    pod = [(moved(mesh(estop_pod()), (250, -190, 0)), "#e0b400"), (moved(mesh(cyl(40, 62, 76, axis="z") + cyl(22, 20, 64, axis="z")), (250, -190, 0)), "#c62828")]
    pl = scene(posed((-8, 48, -38, -62, 20)) + box_ + pod, size=(2200, 1500), view=(0.75, -1.2, 0.42), zoom=1.35); pl.enable_anti_aliasing("ssaa"); pl.screenshot(str(IMG / "hero.png")); pl.close(); trim(IMG / "hero.png")
    for n, q, v in (("pose_reach", (0, 0, 0, 0, 0), (0.15, -1, 0.15)), ("pose_park", P.Q_PARK_DEG, (0.6, -1, 0.35)), ("pose_pick", (0, 40, -70, -60, 0), (0.5, -1, 0.3))):
        pl = scene(posed(q), size=(1500, 1100), view=v, zoom=1.3); pl.enable_anti_aliasing("ssaa"); pl.screenshot(str(IMG / f"{n}.png")); pl.close(); trim(IMG / f"{n}.png")

def exploded(name, link, off, view, up=(0, 0, 1), size=(1900, 1250), zoom=1.0, legend=430):
    """off: {substring of component name: ((dx, dy, dz), label or None)}; parts in later links are put at q = 0."""
    F = dict(zip(LINK_NAMES, [np.eye(4)] + frames(np.zeros(5))[:5])); inv = np.linalg.inv(F[link]); it, lab = [], []
    for c in comps():
        for k, (d, l) in off.items():
            if c["name"].startswith(k) and c["link"] in (link, off.get("_also", link) if not isinstance(off.get("_also"), tuple) else link, *EXTRA.get(name, ())):
                m = moved(c["mesh"], d, inv @ F[c["link"]]); it.append((m, c["colour"])); lab.append((l, m.bounds.mean(0))) if l else None; break
    pl = scene(it, size=size, view=view, up=up, zoom=zoom); pl.enable_anti_aliasing("ssaa"); f = IMG / f"{name}.png"; pl.render(); ren = pl.renderer; pts = []
    for l, p in lab: ren.SetWorldPoint(*p, 1); ren.WorldToDisplay(); x, y, _ = ren.GetDisplayPoint(); pts.append((l, x, size[1] - y))
    pl.screenshot(str(f)); pl.close(); im = Image.open(f).convert("RGB"); bb = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox(); x0, y0_ = max(bb[0] - 20, 0), max(min(bb[1], (bb[1] + bb[3]) // 2 - 20 * len({l for l, _, _ in pts}) - 20) - 20, 0)
    im = im.crop((x0, y0_, min(bb[2] + 20, im.width), min(max(bb[3], y0_ + 40 * len({l for l, _, _ in pts}) + 60) + 20, im.height))); pts = [(l, x - x0, y - y0_) for l, x, y in pts]; W = Image.new("RGB", (im.width + legend, im.height), "white"); W.paste(im, (0, 0)); d = ImageDraw.Draw(W); n = {}; done = []
    for l, x, y in pts:
        if l in n: continue
        n[l] = len(n) + 1
        while any(abs(x - a) < 40 and abs(y - b) < 40 for a, b in done): y += 14; x += 10
        done.append((x, y)); d.ellipse((x - 19, y - 19, x + 19, y + 19), fill="white", outline=INK, width=3); d.text((x, y), str(n[l]), font=font(22, True), fill=INK, anchor="mm")
    y0 = im.height / 2 - len(n) * 20
    for l, i in n.items(): d.text((im.width + 34, y0 + i * 40), str(i), font=font(23, True), fill=INK, anchor="rm"); d.text((im.width + 50, y0 + i * 40), l, font=font(23), fill="#3a3a38", anchor="lm")
    W.save(f); trim(f)
EXTRA = {"ex_base": ("turret",), "ex_wrist": ("tool",), "ex_fore": ("wrist",)}
def explode():
    exploded("ex_base", "base", {"base_body": ((0, 0, 0), "base_body"), "brg_32008_low": ((0, 0, 110), "32008X bearing, opens down"), "brg_32008_up": ((0, 0, 100), "32008X bearing, opens up"), "spindle": ((0, 0, 205), "spindle"),
        "clamp_plate": ((0, 0, -90), "clamp_plate (preload)"), "ring_pulley": ((0, 0, 260), "ring_pulley_160T"), "6x M5x120": ((0, 0, 350), "6x M5x120 through bolts"), "base_deck": ((-190, -60, 40), "base_deck"), "J1 motor": ((-190, -60, -60), "J1 motor"), "J1 driver": ((-190, -60, -110), "SERVO42D drive"),
        "brg_608": ((-190, -60, 100), "608 bearings"), "J1 countershaft": ((-190, -60, 150), "8 mm countershaft"), "pulley 20T J1 motor": ((-190, -60, 110), "20T pulley"), "pulley 60T": ((-190, -60, 190), "60T pulley"), "pulley 20T counter": ((-190, -60, 230), "20T pulley"), "belt J1 a": ((-190, -60, 160), "belt 200-2MGT-9"), "belt J1 b": ((-100, 0, 320), "belt 400-2MGT-9")}, (0.75, -1.2, 0.5), size=(1800, 1500))
    exploded("ex_shoulder", "turret", {"turret_link": ((0, 150, 0), "turret (optimised)"), "EG23": ((0, 10, 0), "EG23-G50 gearbox"), "J2 input plate": ((0, -30, 0), "j2_input_plate"), "J2 motor": ((0, 45, 0), "J2 motor"), "J2 driver": ((0, 75, 0), "SERVO42D drive"), "J2 pulley 20T": ((0, -50, 0), "20T pulley"), "J2 pulley 40T": ((0, -62, 0), "40T pulley"),
        "J2 belt": ((0, -88, 0), "belt 200-2MGT-9"), "J2 stub shaft": ((0, -20, 0), None), "J2 lock spring": ((0, -112, 0), "lock_spring (TPU)"), "J2 lock hub": ((0, -100, 0), "lock_hub_j2"), "J2 lock wheel": ((0, -130, 0), "lock_wheel"), "J2 lock solenoid": ((0, -118, 0), "lock solenoid"), "J2 lock pin": ((0, -118, 0), "6x16 lock pin"), "J2 input cap": ((0, -185, 0), "j2_input_cap"), "J2 brg": ((0, -215, 0), "608 bearing"), "J2 module": ((0, -245, 0), "4x M5x50")}, (-1.15, -0.75, 0.5))
    exploded("ex_elbow", "upper", {"upper_link": ((0, 0, 0), "upper_a + upper_b (optimised)"), "coupling 14": ((0, 70, 0), "14 mm flange coupling"), "EG17": ((0, 70, 0), "EG17-G50 gearbox"), "J3 input plate": ((0, 95, 0), "j3_input_plate"), "J3 motor": ((0, 45, 70), "J3 motor"), "J3 driver": ((0, 20, 70), "SERVO42D drive"), "J3 pulley": ((0, 118, 0), "2x 20T pulley"), "J3 belt": ((0, 142, 0), "belt 158-2MGT-9"),
        "J3 lock spring": ((0, 165, 0), "lock_spring (TPU)"), "J3 lock hub": ((0, 153, 0), "lock_hub_j3"), "J3 lock wheel": ((0, 180, 0), "lock_wheel"), "J3 lock solenoid": ((0, 170, 0), "lock solenoid"), "J3 lock pin": ((0, 172, 0), "6x16 lock pin"), "J3 input cap": ((0, 235, 0), "j3_input_cap"), "J3 brg": ((0, 265, 0), "625 bearing"), "J3 module": ((0, 290, 0), "4x M4x45"), "upper arm": ((0, 0, 0), None)}, (0.9, 1.1, 0.55))
    exploded("ex_fore", "fore", {"fore_link": ((0, 0, 0), "forearm (optimised)"), "coupling 8": ((0, 60, 0), "8 mm flange coupling"), "J4 motor": ((0, 0, 95), "J4 motor"), "J4 driver": ((0, 25, 95), "SERVO42D drive"), "pulley 16T J4": ((0, -55, 0), "16T pulley"), "belt J4": ((0, -85, 0), "belt 380-2MGT-9"), "brg_6806": ((0, -45, 0), "6806 bearing"), "brg_608_J4": ((0, 45, 0), "608 bearing"), "j4_pulley": ((0, -115, 0), "j4_pulley_128T"), "wrist_body": ((130, 0, 0), "wrist_body"), "M8x45": ((0, 80, 0), "M8x45 bolt")}, (0.7, -1.2, 0.55))
    exploded("ex_wrist", "wrist", {"wrist_body": ((0, 0, 0), "wrist_body"), "J5 motor": ((0, 0, 85), "J5 pancake motor"), "J5 driver": ((-35, 0, 85), "SERVO42D drive"), "pulley 16T J5": ((35, 0, 85), "16T pulley"), "roll_retainer": ((-75, 0, 0), "roll_retainer"), "brg_6805_12": ((55, 0, 0), "6805 bearing"), "outer_spacer": ((75, 0, 0), "outer_spacer"), "brg_6805_29": ((95, 0, 0), "6805 bearing (front)"), "wrist_retainer": ((115, 0, 0), "wrist_retainer"),
        "belt J5": ((140, 0, 0), "belt 200-2MGT-6"), "roll_hub": ((175, 0, 0), "roll_hub_80T"), "gripper_frame": ((245, 0, 0), "gripper_frame"), "DS3218": ((245, 0, -90), "DS3218 servo"), "pinion": ((290, 0, 0), "pinion"), "rod 1": ((245, -95, 0), "6 mm rods"), "rod -1": ((245, -95, 0), None), "jaw_a": ((320, 35, 0), "2x jaw"), "jaw_b": ((320, -35, 0), None)}, (0.65, -1.2, 0.5))

def cut_scene(items, name, lo, hi, view, size=(1500, 1100), zoom=1.25, up=(0, 0, 1)):
    B = mf.Manifold.cube(tuple(float(h - l) for l, h in zip(lo, hi))).translate(tuple(map(float, lo))); out = []
    for m, c in items:
        b = m.bounds
        if np.any(b[0] > hi) or np.any(b[1] < lo): continue
        r = man(m) ^ B
        if r.volume() > 1: out.append((tri(r), c))
    pl = scene(out, size=size, view=view, zoom=zoom, up=up); pl.enable_anti_aliasing("ssaa"); pl.screenshot(str(IMG / name)); pl.close(); trim(IMG / name)
def section():
    it = posed((0, 90, 0, 0, 0)); cut_scene(it, "sec_base.png", (-200, 0, -5), (200, 200, 262), (0.12, -1, 0.14))
    cut_scene(it, "sec_shoulder.png", (-200, -200, 100), (0, 200, 300), (1, 0.12, 0.14))
    it = posed((0, 0, 0, 0, 0)); H = P.H_SHOULDER; cut_scene(it, "sec_wrist.png", (P.L1 + 110, -120, H - 120), (P.L1 + 400, 200, H), (0.1, 0.12, 1), up=(0, 1, 0)); cut_scene(it, "sec_elbow.png", (P.L1 - 60, -80, H - 120), (P.L1 + 90, 200, H), (0.1, 0.1, 1), up=(1, 0, 0))

def topo():
    import links as LK
    for l, v, mg, src in (("turret", (1, 1.1, 0.6), 22, "turret_v2"), ("upper", (0.25, 1, 0.35), 11, "upper_v2"), ("fore", (0.5, -1, 0.55), 11, "fore_v2")):
        a, c = mesh(getattr(LK, "add_" + l)()), mesh(getattr(LK, "cut_" + l)()); raw = trimesh.load(A / f"topo/runs/{src}/part.stl"); b = a.bounds; e = raw.bounds; lo, hi = np.minimum(b[0], e[0]), np.maximum(b[1], e[1])
        env = tri(max((mf.Manifold.cube(tuple(map(float, hi - lo))).translate(tuple(map(float, lo))) - man(c)).decompose(), key=lambda k: k.volume())); it = tri(man(a) - man(c)); r = tri(man(raw).simplify(0.06)); m = trimesh.load(MERGED / f"{l}.stl"); col = COL[l]
        ims = []
        for k, (t, x) in enumerate((("1  Design space and fixed interfaces", [(env, "#c9ced6", 0.22), (it, col)]), ("2  What the tool returns", [(r, "#9aa5b4")]), ("3  Merged with exact bores and faces", [(m, col)]))):
            pl = scene(x, view=v, size=(1200, 900), zoom=1.0); pl.enable_anti_aliasing("ssaa"); ims.append((t, Image.fromarray(pl.screenshot(None)).convert("RGB"))); pl.close()
        B = [ImageChops.difference(i, Image.new("RGB", i.size, "white")).getbbox() for _, i in ims]; bb = (min(b[0] for b in B) - 14, min(b[1] for b in B) - 14, max(b[2] for b in B) + 14, max(b[3] for b in B) + 14); w, h = bb[2] - bb[0], bb[3] - bb[1]
        if w > 1.9 * h: W = Image.new("RGB", (w + 40, 3 * (h + 56)), "white"); at = [(20, k * (h + 56)) for k in range(3)]
        else: W = Image.new("RGB", (3 * w + 80, h + 70), "white"); at = [(20 + k * (w + 20), 0) for k in range(3)]
        d = ImageDraw.Draw(W)
        for (t, i), (x, y) in zip(ims, at): W.paste(i.crop(bb), (x, y + 50)); d.text((x + 4, y + 8), t, font=font(25, True), fill=INK)
        W.save(IMG / f"topo_{l}.png")
    S = [("turret", (1, 1.1, 0.6)), ("upper", (0.25, 1, 0.35)), ("fore", (0.5, -1, 0.55))]; pl = pv.Plotter(off_screen=True, shape=(2, 3), window_size=(2100, 1150), lighting="light kit", border=False)
    for k, (l, v) in enumerate(S):
        for r, (d, c) in enumerate(((A / f"topo/baseline/{l}.stl", "#9aa5b4"), (MERGED / f"{l}.stl", COL[l]))): pl.subplot(r, k); scene([(trimesh.load(d), c)], view=v, pl=pl, zoom=0.95 if l == "upper" else 1.15)
    pl.enable_anti_aliasing("ssaa"); pl.screenshot(str(IMG / "topo_compare.png")); pl.close()

def sheet_():
    import json; R = json.loads((A / "exports/print_parts.json").read_text()); N = {}
    col = dict(base="base", spindle="base", clamp="base", ring="base", j2="turret", j3="upper", lock="turret", j4="wrist", wrist="wrist", outer="wrist", roll="tool", gripper="tool", pinion="tool", jaw="tool", control="base", turret="turret", upper="upper", forearm="fore")
    for r in R:
        k = next((v for s, v in col.items() if r["name"].startswith(s)), None); c = COL["tpu"] if "TPU" in r["material"] else ("#e0b400" if r["name"].startswith("estop") else COL[k]); N[f"{r['name']}  x{r['qty']}"] = [(trimesh.load(A / f"exports/stl/{r['name']}.stl"), c)]
    ks = list(N); sheet({k: N[k] for k in ks[:15]}, IMG / "prints_a.png", cols=5, cell=(440, 380)); sheet({k: N[k] for k in ks[15:]}, IMG / "prints_b.png", cols=5, cell=(440, 380))

if __name__ == "__main__":
    w = sys.argv[1:] or ["hero", "explode", "section", "topo", "sheet_"]
    for n in w: globals()[n](); print("done", n, flush=True)
