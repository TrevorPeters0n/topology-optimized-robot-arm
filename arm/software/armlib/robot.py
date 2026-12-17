"""Controller between the GUI and a back end: planning, collision checks, jogging, programs."""
from __future__ import annotations
import json, threading, time
from dataclasses import dataclass, asdict
from pathlib import Path
import numpy as np
import arm_params as P
from . import collision, compliance
from .kinematics import Pose, fk, ik, IKError, within_limits
from .motion import JointMove, LineMove, MotionError
from .hw.base import Backend, BackendError


@dataclass
class Waypoint:
    q: list
    kind: str = "joint"              # 'joint' or 'line' (straight tool path to this point)
    speed: float = 0.6               # share of the joint limits; lines run at 120 mm/s x speed
    gripper_mm: float | None = None
    dwell_s: float = 0.0
    name: str = ""


class ArmController:
    STREAM_HZ = 40.0

    def __init__(self, backend: Backend, check_collisions=True):
        self.b = backend; self.check = check_collisions; self.compensate = False; self.payload = 0.2
        self.program: list[Waypoint] = []; self.busy = False; self.message = "ready"; self._cancel = threading.Event(); self._t = None

    # ------------------------------------------------------------ state
    def state(self): return self.b.read()
    def pose(self): return fk(self.state().q)
    @property
    def homed(self): return bool(self.state().homed.all())

    # ------------------------------------------------------------ planning
    def plan_joint(self, q, speed=0.6): m = JointMove(self.state().q, q, speed); self._check(m); return m
    def plan_line(self, pose: Pose, v=60.0): m = LineMove(self.state().q, pose, v_mm_s=v); self._check(m); return m

    def _check(self, m):
        if not self.check: return
        start = {c[:2] for c in collision.collisions(m.q(0))}                  # leaving an existing contact is allowed
        for t in np.linspace(0, m.T, max(12, int(m.T / 0.08))):
            bad = [c for c in collision.collisions(m.q(t)) if c[:2] not in start]
            if bad: raise MotionError(f"path blocked: {bad[0][0]} would touch {bad[0][1]} {100 * t / max(m.T, 1e-9):.0f} % along the move")

    def _cmd(self, q): return compliance.compensated(q, self.payload) if self.compensate else np.asarray(q, float)

    # ------------------------------------------------------------ execution (blocking; the GUI uses start())
    def execute(self, m):
        if m.T <= 0: return
        if m.kind == "line" and not self.homed: raise BackendError("home the arm before straight-line moves")
        self._cancel.clear(); t0 = time.perf_counter()
        if m.kind == "joint":
            v, a = m.drive_profile(); q1 = self._cmd(m.q1); self.b.start_move(q1, v, a); limit = m.T * 1.5 + 2
            while True:
                s = self.b.read(); self._guard(s)
                if np.max(np.abs(s.q - q1)) < 2.5e-3 and np.max(np.abs(s.qd)) < 5e-3: return
                if time.perf_counter() - t0 > limit: self.b.stop(); raise BackendError("the move did not finish in time")
                if self._cancel.wait(0.01): self.b.stop(); raise MotionError("stopped")
        dt = 1 / self.STREAM_HZ; look = 2 * dt; end = self._cmd(m.q(m.T))
        while True:
            t = time.perf_counter() - t0; s = self.b.read(); self._guard(s); tt = min(t + look, m.T); tgt = self._cmd(m.q(tt))
            self.b.stream(tgt, np.abs(m.qd(tt)) + np.abs(tgt - s.q) * 2)
            if t > m.T and (np.max(np.abs(s.q - end)) < 1.5e-3 or t > m.T + 1.5): return
            if self._cancel.wait(dt): self.b.stop(); raise MotionError("stopped")

    @staticmethod
    def _guard(s):
        if s.estop: raise BackendError("E-stop")
        if s.fault: raise BackendError(s.fault)

    def start(self, fn, *a, **k):
        """Run a blocking action in the background; `message` carries the outcome."""
        if self.busy: raise MotionError("another motion is running")
        self.busy = True
        def job():
            try: fn(*a, **k); self.message = "done"
            except (MotionError, IKError, BackendError) as e: self.message = str(e)
            except Exception as e: self.message = f"{type(e).__name__}: {e}"
            finally: self.busy = False
        self._t = threading.Thread(target=job, daemon=True); self._t.start()

    def wait(self, timeout=120):
        if self._t: self._t.join(timeout)
        return self.message

    def move_joints(self, q, speed=0.6): self.execute(self.plan_joint(q, speed))
    def move_pose(self, pose, speed=0.6): self.move_joints(ik(pose, self.state().q, collision.is_free if self.check else None), speed)
    def move_line(self, pose, v=60.0): self.execute(self.plan_line(pose, v))

    def stop(self):
        self._cancel.set()
        if self.state().enabled: self.b.stop()

    def estop(self): self._cancel.set(); self.b.estop()

    def home_all(self):
        self._cancel.clear()
        for j in P.HOME_ORDER:
            self.message = f"homing J{j+1}"; self.b.home(j)
            if self._cancel.is_set(): raise MotionError("stopped")

    def park(self): self.move_joints(np.radians(P.Q_PARK_DEG), 0.5)

    # ------------------------------------------------------------ teach and playback
    def record(self, kind="joint", speed=0.6, dwell=0.0, name=""):
        s = self.state()
        w = Waypoint([round(float(x), 6) for x in s.q], kind, speed, round(float(s.gripper_mm), 2), dwell, name or f"P{len(self.program) + 1}")
        self.program.append(w); return w

    def play(self, loops=1, on_step=None):
        if not self.homed: raise BackendError("home the arm before playing a program")
        self._cancel.clear()
        for _ in range(loops):
            for i, w in enumerate(self.program):
                if on_step: on_step(i)
                if w.kind == "line": self.move_line(fk(np.array(w.q)), 120 * w.speed)
                else: self.move_joints(np.array(w.q), w.speed)
                if w.gripper_mm is not None and abs(w.gripper_mm - self.state().gripper_mm) > 0.5: self.b.gripper(w.gripper_mm); time.sleep(0.6)
                if self._cancel.wait(max(w.dwell_s, 0.001)): raise MotionError("stopped")

    def save(self, path):
        Path(path).write_text(json.dumps(dict(format="arm-program-1", units="rad, mm, s", waypoints=[asdict(w) for w in self.program]), indent=1))

    def load(self, path):
        d = json.loads(Path(path).read_text())
        if d.get("format") != "arm-program-1": raise ValueError("not an arm program file")
        W = [Waypoint(**w) for w in d["waypoints"]]
        for w in W:
            if len(w.q) != 5 or not within_limits(np.array(w.q), 1e-4) or w.kind not in ("joint", "line"): raise ValueError(f"waypoint {w.name} is invalid")
        self.program = W
