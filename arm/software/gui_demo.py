"""Scripted GUI run in simulation: enable, home, joint move, straight line, record, play, E-stop.
Used for the screenshots in the report and as an end-to-end check (exits with an error if a step fails)."""
from __future__ import annotations
import math, sys, time
from pathlib import Path
import numpy as np
from PySide6 import QtCore
from PIL import Image
import io


def grab(w, path):
    """Window picture with the 3D view pasted in (Qt cannot grab the OpenGL surface itself)."""
    w.tick(); pm = w.grab(); buf = QtCore.QBuffer(); buf.open(QtCore.QIODevice.WriteOnly); pm.save(buf, "PNG"); im = Image.open(io.BytesIO(bytes(buf.data()))).convert("RGB")
    v = Image.fromarray(w.view.screenshot(return_img=True)[:, :, :3]); r = pm.devicePixelRatio(); o = w.view.mapTo(w, QtCore.QPoint(0, 0))
    im.paste(v.resize((int(w.view.width() * r), int(w.view.height() * r))), (int(o.x() * r), int(o.y() * r))); im.save(path)


def run(app, w, out: Path):
    out.mkdir(parents=True, exist_ok=True); c = w.c; D = np.radians
    from armlib.kinematics import Pose
    pts = [(D([25, 62, -78, -40, 0]), 40), (D([25, 42, -82, -50, 0]), 12), (D([-35, 62, -78, -40, 60]), 12)]
    steps = [("enable", lambda: w.toggle_enable(), None), ("home", lambda: w.go(c.home_all), "gui_home.png")]
    for i, (q, g) in enumerate(pts): steps += [(f"move {i}", lambda q=q: w.go(c.move_joints, q, 1.0), None), (f"grip {i}", lambda g=g: w.go(lambda: (w.b.gripper(g), time.sleep(0.8))), None), (f"record {i}", w.record, None)]
    def line():
        p = c.pose(); w.read_pose(); w.sp["Y"][0].setValue(p.y + 120); w.sp["Z"][0].setValue(p.z - 60); w.move_line()
    steps += [("straight line", line, "gui_line.png"), ("record line", lambda: (w.kind.setCurrentIndex(1), w.record()), None), ("play", w.play, "gui_play.png"),
              ("blocked", lambda: w.go(c.move_joints, D([0, -10, -60, 0, 0]), 1.0), "gui_blocked.png"), ("estop", w.estop, "gui_estop.png")]
    it = iter(steps); cur = [None]; wait = [0]
    def step():
        if c.busy:
            if cur[0] and cur[0][0] == "play" and wait[0] == 45: grab(w, out / cur[0][2]); print("saved", cur[0][2])
            wait[0] += 1; return
        if cur[0]:
            n, _, f = cur[0]; w.tick(); m = c.message
            if n not in ("blocked", "estop") and m not in ("done", "ready"): print("FAILED", n, m); app.exit(1); return
            if n == "blocked" and "blocked" not in m: print("FAILED", n, m); app.exit(1); return
            if f and n != "play": grab(w, out / f); print("saved", f)
            print("ok", n, "|", w.msg.text())
        wait[0] = 0
        try: cur[0] = next(it)
        except StopIteration: print("demo complete"); w.close(); app.exit(0); return
        cur[0][1]()
    t = QtCore.QTimer(w); t.timeout.connect(step); t.start(120); w._demo = t
