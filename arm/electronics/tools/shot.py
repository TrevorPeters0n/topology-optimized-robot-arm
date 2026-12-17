"""HTML or SVG page -> PNG with headless Edge (own temporary profile, so a running Edge does not interfere)."""
import re, subprocess, tempfile, time
from pathlib import Path
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

def page_png(html, out, w, h, scale=1.4):
    out = Path(out).resolve(); out.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        p = Path(d) / "page.html"; p.write_text(html, encoding="utf8")
        subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", f"--user-data-dir={d}/prof", f"--force-device-scale-factor={scale}",
                        f"--window-size={w},{h}", "--virtual-time-budget=3000", f"--screenshot={out}", p.as_uri()], capture_output=True, timeout=90)
        for _ in range(50):
            if out.exists() and out.stat().st_size: return out
            time.sleep(0.2)
    raise RuntimeError(f"no screenshot for {out.name}")

def svg_png(svg, scale=1.4):
    svg = Path(svg); t = svg.read_text(encoding="utf8"); m = re.search(r'width="([\d.]+)(pt)?"\s+height="([\d.]+)(pt)?"', t); k = 4 / 3 if m[2] else 1
    w, h = int(float(m[1]) * k) + 2, int(float(m[3]) * k) + 2
    return page_png(f"<!doctype html><meta charset=utf8><style>body{{margin:0;background:#fff}}svg{{display:block}}</style>{t[t.index('<svg'):]}", svg.with_suffix(".png"), w, h, scale)
