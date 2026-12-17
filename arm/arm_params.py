"""SINGLE SOURCE OF TRUTH for the 5-DOF arm.

Everything (sizing, CAD, load cases, topology setups, IK, URDF, GUI, CAN layer)
imports this file. Units: mm, N, N*m, kg, s, rad unless the name says otherwise.

Conventions
-----------
World: X forward, Y left, Z up. J1 axis = Z through the origin, bench at z = 0.
q = 0 is the arm stretched out horizontally along +X. Positive pitch = up.
  r = L1 cos q2 + L2 cos(q2+q3) + L3 cos(q2+q3+q4)
  z = H  + L1 sin q2 + L2 sin(q2+q3) + L3 sin(q2+q3+q4)
Values tagged VERIFY are typical catalogue values that the vendor pages did not
confirm: measure the delivered part, edit here, regenerate (see
docs/hardware_checklist.md).
"""
from __future__ import annotations
import json, math
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
G = 9.80665

# ------------------------------------------------------------------ kinematics
H_SHOULDER = 210.0      # bench -> J2 axis
L1 = 300.0              # J2 -> J3 (upper arm)
L2 = 180.0              # J3 -> J4 (forearm)
L3 = 130.0              # J4 -> tool centre point (wrist + gripper)
REACH = L1 + L2 + L3    # 610 mm
PAYLOAD_KG = 1.0        # gripper INCLUDED, acting at the TCP (conservative)

JOINTS = ["J1", "J2", "J3", "J4", "J5"]
JOINT_NAMES = ["base_yaw", "shoulder_pitch", "elbow_pitch", "wrist_pitch", "wrist_roll"]
Q_MIN_DEG = [-170.0, -15.0, -150.0, -110.0, -180.0]
Q_MAX_DEG = [170.0, 165.0, 150.0, 110.0, 180.0]
Q_PARK_DEG = [0.0, 100.0, -145.0, 0.0, 0.0]
# Homing: hall sensor + magnet per joint. HOME_DEG is the joint angle where they face each other,
# HOME_SEARCH_DEG how far to look (first, second) from the parked pose.
HOME_DEG = [0.0, 90.0, -90.0, 0.0, 0.0]
HOME_SEARCH_DEG = [(30, -60), (-25, 50), (75, -90), (25, -50), (40, -80)]
HOME_SPEED_DEG_S = [8.0, 4.0, 8.0, 12.0, 20.0]
HOME_ORDER = [3, 4, 2, 1, 0]            # wrist first, then elbow out, shoulder up, base last

# --------------------------------------------------------------------- belts
def pitch_dia(teeth, pitch):
    return teeth * pitch / math.pi

def belt_length(t1, t2, C, pitch=2.0):
    d, D = sorted((pitch_dia(t1, pitch), pitch_dia(t2, pitch)))
    a = math.asin((D - d) / (2 * C))
    return 2 * C * math.cos(a) + math.pi * (D + d) / 2 + a * (D - d)

def belt_centre(t1, t2, length, pitch=2.0):
    """Centre distance that makes a closed belt of `length` mm just tight."""
    lo, hi = abs(pitch_dia(t2, pitch) - pitch_dia(t1, pitch)) / 2 + 0.5, length / 2
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if belt_length(t1, t2, mid, pitch) < length else (lo, mid)
    return (lo + hi) / 2

@dataclass(frozen=True)
class BeltStage:
    t_in: int
    t_out: int
    length: float           # closed belt length, mm
    width: float = 9.0
    pitch: float = 2.0      # GT2
    eff: float = 0.97
    EA_per_mm: float = 6300.0   # N per mm width (2GT glass cord); VERIFY by test
    @property
    def ratio(self): return self.t_out / self.t_in
    @property
    def centre(self): return belt_centre(self.t_in, self.t_out, self.length, self.pitch)
    def stiffness_out(self):
        """N*m/rad at the output pulley, both strands pretensioned."""
        r = pitch_dia(self.t_out, self.pitch) / 2e3
        return 2 * self.EA_per_mm * self.width / (self.centre / 1e3) * r * r

# --------------------------------------------------------------------- motors
@dataclass(frozen=True)
class Motor:
    name: str
    hold_Nm: float
    amps: float
    ohm: float
    mH: float
    rotor_gcm2: float
    mass: float             # kg
    body_len: float         # mm
    shaft_len: float = 24.0
    shaft_d: float = 5.0
    price: float = 0.0
    curve_rpm: tuple = ()
    curve_Nm: tuple = ()
    def pullout(self, rpm):
        import numpy as np
        return float(np.interp(abs(rpm), self.curve_rpm, self.curve_Nm))

# Torque-speed: Nanotec ST4118L1804-A, 24 V (48.5 mm NEMA 17, 1.8 A, 3.3 mH,
# 0.50 N*m). Electrical corner V/(I L) = 4.04 vs 4.00 for the 17HS19-2004S1
# (2.0 A, 3.0 mH), so the curve SHAPE transfers; amplitude is NOT scaled up by
# 0.59/0.50, which keeps ~15 % in hand.
_RPM = (0, 37.5, 75, 225, 375, 562.5, 750, 937.5, 1125, 1312.5, 1500, 1875, 2250, 3000)
_NM = (0.504, 0.504, 0.500, 0.500, 0.458, 0.327, 0.267, 0.222, 0.196, 0.173, 0.156, 0.134, 0.125, 0.107)
TORQUE_DERATE = 0.80        # usable fraction of pull-out (heat, FOC, tolerance)

MOTOR_48 = Motor("17HS19-2004S1", 0.59, 2.0, 1.6, 3.0, 82.0, 0.39, 48.0,
                 price=12.19, curve_rpm=_RPM, curve_Nm=_NM)
MOTOR_PANCAKE = Motor("17HS08-1004S", 0.13, 1.0, 3.6, 2.9, 14.0, 0.15, 21.0, shaft_len=22.0,
                      price=11.99, curve_rpm=(0, 200, 400, 600, 900, 1200),
                      curve_Nm=(0.13, 0.125, 0.11, 0.09, 0.065, 0.05))  # VERIFY shape
MOTOR_SQ = 42.3
MOTOR_HOLE_SQ = 31.0
MOTOR_PILOT_D = 22.0
DRIVER_LEN = 17.0           # SERVO42D + OLED behind the motor; VERIFY
DRIVER_MASS = 0.045
DRIVER_V_MIN, DRIVER_V_MAX, DRIVER_I_MAX = 12.0, 24.0, 3.0   # MKS manual V1.0.9 s1.3
BUS_V = 24.0

# ------------------------------------------------------------------ gearboxes
@dataclass(frozen=True)
class Gearbox:
    name: str
    ratio: float
    eff: float
    backlash_arcmin: float
    T_cont: float           # N*m permissible
    T_peak: float           # N*m momentary
    K: float                # N*m/rad (PLE catalogue class value, lower bound)
    mass: float
    size: float             # square frame, mm
    length: float           # body length, mm
    shaft_d: float
    shaft_len: float
    key_w: float
    pilot_d: float          # VERIFY
    pilot_h: float          # VERIFY
    bolt_circle: float      # VERIFY
    bolt: str               # VERIFY
    in_shaft_d: float
    in_hole_sq: float
    in_pilot_d: float
    price: float

NMRAD = 60 * 180 / math.pi   # N*m/arcmin -> N*m/rad
EG23 = Gearbox("EG23-G50-D8", 50, 0.94, 20, 25.0, 50.0, 2.3 * NMRAD, 1.20, 60.0, 89.5,
               14.0, 35.0, 5.0, 40.0, 3.0, 52.0, "M5", 8.0, 47.14, 38.1, 46.87)
EG17 = Gearbox("EG17-G50", 50, 0.94, 20, 10.0, 20.0, 0.7 * NMRAD, 0.391, 42.0, 66.0,
               8.0, 21.5, 3.0, 26.0, 2.0, 34.0, "M4", 5.0, 31.0, 22.0, 36.36)

# ------------------------------------------------------------- joint drives
@dataclass(frozen=True)
class Drive:
    joint: str
    motor: Motor
    belts: tuple = ()
    gearbox: Gearbox | None = None
    rpm_design: float = 300.0       # motor speed where the safety factor is judged
    accel_deg: float = 60.0         # deg/s^2 at the joint
    brake: bool = False
    can_id: int = 0
    direction: int = 1              # +1 / -1, set during bring-up
    @property
    def ratio(self):
        r = self.gearbox.ratio if self.gearbox else 1.0
        for b in self.belts: r *= b.ratio
        return r
    @property
    def eff(self):
        e = self.gearbox.eff if self.gearbox else 1.0
        for b in self.belts: e *= b.eff
        return e
    def torque_at(self, rpm):
        return self.motor.pullout(rpm) * TORQUE_DERATE * self.ratio * self.eff
    def speed_deg_s(self, rpm): return rpm * 6.0 / self.ratio
    @property
    def vmax_deg(self): return self.speed_deg_s(self.rpm_design)

DRIVES = {
    "J1": Drive("J1", MOTOR_48, (BeltStage(20, 60, 200), BeltStage(20, 160, 400)), None,
                300, 90, False, 1),
    "J2": Drive("J2", MOTOR_48, (BeltStage(20, 40, 200),), EG23, 375, 60, True, 2),
    "J3": Drive("J3", MOTOR_48, (BeltStage(20, 20, 158),), EG17, 375, 90, True, 3),
    "J4": Drive("J4", MOTOR_48, (BeltStage(16, 128, 380, eff=0.96),), None, 150, 120, False, 4),
    "J5": Drive("J5", MOTOR_PANCAKE, (BeltStage(16, 80, 200, width=6.0),), None, 200, 200, False, 5),
}
# Power-off pin lock on the gearbox INPUT shaft of J2 and J3 (docs/decisions.md D5)
LOCK = dict(slots=12, r_pin=20.0, pin_d=6.0, hub_K={"J2": 1.0, "J3": 0.8},   # rubber/TPU hub, N*m/rad
            solenoid="JF-0530B 24 V", coil_ohm=80.0, hold_duty=0.35)
GRIPPER_NODE_ID = 0x20
BASE_NODE_ID = 0x21

# ----------------------------------------------------- lateral (Y) packaging
Y_WRIST_HALF = 22.0                 # wrist body, centred on y = 0
Y_FORK_P = (24.0, 34.0)             # +Y fork cheek
Y_FORK_M = (-34.0, -24.0)           # -Y fork cheek (belt runs outside it)
Y_J4_BELT = (-47.0, -36.0)
Y_FOREARM_HUB = (24.0, 46.0)
Y_UPPER = (48.0, 74.0)
J3_WEB = 6.0                        # gearbox face sits at Y_UPPER[0] + J3_WEB
Y_J2_FACE = 36.0                    # EG23 output face
Y_TURRET_PLATE = (36.0, 46.0)

# ------------------------------------------------------------------- hardware
CPL14 = dict(bore=14.0, flange_d=47.0, flange_t=6.0, hub_d=25.0, length=25.0, bc=36.0, n=4, hole=5.4)  # VERIFY
CPL8 = dict(bore=8.0, flange_d=31.0, flange_t=4.0, hub_d=15.0, length=16.0, bc=23.0, n=4, hole=4.3)    # VERIFY
BRG_32008 = dict(d=40.0, D=68.0, B=19.0, a=15.0, mass=0.28)
BRG_6806 = dict(d=30.0, D=42.0, B=7.0, mass=0.026)
BRG_608 = dict(d=8.0, D=22.0, B=7.0, mass=0.012)
BRG_625 = dict(d=5.0, D=16.0, B=5.0, mass=0.005)
CLR = {"M3": 3.4, "M4": 4.5, "M5": 5.5, "M6": 6.6, "M8": 8.4}
HEAD = {"M3": 5.5, "M4": 7.0, "M5": 8.5, "M6": 10.0, "M8": 13.0}
INSERT = {"M3": 4.2, "M4": 5.6, "M5": 6.4}      # heat-set insert hole
FIT_BEARING = 0.10                  # diametral allowance on printed bearing bores
FIT_SLIDE = 0.30

# J3 / J4 / J5 motor positions
J3_MOTOR_ANGLE_DEG = 115.0          # from +X of the upper arm, about the elbow
J2_MOTOR_ANGLE_DEG = 180.0          # behind the shoulder

# ------------------------------------------------------------------ materials
@dataclass(frozen=True)
class Material:
    name: str; E: float; nu: float; yield_xy: float; yield_z: float; rho: float
ABS = Material("ABS (FDM)", 2100.0, 0.35, 33.0, 24.0, 1.04)

# ---------------------------------------------------------------- design targets
SF_TORQUE = 2.0
SF_STRESS = 2.0
TIP_DEFLECTION_PAYLOAD_MM = 2.0     # change when the 1 kg payload is applied

# --------------------------------------------------- masses (kg) and positions
# Estimates used before the CAD exists. Once cad/build_all.py has run,
# exports/mass_properties.json (computed from the solids) replaces them.
MASS_EST = {   # name: (kg, link, x along that link from its joint, mm)
    "upper_arm":    (0.35, "upper", 150), "j3_gearbox": (EG17.mass, "upper", 300),
    "j3_motor":     (0.39 + 0.045, "upper", 275), "j3_input": (0.10, "upper", 295),
    "forearm":      (0.25, "fore", 80), "j4_motor": (0.39 + 0.045, "fore", 62),
    "j4_hardware":  (0.06, "fore", 180), "coupling8": (0.04, "fore", 0),
    "wrist":        (0.15, "wrist", 20), "j5_motor": (0.15 + 0.045, "wrist", 15),
    "j5_hardware":  (0.08, "wrist", 35),
}
MASS_JSON = ROOT / "exports" / "mass_properties.json"

def cad_masses():
    return json.loads(MASS_JSON.read_text()) if MASS_JSON.exists() else None

if __name__ == "__main__":
    for j, d in DRIVES.items():
        print(f"{j}: ratio {d.ratio:6.1f}  eff {d.eff:.3f}  T@{d.rpm_design:.0f}rpm {d.torque_at(d.rpm_design):6.2f} N*m"
              f"  speed {d.vmax_deg:6.1f} deg/s  belt C {[round(b.centre,2) for b in d.belts]}")
