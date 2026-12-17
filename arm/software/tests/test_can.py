"""Protocol vectors from the MKS manual, and the real CAN back end against emulated drives."""
import sys, time
from pathlib import Path
import numpy as np, pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import arm_params as P
from armlib import mks as M, hw
from armlib.hw.base import BackendError
from armlib.kinematics import Pose, fk, ik
from armlib.motion import JointMove, MotionError
from armlib.robot import ArmController

@pytest.mark.parametrize("raw, want", [
    (M.move_abs(1, 0x4000, 600, 2), "F5 02 58 02 00 40 00 92"), (M.move_abs(1, -0x4000, 600, 2), "F5 02 58 02 FF C0 00 11"), (M.move_abs(1, 0x28000, 300, 2), "F5 01 2C 02 02 80 00 A7"),
    (M.frame(1, M.MODE, 5), "82 05 88"), (M.home_params(1, 0, 0, 100, 1, 0), "90 00 00 00 64 01 00 F6"), (M.frame(1, M.READ_ENC), "31 32"), (M.frame(1, M.ESTOP), "F7 F8"),
    (M.position_protection(1, True, 20, 14000), "9D 01 00 14 36 B0 99"), (M.frame(1, M.AUTO, 0x31, 3, 0xE8), "01 31 03 E8 1E"), (M.frame(0, M.SYNC_GO), "4B 4B")])
def test_manual_vectors(raw, want): assert raw == bytes.fromhex(want)

def test_codec_rejects_bad_frames():
    with pytest.raises(ValueError): M.parse(1, bytes.fromhex("31 33"))
    with pytest.raises(ValueError): M.move_abs(1, 9_000_000, 100, 2)
    r = M.parse(1, M.frame(1, 0x31, *(-123456).to_bytes(6, "big", signed=True))); assert M.encoder(r) == -123456
def test_acceleration_code():
    for a in (100, 500, 2000, 9000, 20000): assert M.acc_value(M.acc_code(a)) <= max(a, 20000 / 255) * 1.0001

@pytest.fixture
def arm():
    b = hw.make("emulated", q_true_deg=[7, 96, -139, 5, -12], scale=4.0); b.connect(); yield b; b.close()

def test_homing_finds_the_true_zero():
    """At real speed on purpose: the error grows with how far a joint moves between two sensor readings."""
    b = hw.make("emulated", q_true_deg=[7, 96, -139, 5, -12], scale=1.0); b.connect()
    try: c = ArmController(b); b.enable(True); c.home_all(); assert b.read().homed.all(); err = np.degrees(b.read().q - b.emulator.q_true()); assert np.abs(err).max() < 0.1, err
    finally: b.close()
def test_moves_reach_target_together(arm):
    c = ArmController(arm); arm.enable(True); c.home_all(); q = np.radians([20, 70, -80, -20, 40]); t = time.time(); c.move_joints(q, 1.0); assert np.abs(np.degrees(arm.read().q - q)).max() < 0.2
    p = fk(arm.read().q); c.move_line(Pose(p.x + 30, p.y - 60, p.z, p.pitch, p.roll), 80); e = fk(arm.read().q); assert abs(e.x - p.x - 30) < 1 and abs(e.y - p.y + 60) < 1 and abs(e.z - p.z) < 1
def test_long_move_at_real_speed_is_not_cut_short():
    """The drives stop by themselves when they hear nothing for 500 ms; a move longer than that must still arrive."""
    b = hw.make("emulated", scale=1.0); b.connect()
    try:
        c = ArmController(b, check_collisions=False); b.enable(True); q = np.radians(P.Q_PARK_DEG) + np.radians([40, -30, 60, 0, 0]); c.move_joints(q, 1.0); assert np.abs(np.degrees(b.read().q - q)).max() < 0.2
        gaps = []; last = {}; send = b._send_raw
        def spy(i, raw): t = time.monotonic(); gaps.append(t - last.get(i, t)); last[i] = t; send(i, raw)
        b._send_raw = spy; time.sleep(1.5); assert max(gaps) < 0.3, max(gaps)
    finally: b.close()
def test_estop_button_stops_locks_and_cuts_power(arm):
    c = ArmController(arm, check_collisions=False); arm.enable(True); assert arm.read().locks_released; c.start(c.move_joints, np.radians([60, 60, -90, 0, 0]), 1.0); time.sleep(0.25); arm.emulator.press(); time.sleep(0.45); s = arm.read()
    assert s.estop and not s.enabled and not s.locks_released and s.bus_V == 0; q = arm.emulator.q_true().copy(); time.sleep(0.2); assert np.allclose(q, arm.emulator.q_true())
    with pytest.raises(BackendError): arm.enable(True)
    with pytest.raises(BackendError): arm.reset()                          # button still pressed
    arm.emulator.press(False); arm.reset(); time.sleep(0.2); arm.enable(True); assert arm.read().enabled
def test_pc_crash_trips_the_base_node(arm):
    arm.enable(True); arm._beat_stop = True; arm.run = False; time.sleep(0.9); assert arm.emulator.latched and arm.emulator.locks == 0; arm.run = True
def test_silent_drive_stops_the_arm(arm):
    arm.enable(True); arm.emulator.drop.add(3); time.sleep(1.0); s = arm.read(); assert "J3" in s.fault and not s.enabled
@pytest.mark.parametrize("line", [False, True])
def test_blocked_joint_holds_and_locks(arm, line):
    c = ArmController(arm, check_collisions=False); arm.enable(True); c.home_all(); c.move_joints(np.radians([0, 70, -90, -20, 0]), 1.0); e = arm.emulator; p = c.pose()
    if line: p.x += 60; p.z += 120; c.start(c.move_line, p, 40)
    else: c.start(c.move_joints, np.radians([0, 100, -90, 0, 0]), 1.0)
    time.sleep(0.15); e.d[2].jam = True; m = c.wait(5); time.sleep(0.2); assert "J2: blocked" in m, m
    assert e.locks == 0 and e.d[2].en and not arm.read().enabled and arm.read().bus_V > 20         # still powered and holding, pins in
    e.d[2].jam = False; arm.reset(); arm.enable(True); c.move_joints(np.radians([0, 80, -90, 0, 0]), 1.0)

def test_drive_protection_is_off_where_gravity_pulls():
    from armlib.hw import can_backend as B
    assert set(B.DRIVE_PROTECTED) == {0, 4} and not any(P.DRIVES[P.JOINTS[i]].brake for i in B.DRIVE_PROTECTED)
def test_program_round_trip(tmp_path):
    b = hw.make("sim", homed=True, time_scale=30); b.connect(); b.enable(True); c = ArmController(b); c.record(); c.move_joints(np.radians([30, 70, -90, 0, 45]), 1); c.record(); c.save(tmp_path / "p.json"); d = ArmController(b); d.load(tmp_path / "p.json"); d.play(); assert np.abs(np.degrees(b.read().q - np.radians([30, 70, -90, 0, 45]))).max() < 0.2; b.close()
def test_blocked_path_is_refused():
    b = hw.make("sim", homed=True); b.connect(); b.enable(True); c = ArmController(b)
    with pytest.raises(MotionError): c.plan_joint(np.radians([0, -10, -60, 0, 0]))
    b.close()
def test_bench_scan_finds_all_nodes():
    from armlib import tools; assert tools.main(["scan", "--interface", "emulated"]) == [1, 2, 3, 4, 5, 0x21, 0x20]
