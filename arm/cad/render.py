"""Off-screen rendering of meshes with pyvista (soft light, feature edges, transparent-free white)."""
from common import *
import numpy as np, pyvista as pv
pv.OFF_SCREEN = True
INK = "#1a1a19"
COL = dict(base="#5a6472", turret="#2a78d6", upper="#eb6834", fore="#1baf7a", wrist="#8a5cc9", tool="#eda100",
           metal="#b9bfc7", motor="#33373d", driver="#1f6f54", belt="#26282b", gearbox="#8d949d", brass="#c9a24a", tpu="#3c3f45")

def to_pv(m):
    import trimesh
    if isinstance(m, trimesh.Trimesh):
        return pv.PolyData(np.asarray(m.vertices), np.hstack([np.full((len(m.faces), 1), 3), m.faces]).ravel())
    return to_pv(mesh(m, 0.08, 0.2))

def scene(items, size=(1400, 1000), view=(1, -1.2, 0.7), up=(0, 0, 1), zoom=1.0, focal=None, shape=None, edges=True, pl=None, title=None, ortho=True):
    """items: list of (mesh or part, colour, opacity)."""
    own = pl is None
    if own: pl = pv.Plotter(off_screen=True, window_size=size, lighting="light kit")
    pl.set_background("white")
    for it in items:
        m, c, o = (list(it) + [1.0])[:3]; g = to_pv(m) if not isinstance(m, pv.PolyData) else m
        pl.add_mesh(g, color=c, opacity=o, smooth_shading=True, split_sharp_edges=True, feature_angle=32, specular=0.12, ambient=0.22, diffuse=0.8)
        if edges and o > 0.5:
            e = g.extract_feature_edges(feature_angle=32, boundary_edges=False, manifold_edges=False, non_manifold_edges=False)
            if e.n_points: pl.add_mesh(e, color=INK, line_width=1.1, opacity=0.55)
    pl.view_vector(view, up)
    if ortho: pl.enable_parallel_projection()
    pl.reset_camera()
    if focal is not None: pl.camera.focal_point = focal
    pl.camera.zoom(zoom)
    if title: pl.add_text(title, font_size=9, color=INK, position="upper_left")
    return pl

def sheet(named, path, cols=4, cell=(480, 420), view=(1, -1.2, 0.7)):
    """Contact sheet: {title: [(part, colour[, opacity]), ...] or (.., view)}."""
    n = len(named); rows = -(-n // cols)
    pl = pv.Plotter(off_screen=True, shape=(rows, cols), window_size=(cols * cell[0], rows * cell[1]), lighting="light kit", border=False)
    for k, (t, items) in enumerate(named.items()):
        pl.subplot(k // cols, k % cols); v = view
        if isinstance(items, tuple): items, v = items
        scene(items, view=v, pl=pl, title=t, zoom=1.15)
    pl.screenshot(str(path)); pl.close()
