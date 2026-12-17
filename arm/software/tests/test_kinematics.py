import math, sys
from pathlib import Path
import numpy as np, pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from armlib.kinematics import *
from armlib.dynamics import rnea, link_model, mass_matrix
rng = np.random.default_rng(7)
def rand_q(): return rng.uniform(QMIN, QMAX)

def test_reach(): assert fk(np.zeros(5)).x == pytest.approx(610.0)

def test_fk_matches_frames():
    for _ in range(300):
        q = rand_q(); T = frames(q)[-1]; p = fk(q)
        assert np.allclose(T[:3, 3], [p.x, p.y, p.z], atol=1e-9)
        x = T[:3, 0]; assert math.sin(p.pitch) == pytest.approx(x[2], abs=1e-9)

def test_ik_round_trip_recovers_joints():
    """FK -> IK must contain the original joints; IK -> FK must hit the target."""
    for _ in range(3000):
        q = rand_q(); p = fk(q); sols = ik_all(p)
        assert min(np.max(np.abs(np.arctan2(np.sin(s - q), np.cos(s - q)))) for s in sols) < 1e-6
        for s in sols:
            e = fk(s)
            assert np.allclose([e.x, e.y, e.z], [p.x, p.y, p.z], atol=1e-6)
            assert abs(wrap(e.pitch - p.pitch)) < 1e-8 and abs(wrap(e.roll - p.roll)) < 1e-8

def test_ik_respects_limits_and_reports_unreachable():
    for _ in range(500): assert within_limits(ik(fk(rand_q())))
    with pytest.raises(IKError): ik(Pose(700, 0, 210, 0, 0))

def test_jacobian_against_finite_differences():
    for _ in range(50):
        q = rand_q(); J = jacobian(q); h = 1e-6
        for i in range(5):
            d = np.zeros(5); d[i] = h
            num = (frames(q + d)[-1][:3, 3] - frames(q - d)[-1][:3, 3]) / (2 * h)
            assert np.allclose(J[:3, i], num, atol=1e-3)

def test_rnea_static_matches_potential_energy_gradient():
    L = link_model(use_cad=False)
    def U(q):
        F = frames(q); return sum(l["m"] * P.G * (F[i] @ np.r_[l["com"] * 1e3, 1])[2] / 1e3 for i, l in enumerate(L))
    for _ in range(50):
        q = rand_q(); g = np.zeros(5)
        for i in range(5):
            d = np.zeros(5); d[i] = 1e-6; g[i] = (U(q + d) - U(q - d)) / 2e-6
        assert np.allclose(rnea(q, links=L), g, atol=1e-5)

def test_mass_matrix_symmetric_positive():
    for _ in range(20):
        M = mass_matrix(rand_q()); assert np.allclose(M, M.T, atol=1e-9); assert np.all(np.linalg.eigvalsh(M) > -1e-9)

def test_payload_increment_is_hand_checkable():
    """1 kg at 610 mm adds exactly 9.80665 * 0.610 N*m at the shoulder."""
    a = rnea(np.zeros(5), links=link_model(1.0)); b = rnea(np.zeros(5), links=link_model(0.0))
    assert a[1] - b[1] == pytest.approx(9.80665 * 0.61, rel=1e-9)

def test_urdf_matches_kinematics():
    from armlib.urdf_model import UrdfModel
    from armlib.kinematics import frames
    f = P.ROOT / "urdf/robot_arm.urdf"
    u = UrdfModel(f); rng = np.random.default_rng(0)
    for _ in range(50):
        q = rng.uniform(QMIN, QMAX); T = u.transforms(q); F = frames(q)
        for n, M in zip(("turret", "upper", "fore", "wrist", "tool", "tool0"), F): assert np.allclose(T[n], M, atol=1e-6)
