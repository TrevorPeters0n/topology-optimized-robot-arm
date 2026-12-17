"""One look for every figure in the project (validated colour-blind-safe order)."""
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path
IMG = Path(__file__).resolve().parents[1] / "docs" / "img"
S = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID = "#191919", "#666666", "#e4e4e4"
GOOD, WARN, CRIT = "#0aac23", "#fbb315", "#dc3c3d"
BLUES = mpl.colors.LinearSegmentedColormap.from_list("seqblue", ["#eef5fe", "#b6d5f8", "#6aabf1", "#257de0", "#0e3d7e"])
DIVERGE = mpl.colors.LinearSegmentedColormap.from_list("div", ["#257de0", "#9dc8f7", "#efefef", "#f5a3a3", "#dc3c3d"])
mpl.rcParams.update({
    "font.family": "Segoe UI", "font.size": 10, "axes.edgecolor": "#bbbbbb", "axes.labelcolor": INK2,
    "text.color": INK, "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left", "lines.linewidth": 2,
    "lines.solid_capstyle": "round", "figure.dpi": 110, "savefig.dpi": 170, "savefig.bbox": "tight",
    "legend.frameon": False, "figure.facecolor": "white"})
def ref(ax, y, text, axis="y", ha="right", **k):
    """Dashed reference line with its name and number."""
    if axis == "y":
        ax.axhline(y, color=INK2, lw=1.5, ls=(0, (6, 4)), zorder=2)
        ax.text(1.0 if ha == "right" else 0.0, y, text, transform=ax.get_yaxis_transform(), ha=ha, va="bottom", color=INK2, fontsize=9, **k)
    else:
        ax.axvline(y, color=INK2, lw=1.5, ls=(0, (6, 4)), zorder=2)
        ax.text(y, 1.0, " " + text, transform=ax.get_xaxis_transform(), ha="left", va="top", color=INK2, fontsize=9, **k)
def save(fig, name):
    IMG.mkdir(parents=True, exist_ok=True)
    fig.savefig(IMG / name); plt.close(fig); return IMG / name
