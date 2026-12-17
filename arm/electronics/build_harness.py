"""WireViz sheets -> SVG, PNG and wire list. Uses the installed Graphviz if there is one, else tools/render_dot.mjs (run `npm install` in tools once)."""
import csv, shutil, subprocess, sys
from pathlib import Path
from wireviz import wireviz
H = Path(__file__).resolve().parent; OUT = H / "out"; OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(H / "tools")); from shot import svg_png

def build(y):
    h = wireviz.parse(y, return_types=("harness",), output_formats=()); gv = OUT / f"{y.stem}.gv"; svg = gv.with_suffix(".svg"); gv.write_text(h.graph.source, encoding="utf8")
    cmd = ["dot", "-Tsvg", str(gv), "-o", str(svg)] if shutil.which("dot") else ["node", str(H / "tools/render_dot.mjs"), str(gv), str(svg)]
    subprocess.run(cmd, check=True); gv.unlink(); svg_png(svg)
    BOM = h.bom(); csv.writer((OUT / f"{y.stem}_bom.csv").open("w", newline="", encoding="utf8")).writerows([list(BOM[0])] + [[str(v) for v in b.values()] for b in BOM])
    rows = []
    for c in h.cables.values():
        for k in c.connections: rows.append((c.name, f"{c.gauge} {c.gauge_unit}", c.colors[k.via_port - 1] if isinstance(k.via_port, int) and k.via_port <= len(c.colors) else "shield", f"{c.length} m", f"{k.from_name}:{k.from_pin}" if k.from_name else "", f"{k.to_name}:{k.to_pin}" if k.to_name else ""))
    def lab(s):
        if ":" not in s: return s
        n, p = s.split(":", 1); cn = h.connectors[n]
        try: return f"{n}.{cn.pinlabels[cn.pins.index(int(p) if p.isdigit() else p)]}"
        except Exception: return s
    return [(a, b, c, d, lab(e), lab(f)) for a, b, c, d, e, f in rows]

if __name__ == "__main__":
    rows = []
    for y in sorted(H.glob("harness_*.yaml")): r = build(y); rows += r; print(y.name, len(r), "wires")
    seen = set(); rows = [r for r in rows if not (r in seen or seen.add(r))]
    csv.writer((OUT / "wire_list.csv").open("w", newline="", encoding="utf8")).writerows([("cable", "gauge", "colour", "length", "from", "to")] + rows); print(len(rows), "wires in wire_list.csv")
