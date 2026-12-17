"""Robot arm library: kinematics, dynamics, motion, collision checks and hardware back ends."""
import sys
from pathlib import Path
_A = str(Path(__file__).resolve().parents[2])
if _A not in sys.path: sys.path.insert(0, _A)          # arm_params.py lives one level above software/
