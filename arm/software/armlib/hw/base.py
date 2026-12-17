from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import numpy as np


class BackendError(RuntimeError): ...


@dataclass
class State:
    q: np.ndarray = field(default_factory=lambda: np.zeros(5))      # joint angles, rad
    qd: np.ndarray = field(default_factory=lambda: np.zeros(5))     # rad/s
    homed: np.ndarray = field(default_factory=lambda: np.zeros(5, bool))
    enabled: bool = False
    estop: bool = False
    locks_released: bool = False
    gripper_mm: float = 40.0                                         # opening
    bus_V: float = 0.0
    fault: str = ""
    t: float = 0.0


class Backend(ABC):
    """What the controller needs from an arm. Angles in rad at the joints; calls return quickly
    except connect(), enable() and home(), which block."""
    name = "backend"
    is_simulation = True

    @abstractmethod
    def connect(self): ...
    @abstractmethod
    def close(self): ...
    @abstractmethod
    def read(self) -> State: ...
    @abstractmethod
    def enable(self, on: bool):
        """Energise motors, THEN release the J2/J3 locks (reverse order when switching off)."""
    @abstractmethod
    def start_move(self, q, v, a):
        """Absolute move; each joint runs its own trapezoid (cruise v, acceleration a), started together."""
    @abstractmethod
    def stream(self, q, qd):
        """Follow a moving set-point (call at 20-50 Hz)."""
    @abstractmethod
    def stop(self):
        """Decelerate all joints and hold."""
    @abstractmethod
    def estop(self):
        """Stop at once, engage the locks, drop power. Needs reset() afterwards."""
    @abstractmethod
    def reset(self): ...
    @abstractmethod
    def home(self, joint: int):
        """Find the homing magnet of one joint and set its zero."""
    @abstractmethod
    def gripper(self, opening_mm: float): ...
