"""Bench tools for bring-up. Run from arm/software:

    python -m armlib.tools scan            which IDs answer
    python -m armlib.tools turn 2 [deg]    turn joint 2 by +5 deg (slow), then back
    python -m armlib.tools io              live hall sensor inputs, Ctrl+C to end
    python -m armlib.tools lock 1|0        pull or drop both lock pins for up to 5 s
Options: --interface gs_usb|slcan|emulated  --channel 0|COM5
"""
from __future__ import annotations
import argparse, math, sys, threading, time
import arm_params as P
from . import mks as M
from .hw.base import BackendError
from .hw.can_backend import BASE, CPR, GRIP, IDS, CanBackend


def opened(a):
    if a.interface == "emulated":
        from .hw.emulator import emulated_backend
        b = emulated_backend()
    else: b = CanBackend.open(a.interface, int(a.channel) if a.channel.isdigit() else a.channel)
    b.run = True; threading.Thread(target=b._rx, daemon=True).start(); return b

def scan(b):
    found = []
    for j, c in zip(P.JOINTS, IDS):
        try: b.ask(c, M.READ_ENC, timeout=0.1, tries=2); found.append(c); print(f"  {c}  {j} drive   encoder {b.enc[c - 1]:.0f}")
        except BackendError: print(f"  {c}  {j} drive   no answer")
    b._send(BASE, 0x11, 0); t = time.monotonic()
    while time.monotonic() - t < 0.5: time.sleep(0.05)
    for n, i in (("base node", BASE), ("gripper node", GRIP)):
        ok = any(k[0] == i | 0x100 for k in b.replies); found += [i] * ok; print(f"  {i:#04x}  {n}   {'alive' if ok else 'no answer'}" + (f", motor bus {b.s.bus_V:.1f} V" if ok and i == BASE else ""))
    return found

def turn(b, joint, deg=5.0):
    c = IDS[joint - 1]; d = P.DRIVES[P.JOINTS[joint - 1]]; b.ask(c, M.MODE, M.MODE_VFOC); b.ask(c, M.CURRENT, *M.u16(int(d.motor.amps * 500))); b.ask(c, M.SYNC_FLAG, 0); b.ask(c, M.READ_ENC); x0 = b.enc[joint - 1]
    if b.ask(c, M.ENABLE, 1).data[0] != 1: raise BackendError("the drive did not enable")
    rpm = max(2, min(60, int(10 * d.ratio / 6)))
    for tgt in (x0 + math.radians(deg) * CPR[joint - 1], x0):
        b._send_raw(c, M.move_abs(c, int(round(tgt)), rpm, 50)); t = time.monotonic()
        while abs(b.enc[joint - 1] - tgt) > 60 and time.monotonic() - t < 15: b.ask(c, M.READ_ENC); time.sleep(0.05)
        print(f"  J{joint} at {math.degrees((b.enc[joint - 1] - x0) / CPR[joint - 1]):+.2f} deg"); time.sleep(0.5)
    b.ask(c, M.ENABLE, 0)

def io(b, seconds=1e9):
    t = time.monotonic()
    while time.monotonic() - t < seconds:
        r = []
        for c in IDS:
            try: r.append(str(b.ask(c, 0x34, timeout=0.05, tries=1).data[0] & 1))
            except BackendError: r.append("-")
        print("  " + "   ".join(f"{j} {v}" for j, v in zip(P.JOINTS, r)), end="\r", flush=True); time.sleep(0.1)
    print()

def lock(b, on):
    for k in range(50):
        b._send(BASE, 0x11, k)
        if k == 2: b._send(BASE, 0x10, 3 if on else 0)
        time.sleep(0.1)
        if not on and k > 5: break
    print("  coils on:", b.s.locks_released); b._send(BASE, 0x10, 0)

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("cmd", choices=["scan", "turn", "io", "lock"]); p.add_argument("args", nargs="*", type=float); p.add_argument("--interface", default="gs_usb"); p.add_argument("--channel", default="0"); a = p.parse_args(argv); b = opened(a)
    try:
        if a.cmd == "scan": return scan(b)
        if a.cmd == "turn": turn(b, int(a.args[0]), *a.args[1:2])
        if a.cmd == "io": io(b, *a.args[:1])
        if a.cmd == "lock": lock(b, bool(a.args[0]))
    except BackendError as e: sys.exit(f"  {e}")
    except KeyboardInterrupt: print()
    finally:
        b.run = False; time.sleep(0.15); b.bus.shutdown()
        if b.on_close: b.on_close()

if __name__ == "__main__": main()
