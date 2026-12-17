"""Desktop GUI of the 5-DOF arm: 3D view, jogging, Cartesian moves, teach/record/playback, homing, E-stop.

    python gui.py                      simulation, no hardware needed
    python gui.py --backend emulated   real CAN code against emulated drives
    python gui.py --backend can        hardware through a candleLight USB-CAN adapter
    python gui.py --backend can --interface slcan --channel COM5
"""
from __future__ import annotations
import argparse, math, sys, time
from pathlib import Path
import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets as W
import pyvista as pv
from pyvistaqt import QtInteractor
sys.path.insert(0, str(Path(__file__).resolve().parent))
from armlib import collision, compliance, hw
import arm_params as P
from armlib.dynamics import rnea, link_model
from armlib.kinematics import Pose, fk, ik, IKError, QMIN, QMAX
from armlib.motion import MotionError
from armlib.robot import ArmController
from armlib.urdf_model import UrdfModel

URDF = P.ROOT / "urdf/robot_arm.urdf"; FROZEN = getattr(sys, "frozen", False)          # FROZEN: running as the packaged desktop app
ICON = (P.ROOT if FROZEN else Path(__file__).parent) / "app/robot_arm.ico"
INK, INK2, LINE, ACC, BG, CARD = "#1c2430", "#5b6675", "#d9dee6", "#2a78d6", "#f3f5f8", "#ffffff"
GOOD, WARN, CRIT = "#1b8a5a", "#b26a00", "#c62828"
STYLE = f"""
QWidget {{ font-family: 'Segoe UI'; font-size: 13px; color: {INK}; }}
QMainWindow, QScrollArea, #panel {{ background: {BG}; border: none; }}
QFrame[card="true"] {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 8px; }}
QLabel[head="true"] {{ font-size: 13px; font-weight: 600; }}
QLabel[dim="true"] {{ color: {INK2}; font-size: 12px; }}
QLabel[num="true"] {{ font-family: 'Cascadia Mono', Consolas; }}
QPushButton {{ background: {CARD}; border: 1px solid #c3cad4; border-radius: 5px; padding: 5px 10px; min-height: 18px; }}
QPushButton:hover {{ border-color: {ACC}; }} QPushButton:pressed {{ background: #e6effb; }}
QPushButton:disabled {{ color: #9aa4b1; background: #f4f6f8; border-color: {LINE}; }}
QPushButton:focus {{ border: 2px solid {ACC}; padding: 4px 9px; }}
QPushButton#primary {{ background: {ACC}; color: white; border-color: {ACC}; font-weight: 600; }} QPushButton#primary:disabled {{ background: #a9c6ea; border-color: #a9c6ea; }}
QPushButton#estop {{ background: {CRIT}; color: white; font-weight: 700; font-size: 16px; border-radius: 8px; min-height: 40px; border: none; }} QPushButton#estop:pressed {{ background: #8e1b1b; }}
QDoubleSpinBox, QComboBox, QListWidget {{ background: white; border: 1px solid #c3cad4; border-radius: 4px; padding: 3px; }}
QSlider::groove:horizontal {{ height: 4px; background: #cfd6df; border-radius: 2px; }} QSlider::sub-page:horizontal {{ background: {ACC}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 14px; height: 14px; margin: -6px 0; border-radius: 7px; background: white; border: 2px solid {ACC}; }}
QSlider::handle:horizontal:disabled {{ border-color: #a9b3c0; }}
"""


def program_dir():
    """Where the save and load dialogs open: the project, or Documents in the packaged app (a rebuild replaces the app folder)."""
    d = Path(QtCore.QStandardPaths.writableLocation(QtCore.QStandardPaths.DocumentsLocation)) / "Robot Arm programs" if FROZEN else Path(__file__).parent / "programs"
    d.mkdir(parents=True, exist_ok=True); return str(d)


def label(text, **props):
    l = W.QLabel(text)
    for k, v in props.items(): l.setProperty(k, v)
    return l


class Card(W.QFrame):
    def __init__(self, title, note=""):
        super().__init__(); self.setProperty("card", True); self.v = W.QVBoxLayout(self); self.v.setContentsMargins(12, 9, 12, 11); self.v.setSpacing(6)
        h = W.QHBoxLayout(); h.addWidget(label(title, head=True)); h.addStretch(); self.note = label(note, dim=True); h.addWidget(self.note); self.v.addLayout(h)


class Main(W.QMainWindow):
    def __init__(self, backend, args):
        super().__init__(); self.b = backend; self.c = ArmController(backend); self.links = link_model(0.2)
        self.setWindowTitle(f"Robot arm: {backend.name}"); self.resize(1480, 940); self.setStyleSheet(STYLE)
        self.model = UrdfModel(URDF); self.trace = []; self.goal_q = None; self.last_fail = None
        split = W.QSplitter(); self.setCentralWidget(split)
        self.view = QtInteractor(split, auto_update=False); split.addWidget(self.view)
        sc = W.QScrollArea(); sc.setWidgetResizable(True); sc.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff); sc.setMinimumWidth(452); split.addWidget(sc); split.setStretchFactor(0, 1)
        panel = W.QWidget(objectName="panel"); sc.setWidget(panel); self.col = W.QVBoxLayout(panel); self.col.setSpacing(9); self.col.setContentsMargins(10, 10, 10, 10)
        self._scene(); self._status_card(); self._joint_card(); self._cart_card(); self._program_card(); self.col.addStretch()
        self.say("Enable the motors, then home the arm." if not backend.is_simulation else "Simulation is running. Enable the motors to start.")
        self.timer = QtCore.QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(33)

    # ------------------------------------------------------------------ 3D view
    def _scene(self):
        v = self.view; v.set_background("#eef1f5"); self.actors = {}
        for link, vis in self.model.visuals.items():
            for f, s, c in vis:
                m = pv.read(f); m.points = m.points * (s[0]); a = v.add_mesh(m, color=c, smooth_shading=True, split_sharp_edges=True, feature_angle=35, specular=0.15, ambient=0.2, diffuse=0.8, reset_camera=False, render=False)
                self.actors.setdefault(link, []).append(a)
        g = pv.Plane(center=(150, 0, -0.5), direction=(0, 0, 1), i_size=1700, j_size=1500, i_resolution=17, j_resolution=15); v.add_mesh(g, color="#f7f9fb", show_edges=True, edge_color="#d5dbe3", lighting=False, reset_camera=False)
        self.tr = pv.PolyData(np.zeros((2, 3))); self.tr_actor = v.add_mesh(self.tr, color=ACC, line_width=3, reset_camera=False); self.goal = v.add_mesh(pv.Sphere(radius=7), color="#eda100", reset_camera=False); self.goal.SetVisibility(False)
        for p, d, c in (((0, 0, 0), (1, 0, 0), "#c62828"), ((0, 0, 0), (0, 1, 0), "#1b8a5a"), ((0, 0, 0), (0, 0, 1), ACC)):
            v.add_mesh(pv.Arrow(start=np.array([-330, -330, 0.0]), direction=d, scale=90, shaft_radius=0.025, tip_radius=0.07), color=c, reset_camera=False)
        v.camera_position = [(1080, -1160, 820), (190, 10, 230), (0, 0, 1)]

    def _pose_view(self, s):
        T = self.model.transforms(s.q, max(0.0, s.gripper_mm / 2 - 1))
        for link, acts in self.actors.items():
            M = pv.vtkmatrix_from_array(T[link])
            for a in acts: a.SetUserMatrix(M)
        p = T["tool0"][:3, 3]
        if not self.trace or np.linalg.norm(p - self.trace[-1]) > 1.5:
            self.trace = (self.trace + [p.copy()])[-900:]
            if len(self.trace) > 1: self.tr.copy_from(pv.lines_from_points(np.array(self.trace)))

    # ------------------------------------------------------------------ cards
    def _status_card(self):
        c = Card("Arm"); self.col.addWidget(c); self.mode = c.note; self.mode.setText(self.b.name)
        self.bt_stop = W.QPushButton("E-STOP   (Space)", objectName="estop"); self.bt_stop.clicked.connect(self.estop); c.v.addWidget(self.bt_stop)
        QtGui.QShortcut(QtGui.QKeySequence("Space"), self, activated=self.estop, context=QtCore.Qt.ApplicationShortcut)
        g = W.QHBoxLayout(); c.v.addLayout(g); self.bt_en = W.QPushButton("Enable motors", objectName="primary"); self.bt_home = W.QPushButton("Home"); self.bt_park = W.QPushButton("Park"); self.bt_halt = W.QPushButton("Stop"); self.bt_reset = W.QPushButton("Reset")
        for b, f in ((self.bt_en, self.toggle_enable), (self.bt_home, lambda: self.go(self.c.home_all)), (self.bt_park, lambda: self.go(self.c.park)), (self.bt_halt, self.c.stop), (self.bt_reset, self.reset)): b.clicked.connect(f); g.addWidget(b)
        self.flags = label("", dim=True); c.v.addWidget(self.flags); self.msg = label(""); self.msg.setWordWrap(True); self.msg.setMinimumHeight(34); c.v.addWidget(self.msg)

    def _joint_card(self):
        c = Card("Joints", "now     target       torque"); self.col.addWidget(c); self.sl, self.now, self.tgt, self.tq = [], [], [], []; names = ["J1 base", "J2 shoulder", "J3 elbow", "J4 wrist", "J5 roll"]
        g = W.QGridLayout(); g.setVerticalSpacing(5); g.setHorizontalSpacing(6); c.v.addLayout(g)
        for i in range(5):
            g.addWidget(label(names[i]), i, 0)
            for k, d in ((1, -1), (3, 1)):
                b = W.QPushButton("-" if d < 0 else "+"); b.setFixedWidth(28); b.setToolTip(f"Jog {names[i]} by {d * 5:+d} deg"); b.clicked.connect(lambda _, i=i, d=d: self.jog(i, d * 5)); g.addWidget(b, i, k)
            s = W.QSlider(QtCore.Qt.Horizontal); s.setRange(int(P.Q_MIN_DEG[i] * 10), int(P.Q_MAX_DEG[i] * 10)); s.setMinimumWidth(96); s.valueChanged.connect(self._slider_moved); g.addWidget(s, i, 2); self.sl.append(s)
            for k, lst, w in ((4, self.now, 50), (5, self.tgt, 50), (6, self.tq, 66)): l = label("0", num=True); l.setFixedWidth(w); l.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter); g.addWidget(l, i, k); lst.append(l)
        h = W.QHBoxLayout(); c.v.addLayout(h); h.addWidget(label("Speed")); self.speed = W.QSlider(QtCore.Qt.Horizontal); self.speed.setRange(5, 100); self.speed.setValue(60); h.addWidget(self.speed); self.speed_l = label("60 %", num=True); h.addWidget(self.speed_l); self.speed.valueChanged.connect(lambda v: self.speed_l.setText(f"{v} %"))
        b = W.QPushButton("Move to sliders"); b.clicked.connect(lambda: self.go(self.c.move_joints, np.radians([s.value() / 10 for s in self.sl]), self.speed.value() / 100)); h.addWidget(b); self.bt_mj = b

    def _cart_card(self):
        c = Card("Tool point", "X forward, Z up"); self.col.addWidget(c); g = W.QGridLayout(); g.setHorizontalSpacing(6); c.v.addLayout(g); self.sp = {}
        for i, (n, u, lo, hi, st) in enumerate((("X", " mm", -610, 610, 10), ("Y", " mm", -610, 610, 10), ("Z", " mm", -100, 820, 10), ("Pitch", " °", -180, 180, 5), ("Roll", " °", -180, 180, 5))):
            g.addWidget(label(n), i, 0); now = label("", num=True); now.setFixedWidth(72); now.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter); g.addWidget(now, i, 1)
            for k, d in ((2, -1), (4, 1)):
                b = W.QPushButton("-" if d < 0 else "+"); b.setFixedWidth(28); b.clicked.connect(lambda _, n=n, d=d: self.jog_tool(n, d)); g.addWidget(b, i, k)
            s = W.QDoubleSpinBox(); s.setRange(lo, hi); s.setSuffix(u); s.setDecimals(1); s.setSingleStep(st); s.setButtonSymbols(W.QAbstractSpinBox.NoButtons); g.addWidget(s, i, 3); self.sp[n] = (s, now)
        h = W.QHBoxLayout(); c.v.addLayout(h); h.addWidget(label("Jog step")); self.step = W.QComboBox(); self.step.addItems(["1", "5", "10", "25", "50"]); self.step.setCurrentText("10"); h.addWidget(self.step); h.addStretch()
        for t, f in (("Read current", self.read_pose), ("Move", self.move_free), ("Move straight", self.move_line)): b = W.QPushButton(t); b.clicked.connect(f); h.addWidget(b)
        h = W.QHBoxLayout(); c.v.addLayout(h); h.addWidget(label("Gripper")); self.grip = W.QSlider(QtCore.Qt.Horizontal); self.grip.setRange(0, 400); self.grip.setValue(400); self.grip.sliderReleased.connect(lambda: self.b.gripper(self.grip.value() / 10)); h.addWidget(self.grip); self.grip_l = label("", num=True); h.addWidget(self.grip_l)
        h = W.QHBoxLayout(); c.v.addLayout(h); self.comp = W.QCheckBox("Correct for sag"); self.comp.setToolTip("Aim higher by the predicted gravity deflection. Measure the stiffness first on the real arm."); self.comp.toggled.connect(lambda v: setattr(self.c, "compensate", v)); h.addWidget(self.comp); h.addStretch(); self.sag_l = label("", dim=True); h.addWidget(self.sag_l)

    def _program_card(self):
        c = Card("Program"); self.col.addWidget(c); self.list = W.QListWidget(); self.list.setFixedHeight(118); c.v.addWidget(self.list); self.list.itemDoubleClicked.connect(self.goto_wp)
        h = W.QHBoxLayout(); c.v.addLayout(h); self.kind = W.QComboBox(); self.kind.addItems(["joint move", "straight line"]); h.addWidget(self.kind)
        for t, f in (("Record", self.record), ("Delete", self.delete)): b = W.QPushButton(t); b.clicked.connect(f); h.addWidget(b)
        h.addStretch(); self.loop = W.QCheckBox("Loop"); h.addWidget(self.loop); h = W.QHBoxLayout(); c.v.addLayout(h); self.bt_play = W.QPushButton("Play", objectName="primary"); self.bt_play.clicked.connect(self.play); h.addWidget(self.bt_play)
        for t, f in (("Save...", self.save), ("Load...", self.load)): b = W.QPushButton(t); b.clicked.connect(f); h.addWidget(b)
        h.addStretch()

    # ------------------------------------------------------------------ actions
    def say(self, text, kind=""): self.msg.setText(text); self.msg.setStyleSheet(f"color: {dict(bad=CRIT, good=GOOD).get(kind, INK)}")
    def go(self, fn, *a):
        try: self.c.start(fn, *a); self._was_busy = True; self.say("Moving")
        except MotionError as e: self.say(str(e).capitalize(), "bad")
    def estop(self): self.c.estop(); self.say("E-stop: motors cut, shoulder and elbow locked.", "bad")
    def reset(self):
        try: self.b.reset(); self.say("Stop cleared. Enable the motors to continue.")
        except Exception as e: self.say(str(e).capitalize(), "bad")
    def toggle_enable(self):
        on = not self.c.state().enabled
        def job(): self.b.enable(on)
        self.go(job)
    def jog(self, i, deg): q = self.c.state().q.copy(); q[i] = np.clip(q[i] + math.radians(deg), QMIN[i], QMAX[i]); self.go(self.c.move_joints, q, self.speed.value() / 100)
    def _pose(self): v = {n: s.value() for n, (s, _) in self.sp.items()}; return Pose(v["X"], v["Y"], v["Z"], math.radians(v["Pitch"]), math.radians(v["Roll"]))
    def jog_tool(self, n, d):
        p = self.c.pose(); st = float(self.step.currentText()) * d
        if n in "XYZ": setattr(p, n.lower(), getattr(p, n.lower()) + st)
        else: setattr(p, n.lower(), getattr(p, n.lower()) + math.radians(st))
        self.go(self.c.move_line, p, 120 * self.speed.value() / 100) if self.c.homed else self.say("Home the arm before tool moves.", "bad")
    def read_pose(self):
        p = self.c.pose()
        for n, v in zip(self.sp, (p.x, p.y, p.z, math.degrees(p.pitch), math.degrees(p.roll))): self.sp[n][0].setValue(v)
    def move_free(self):
        try: q = ik(self._pose(), self.c.state().q, collision.is_free); self.set_goal(self._pose()); self.go(self.c.move_joints, q, self.speed.value() / 100)
        except IKError as e: self.say(f"Cannot go there: {e}.", "bad")
    def move_line(self): self.set_goal(self._pose()); self.go(self.c.move_line, self._pose(), 120 * self.speed.value() / 100)
    def set_goal(self, p): self.goal.SetPosition(p.x, p.y, p.z); self.goal.SetVisibility(True)
    def _slider_moved(self):
        for s, l in zip(self.sl, self.tgt): l.setText(f"{s.value() / 10:.1f}")
    def record(self): w = self.c.record("line" if self.kind.currentIndex() else "joint", self.speed.value() / 100); self._list(); self.say(f"{w.name} recorded")
    def delete(self):
        i = self.list.currentRow()
        if i >= 0: self.c.program.pop(i); self._list()
    def goto_wp(self, _): w = self.c.program[self.list.currentRow()]; self.go(self.c.move_joints, np.array(w.q), self.speed.value() / 100)
    def _list(self):
        self.list.clear()
        for w in self.c.program: p = fk(np.array(w.q)); self.list.addItem(f"{w.name}  {'line ' if w.kind == 'line' else 'joint'}  X{p.x:6.0f} Y{p.y:6.0f} Z{p.z:6.0f}  {w.speed * 100:3.0f} %  grip {w.gripper_mm:.0f}")
    def play(self):
        if not self.c.program: self.say("Record some points first."); return
        self.go(self.c.play, 1000 if self.loop.isChecked() else 1)
    def save(self):
        f, _ = W.QFileDialog.getSaveFileName(self, "Save program", program_dir(), "Arm program (*.json)")
        if f: self.c.save(f); self.say(f"Saved {Path(f).name}")
    def load(self, f=None):
        if not f: f, _ = W.QFileDialog.getOpenFileName(self, "Load program", program_dir(), "Arm program (*.json)")
        if f:
            try: self.c.load(f); self._list(); self.say(f"Loaded {len(self.c.program)} points from {Path(f).name}")
            except Exception as e: self.say(f"Could not load the file: {e}", "bad")

    # ------------------------------------------------------------------ refresh
    def tick(self):
        s = self.c.state(); self._pose_view(s); p = fk(s.q); tau = rnea(s.q, None, None, self.links)
        for i in range(5): self.now[i].setText(f"{math.degrees(s.q[i]):.1f}"); self.tq[i].setText(f"{round(tau[i], 1) + 0.0:.1f} N·m")
        if not self.c.busy and not any(x.isSliderDown() for x in self.sl) and getattr(self, "_was_busy", True):
            for x, v in zip(self.sl, s.q): x.blockSignals(True); x.setValue(round(math.degrees(v) * 10)); x.blockSignals(False)
            self._slider_moved()
        if getattr(self, "_was_busy", False) and not self.c.busy: m = self.c.message; self.say("Done" if m == "done" else m[:1].upper() + m[1:], "good" if m == "done" else "bad")
        elif self.c.busy and self.c.message.startswith("homing"): self.say(self.c.message.capitalize())
        self._was_busy = self.c.busy
        for (n, (_, l)), v in zip(self.sp.items(), (p.x, p.y, p.z, math.degrees(p.pitch), math.degrees(p.roll))): l.setText(f"{v:.1f}")
        self.grip_l.setText(f"{s.gripper_mm:4.0f} mm")
        if not self.grip.isSliderDown(): self.grip.setValue(round(s.gripper_mm * 10))
        d = compliance.sag(s.q, 0.2, self.links); q2 = s.q + d; self.sag_l.setText(f"predicted sag {p.z - fk(q2).z:.1f} mm")
        hm = int(s.homed.sum()); self.flags.setText(f"{'Motors on' if s.enabled else 'Motors off'}  |  locks {'released' if s.locks_released else 'engaged'}  |  homed {hm}/5  |  {s.bus_V:.1f} V" + ("  |  E-STOP" if s.estop else ""))
        idle = not self.c.busy; self.bt_en.setText("Disable motors" if s.enabled else "Enable motors"); self.bt_en.setEnabled(idle and not s.estop); self.bt_reset.setEnabled(s.estop or bool(s.fault))
        for b in (self.bt_home, self.bt_park, self.bt_mj, self.bt_play): b.setEnabled(idle and s.enabled)
        if s.fault and s.fault != self.last_fail: self.last_fail = s.fault; self.say(s.fault, "bad")
        self.view.render()

    def closeEvent(self, e): self.timer.stop(); self.c.stop(); self.b.close(); self.view.close(); super().closeEvent(e)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("--backend", choices=["sim", "emulated", "can"], default="sim"); a.add_argument("--interface", default="gs_usb"); a.add_argument("--channel", default="0")
    a.add_argument("--program", help="program file to load at start"); a.add_argument("--demo", metavar="DIR", help="run a scripted demo in simulation and save screenshots to DIR"); args = a.parse_args()
    if not URDF.exists(): sys.exit("urdf/robot_arm.urdf is missing: run  python urdf/make_urdf.py")
    kw = dict(interface=args.interface, channel=int(args.channel) if args.channel.isdigit() else args.channel) if args.backend == "can" else {}
    b = hw.make(args.backend, **kw); b.connect(); app = W.QApplication(sys.argv[:1]); app.setWindowIcon(QtGui.QIcon(str(ICON))); w = Main(b, args); w.show()
    if args.program: w.load(args.program)
    if args.demo: from gui_demo import run; run(app, w, Path(args.demo))
    sys.exit(app.exec())


if __name__ == "__main__": main()
