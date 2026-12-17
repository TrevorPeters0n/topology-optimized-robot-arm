"""Phase 4 charts -> docs/img/p4_*.png"""
import json, re, sys
from pathlib import Path
A = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(A), str(A / "analysis")]
import numpy as np
from plotstyle import *
L = ["turret", "upper", "fore"]; N = dict(turret="Turret", upper="Upper arm", fore="Forearm"); C = dict(zip(L, S))
J = lambda p: json.loads((A / p).read_text())
F, B, W = J("analysis/fea_results.json"), J("topo/baseline/fea_baseline.json"), J("topo/sweep/results.json")
V1 = dict(turret=(0.175, 0.94, 1.60), upper=(0.260, 0.748, 7.15), fore=(0.125, 0.449, 4.80))          # round 1, same FE
CH = dict(upper=0.36, turret=0.36, fore=0.19)

# 1 sweep: energy in the payload-only case against mass
fig, ax = plt.subplots(1, 3, figsize=(11.5, 3.5))
for a, l in zip(ax, L):
    P = sorted((r["mass_g"], r["compliance"], r["vf"]) for r in W.values() if r["link"] == l and r["compliance"]); m, c, v = map(np.array, zip(*P)); k = int(np.argmin(abs(v - CH[l]))); c = c / c[k]
    a.plot(m, c, "-o", color=C[l], ms=7, mec="white"); a.plot(m[k], c[k], "o", ms=14, mfc="none", mec=INK, mew=1.6)
    far = c.max() > 4
    for i, (x, y, q) in enumerate(zip(m, c, v)): a.annotate(f"{q:.0%}", (x, y), (9, 6) if y < c.max() or i else (10, -3), textcoords="offset points", fontsize=8.5, color=INK2)
    a.set(title=N[l], xlabel="mass of the generated part [g]", ylim=(0, c.max() * 1.13), xlim=(m.min() - 25, m.max() + 45))
ax[0].set_ylabel("payload sag of the link\n(1 = chosen fraction)"); fig.tight_layout(); save(fig, "p4_vf_sweep.png")

# 2 mass against sag: first hand-drawn plates, round 1, round 2
fig, a = plt.subplots(figsize=(8.6, 4.3))
for l in L:
    b, f = B[l], F[l]; P = [(b["mass_kg"], b["tip_payload_mm"]), V1[l][:2], (f["mass_kg"], f["tip_payload_mm"])]; x, y = zip(*P); x = np.array(x) * 1e3
    a.plot(x, y, "-", color=C[l], lw=1.6, alpha=.6); a.plot(x[0], y[0], "s", color=C[l], ms=9, mec="white"); a.plot(x[1], y[1], "o", color="white", mec=C[l], mew=2, ms=8); a.plot(x[2], y[2], "o", color=C[l], ms=11, mec="white")
    a.annotate(N[l], (x[0], y[0]), (10, 4), textcoords="offset points", fontweight="bold"); a.annotate(f"{y[2]:.2f} mm", (x[2], y[2]), (9, 4), textcoords="offset points", fontsize=9, color=INK2)
for m, f, t in (("s", INK2, "hand-drawn plates (first pass)"), ("o", "white", "round 1: weighted over the motion loads"), ("o", INK2, "round 2: payload sag weighted 65 %")): a.plot([], [], m, color=f, mec=INK2, mew=1.6, ms=8, ls="", label=t)
a.set(xlabel="link mass [g]", ylabel="tip sag from the 1 kg payload [mm]", xlim=(90, 430), ylim=(0, 3.2), title="Each link, before and after optimisation"); a.legend(loc="upper right", fontsize=9); save(fig, "p4_compare.png")

# 3 safety factor in every load case
fig, a = plt.subplots(figsize=(9.2, 4.6)); rows = []
for l in L:
    for c in F[l]["cases"]: rows.append((l, c["name"], c["SF"]))
y = np.arange(len(rows))[::-1].astype(float)
for k, l in enumerate(L): y[[i for i, r in enumerate(rows) if r[0] == l]] -= 0.9 * k
for yy, (l, n, s) in zip(y, rows): a.plot([1, s], [yy, yy], color=C[l], lw=1.4, alpha=.45); a.plot(s, yy, "o", color=C[l], ms=8, mec="white"); a.text(s * 1.07, yy, f"{s:.1f}", va="center", fontsize=8.5, color=INK2)
a.set_yticks(y, [r[1] for r in rows], fontsize=8.5); a.set_xscale("log"); a.set_xlim(1, 90); a.set_xticks([1, 2, 5, 10, 20, 50], ["1", "2", "5", "10", "20", "50"]); a.minorticks_off(); a.grid(axis="y", visible=False); ref(a, 2, "required: 2", axis="x")
for l in L: a.text(88, np.mean([yy for yy, r in zip(y, rows) if r[0] == l]), N[l], ha="right", va="center", fontweight="bold", color=INK)
a.set(xlabel="safety factor, worst of in-plane (33 MPa) and across-layer (24 MPa) strength", title="Safety factor of the final links"); save(fig, "p4_sf.png")

# 4 convergence
fig, ax = plt.subplots(1, 3, figsize=(11.5, 3.1))
for a, l in zip(ax, L):
    t = (A / f"topo/runs/{l}_v2/log.txt").read_text(encoding="utf8", errors="ignore"); P = [[], []]; st = -1
    for ln in t.splitlines():
        if "objective" in ln and ln.lstrip().startswith("iter") or re.match(r"\s*iter\s+obj", ln): st += 1
        m = re.match(r"\s+(\d+)\s+([\d.]+e[+-]\d+)\s+0\.\d+\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+\d+", ln)
        if m and 0 <= st < 2: P[st].append(float(m.group(2)))
    n = len(P[0]); a.plot(range(1, n + 1), P[0], color=C[l]); a.plot(range(n + 1, n + len(P[1]) + 1), P[1], color=C[l], ls=(0, (4, 2)))
    a.axvline(n + .5, color=INK2, lw=1, ls=":"); a.set(title=N[l], xlabel="iteration", ylim=(0, max(P[0] + P[1]) * 1.1)); a.text(n + 1.5, 0.03 * max(P[0]), "fine\ngrid", fontsize=8.5, color=INK2, va="bottom"); print(l, n, len(P[1]), P[0][0], (P[1] or P[0])[-1])
ax[0].set_ylabel("weighted compliance [N·mm]"); fig.tight_layout(); save(fig, "p4_convergence.png")
