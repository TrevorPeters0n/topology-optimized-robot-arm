"""Minimal URDF reader: link visuals and forward kinematics for display (mm)."""
from __future__ import annotations
import math
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np


def _vec(s, d=(0, 0, 0)): return np.array([float(x) for x in s.split()]) if s else np.array(d, float)


def axis_angle(a, th):
    x, y, z = a / np.linalg.norm(a); c, s, t = math.cos(th), math.sin(th), 1 - math.cos(th)
    return np.array([[t*x*x + c, t*x*y - s*z, t*x*z + s*y], [t*x*y + s*z, t*y*y + c, t*y*z - s*x], [t*x*z - s*y, t*y*z + s*x, t*z*z + c]])


class UrdfModel:
    def __init__(self, path):
        self.path = Path(path); r = ET.parse(path).getroot()
        self.colours = {m.get("name"): tuple(_vec(m.find("color").get("rgba"))[:3]) for m in r.findall("material")}
        self.visuals = {l.get("name"): [(self.path.parent / v.find("geometry/mesh").get("filename"), _vec(v.find("geometry/mesh").get("scale"), (1, 1, 1)) * 1000, self.colours[v.find("material").get("name")])
                                        for v in l.findall("visual")] for l in r.findall("link")}
        self.mass = {l.get("name"): float(l.find("inertial/mass").get("value")) for l in r.findall("link") if l.find("inertial") is not None}
        self.joints = []
        for j in r.findall("joint"):
            o, ax, lim, mi = j.find("origin"), j.find("axis"), j.find("limit"), j.find("mimic")
            self.joints.append(dict(name=j.get("name"), type=j.get("type"), parent=j.find("parent").get("link"), child=j.find("child").get("link"),
                                    origin=_vec(o.get("xyz")) * 1000 if o is not None else np.zeros(3), axis=_vec(ax.get("xyz")) if ax is not None else np.array([1.0, 0, 0]),
                                    limit=(float(lim.get("lower")), float(lim.get("upper"))) if lim is not None else None, mimic=mi.get("joint") if mi is not None else None))
        self.actuated = [j["name"] for j in self.joints if j["type"] == "revolute"]

    def transforms(self, q, jaw_mm=0.0):
        """Link name -> 4x4 world transform (mm). q: the five joint angles in rad."""
        T = {"base": np.eye(4)}; val = dict(zip(self.actuated, q))
        for j in self.joints:
            M = np.eye(4); M[:3, 3] = j["origin"]
            if j["type"] == "revolute": M[:3, :3] = axis_angle(j["axis"], val[j["name"]])
            elif j["type"] == "prismatic": M[:3, 3] = j["origin"] + j["axis"] * jaw_mm
            T[j["child"]] = T[j["parent"]] @ M
        return T
