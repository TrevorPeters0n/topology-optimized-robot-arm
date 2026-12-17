"""Shared CAD helpers. Geometry is built in each link's own frame (see arm_params.py)."""
from __future__ import annotations
import math, sys
from pathlib import Path
A = Path(__file__).resolve().parents[1]
sys.path[:0] = [p for p in (str(A), str(A / "cad")) if p not in sys.path]
import arm_params as P
from build123d import *

def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)

def cyl(d, a, b, at=(0, 0), axis="y"):
    """Cylinder of diameter d from a to b along an axis; `at` = the two other coordinates
    (x: (y, z); y: (x, z); z: (x, y))."""
    L, m = abs(b - a), (a + b) / 2
    c = Cylinder(d / 2, L)
    if axis == "z": return Pos(at[0], at[1], m) * c
    if axis == "y": return Pos(at[0], m, at[1]) * Rot(X=90) * c
    return Pos(m, at[0], at[1]) * Rot(Y=90) * c

def ring(D, d, a, b, at=(0, 0), axis="y"):
    return cyl(D, a, b, at, axis) - cyl(d, min(a, b) - 1, max(a, b) + 1, at, axis)

def polar(r, n, a0=0.0, centre=(0, 0)):
    return [(centre[0] + r * math.cos(math.radians(a0 + 360 * k / n)),
             centre[1] + r * math.sin(math.radians(a0 + 360 * k / n))) for k in range(n)]

def square(s, centre=(0, 0), rot=0.0):
    c, sn = math.cos(math.radians(rot)), math.sin(math.radians(rot)); h = s / 2
    return [(centre[0] + c * x - sn * y, centre[1] + sn * x + c * y) for x, y in ((h, h), (-h, h), (-h, -h), (h, -h))]

def fuse(parts):
    parts = [p for p in parts if p is not None]
    out = parts[0]
    for p in parts[1:]: out = out + p
    return out

def holes(d, pts, a, b, axis="y"):
    """Fused cutter for many parallel holes."""
    return fuse([cyl(d, a, b, p, axis) for p in pts])

# ---- GT2 groove polygon (2 mm pitch), as used by the common open parametric pulley
_G = [(0.747183, -0.5), (0.747183, 0), (0.647876, 0.037218), (0.598311, 0.130528), (0.578556, 0.238423),
      (0.547158, 0.343077), (0.504649, 0.443762), (0.451556, 0.53975), (0.358229, 0.636924), (0.2484, 0.707276),
      (0.127259, 0.750044), (0, 0.76447)]
GROOVE = _G + [(-x, y) for x, y in reversed(_G[:-1])]

def gt2_outline(teeth, extra=0.05):
    """Toothed outline as points (printed pulleys get +extra groove half-width)."""
    R = teeth * 2 / math.pi / 2 - 0.254; pts = []
    for k in range(teeth):
        a = 2 * math.pi * k / teeth
        for x, y in GROOVE[1:-1][::-1]:
            t = x + (math.copysign(extra, x) if x else 0)
            base = math.sqrt(max(R * R - t * t, 0)) - y
            pts.append((base * math.cos(a) - t * math.sin(a), base * math.sin(a) + t * math.cos(a)))
    return pts

def gt2_pulley(teeth, width, flange=1.2, flange_h=1.5, bottom=True, top=True):
    """Toothed rim along +Z from 0: [flange] + belt zone + [flange]; returns (solid, height)."""
    pts = gt2_outline(teeth); R = teeth / math.pi - 0.254; z = 0; parts = []
    if bottom: parts.append(Pos(0, 0, flange / 2) * Cylinder(R + flange_h, flange)); z = flange
    parts.append(Pos(0, 0, z) * extrude(make_face(Polyline(*pts, close=True)), amount=width)); z += width
    if top: parts.append(Pos(0, 0, z + flange / 2) * Cylinder(R + flange_h, flange)); z += flange
    return fuse(parts), z

def mesh(part, tol=0.06, ang=0.25):
    """Tessellate a build123d shape to a trimesh."""
    import numpy as np, trimesh
    v, f = part.tessellate(tol, ang)
    m = trimesh.Trimesh(np.array([(p.X, p.Y, p.Z) for p in v]), np.array(f), process=True)
    m.merge_vertices(); return m
