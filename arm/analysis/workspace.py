"""Reachable workspace and joint ranges -> docs/img/p2_workspace.png. Every sampled pose passes the collision model."""
import sys; from pathlib import Path
A = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(A), str(A / "software"), str(A / "analysis")]
import numpy as np, matplotlib.pyplot as plt
import arm_params as P, plotstyle as S
from armlib import collision as K
from armlib.kinematics import fk, frames
lo, hi = np.radians(P.Q_MIN_DEG), np.radians(P.Q_MAX_DEG); rng = np.random.default_rng(1); N = 220000
q = rng.uniform(lo, hi, (N, 5)); q[:, 0] = 0; q[:, 4] = 0
free = np.array([K.is_free(x) for x in q]); c2, s2 = np.cos(q[:, 1]), np.sin(q[:, 1]); a = q[:, 1] + q[:, 2]; b = a + q[:, 3]
r = P.L1 * c2 + P.L2 * np.cos(a) + P.L3 * np.cos(b); z = P.H_SHOULDER + P.L1 * s2 + P.L2 * np.sin(a) + P.L3 * np.sin(b)
h = 20.0; ri, zi = np.floor((r + 650) / h).astype(int), np.floor((z + 50) / h).astype(int); nx, nz = int(1300 / h), int(950 / h)
cnt = np.zeros((nz, nx)); down = np.zeros((nz, nx)); ok = free & (ri >= 0) & (ri < nx) & (zi >= 0) & (zi < nz); np.add.at(cnt, (zi[ok], ri[ok]), 1)
pit = np.degrees((b + np.pi) % (2 * np.pi) - np.pi); lev = [np.zeros((nz, nx), bool) for _ in range(12)]
for k in range(12): m = ok & (pit >= -180 + 30 * k) & (pit < -150 + 30 * k); lev[k][zi[m], ri[m]] = True
dex = sum(l.astype(int) for l in lev); ext = [-650, 650, -50, 900]
fig, ax = plt.subplots(1, 2, figsize=(12.4, 5.6), gridspec_kw=dict(width_ratios=[1.55, 1]), layout="constrained")
from matplotlib.colors import ListedColormap, BoundaryNorm
cols = ["#dbe9fb", "#b3d1f5", "#7fb1ec", "#4b90df", "#2a78d6", "#1a56a0"]; D = np.where(dex > 0, dex, np.nan)
im = ax[0].imshow(D, origin="lower", extent=[-650, 650, -50, -50 + nz * h], cmap=ListedColormap(cols), norm=BoundaryNorm([0.5, 2.5, 4.5, 6.5, 8.5, 10.5, 12.5], 6), interpolation="nearest")
cb = fig.colorbar(im, ax=ax[0], shrink=0.72, ticks=[1.5, 3.5, 5.5, 7.5, 9.5, 11.5]); cb.ax.set_yticklabels([f"{30*k}-{30*(k+2)}°" if 0 else t for k, t in zip(range(6), ["60°", "120°", "180°", "240°", "300°", "360°"])]); cb.set_label("range of tool pitch angles reachable", fontsize=9); cb.outline.set_visible(False)
for deg, al in ((( 0, 35, -40, -30, 0), 1.0),):
    T = frames(np.radians(deg)); pts = np.array([[0, 0, 0], [0, 0, P.H_SHOULDER]] + [t[:3, 3] for t in T[2:4]] + [[fk(np.radians(deg)).x, 0, fk(np.radians(deg)).z]]); ax[0].plot(pts[:, 0], pts[:, 2], "-o", color=S.INK if hasattr(S, "INK") else "#1a1a19", lw=3, ms=6)
ax[0].axhline(0, color="#7a7a75", lw=1.2); ax[0].text(-640, 8, "bench", fontsize=8.5, color="#5d5d59"); ax[0].set(xlabel="forward / backward from the J1 axis (mm)", ylabel="height (mm)", title="Side view: where the tool point can go", xlim=(-650, 650), ylim=(-50, 880)); ax[0].set_aspect("equal")
nm = ["J1 base", "J2 shoulder", "J3 elbow", "J4 wrist pitch", "J5 wrist roll"]
for i, n in enumerate(nm):
    y = 4 - i; ax[1].barh(y, P.Q_MAX_DEG[i] - P.Q_MIN_DEG[i], left=P.Q_MIN_DEG[i], height=0.34, color="#2a78d6"); ax[1].text(P.Q_MIN_DEG[i] - 5, y, f"{P.Q_MIN_DEG[i]:.0f}°", ha="right", va="center", fontsize=9); ax[1].text(P.Q_MAX_DEG[i] + 5, y, f"{P.Q_MAX_DEG[i]:.0f}°", ha="left", va="center", fontsize=9)
    ax[1].plot(P.Q_PARK_DEG[i], y, "v", color="#eb6834", ms=8, label="parked" if i == 0 else None, zorder=4); ax[1].plot(P.HOME_DEG[i], y, "o", color="white", mec="#1a1a19", ms=6, label="home sensor" if i == 0 else None, zorder=5)
ax[1].set_yticks(range(5), nm[::-1]); ax[1].set(xlim=(-230, 230), title="Joint ranges", xlabel="degrees"); ax[1].legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2, frameon=False, fontsize=9); ax[1].grid(axis="y", visible=False)
fig.savefig(A / "docs/img/p2_workspace.png", dpi=150); rr = np.hypot(r, z - P.H_SHOULDER)[free]
print(f"free poses {free.mean():.1%}; reach {r[free].max():.0f} mm, height {z[free].max():.0f} mm; cells with >= 180 deg pitch range {np.mean(dex[dex > 0] >= 6):.0%}")
