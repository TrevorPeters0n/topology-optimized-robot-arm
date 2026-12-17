import sys, time
from pathlib import Path
import numpy as np, pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from armlib.kinematics import Pose, fk, ik, QMIN, QMAX
from armlib.motion import JointMove, LineMove, MotionError, VMAX, AMAX, SCurve, Trapezoid
from armlib import collision
import arm_params as P
rng = np.random.default_rng(3); PARK = np.radians(P.Q_PARK_DEG)

@pytest.mark.parametrize("jerk", [0.0, 0.12])
def test_joint_move_is_synchronised_and_within_limits(jerk):
    for _ in range(40):
        a, b = rng.uniform(QMIN, QMAX), rng.uniform(QMIN, QMAX); m = JointMove(a, b, 1.0, jerk); t = np.linspace(0, m.T, 3001); q = np.array([m.q(x) for x in t]); v = np.gradient(q, t, axis=0); ac = np.gradient(v, t, axis=0)[5:-5]
        assert np.allclose(q[0], a) and np.allclose(q[-1], b); assert (abs(v) <= VMAX * 1.002).all() and (abs(ac) <= AMAX * 1.02).all()
        assert (abs(v) / VMAX).max() > 0.95 or (abs(ac) / AMAX).max() > 0.95                  # time-optimal: some joint is at a limit
        f = (q - a) / (b - a); assert np.abs(f - f[:, :1]).max() < 1e-9                        # every joint is at the same fraction

def test_drive_profile_reproduces_move():
    a, b = PARK, np.radians([40, 60, -80, 20, 90]); m = JointMove(a, b, 0.7); v, ac = m.drive_profile(); d = abs(b - a); T = d / v + v / ac; assert np.allclose(T, m.T)

def test_scurve_is_smooth_and_complete():
    s = SCurve(Trapezoid(1.0, 0.3), 0.2); t = np.linspace(0, s.T, 5001); x = np.array([s.s(k) for k in t]); v = np.array([s.ds(k) for k in t]); assert x[0] == 0 and abs(x[-1] - 1) < 1e-12; assert np.abs(np.gradient(x, t) - v)[2:-2].max() < 2e-3; assert np.abs(np.diff(np.gradient(v, t))).max() < 0.2

def test_line_is_straight_and_within_limits():
    for p0, p1 in [((350, 100, 250, -0.6, 0), (350, -150, 150, -0.6, 0.8)), ((330, 0, 300, -0.3, 0), (450, 0, 200, -0.8, 0)), ((300, 200, 100, -1.2, 0), (300, -200, 100, -1.2, 0))]:
        m = LineMove(ik(Pose(*p0)), Pose(*p1)); X = np.array([fk(m.q(t)).array() for t in np.linspace(0, m.T, 300)]); d = np.subtract(p1, p0)[:3] / np.linalg.norm(np.subtract(p1, p0)[:3])
        assert np.linalg.norm(np.cross(X[:, :3] - np.array(p0[:3]), d), axis=1).max() < 0.02; assert np.allclose(X[-1], p1, atol=1e-6); assert max(m.peak) <= 1.0

def test_line_out_of_reach_is_refused():
    with pytest.raises(ValueError): LineMove(ik(Pose(450, 0, 250, 0, 0)), Pose(750, 0, 250, 0, 0))
def test_limit_is_refused():
    with pytest.raises(MotionError): JointMove(PARK, np.radians([0, 100, -160, 0, 0]))

def test_collision_known_poses():
    free = [(0, 0, 0, 0, 0), P.Q_PARK_DEG, (0, 45, -90, 0, 0), (90, 90, 0, 0, 0), (0, 60, -100, -50, 90)]; hit = [(0, -15, -80, 0, 0), (0, 90, 150, 60, 0), (0, 0, -60, -60, 0)]
    for q in free: assert collision.is_free(np.radians(q)), (q, collision.collisions(np.radians(q)))
    for q in hit: assert not collision.is_free(np.radians(q)), q
