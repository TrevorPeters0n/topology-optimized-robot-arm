"""Hardware back ends. All share the interface in base.py, so the GUI and controller do not care which is used."""
from .base import Backend, State, BackendError


def make(kind="sim", **kw) -> Backend:
    """kind: 'sim' (ideal arm), 'emulated' (real CAN code against emulated drives), 'can' (hardware)."""
    if kind == "sim":
        from .sim import SimBackend
        return SimBackend(**kw)
    if kind == "emulated":
        from .emulator import emulated_backend
        return emulated_backend(**kw)
    if kind == "can":
        from .can_backend import CanBackend
        return CanBackend.open(**kw)
    raise ValueError(kind)
