# CAN bus: addresses and node protocol

500 kbit/s, 11-bit IDs, at most 8 data bytes. The last byte of every frame is the MKS checksum: `(ID + all other bytes) & 0xFF`.

| ID | Device | Notes |
|---|---|---|
| 0x000 | Broadcast | `F7` = emergency stop, `4B` = start queued moves |
| 0x001-0x005 | SERVO42D, J1 to J5 | Protocol in the MKS manual V1.0.9, coded in `software/armlib/mks.py` |
| 0x020 → | Gripper, commands in | Served by the same ESP32 as 0x021 |
| 0x120 ← | Gripper, status out | |
| 0x021 → | Base node, commands in | |
| 0x121 ← | Base node, status out | |
| 0x022-0x024 | Free | Reserved for output encoders |

## Base node (E-stop, locks, motor relay)

| Direction | Bytes | Meaning |
|---|---|---|
| PC → 0x021 | `10 mask crc` | Release locks: bit 0 = J2, bit 1 = J3. 0 engages both. Ignored while a stop is latched |
| PC → 0x021 | `11 seq crc` | Heartbeat at 10 Hz. Missing for 500 ms while a lock is released = stop |
| PC → 0x021 | `12 crc` | Clear a latched stop and close the relay. Works only with the mushroom released |
| 0x121 → PC | `90 flags mV_hi mV_lo crc` | 10 Hz. Flags: bit 0 stop latched, 1 relay on, 2 J2 coil on, 3 J3 coil on, 4 PC alive |

**Stop sequence.** When the mushroom opens contact A, the heartbeat fails, or the motor bus drops below 18 V, the node:
1. broadcasts `F7` to ID 0 at once and then every 20 ms for half a second, so every drive stops and holds even if the PC is still streaming targets; a status frame goes out immediately so the PC stops too;
2. switches both lock coils off, so the springs push the pins in;
3. switches the relay off; the capacitor on its coil keeps the motors powered for another 0.06-0.54 s (typically 0.25 s).

The mushroom's contact B cuts the same relay coil directly, so motor power drops even if the node has crashed.
The lock coils are fed from the motor bus, so they drop with it.

**Limits of the status flags.** Bits 2 and 3 report that the coils are energised, not that the pins have moved. A jammed pin shows up as a position-error trip on the drive when the joint first moves.

## Gripper

| Direction | Bytes | Meaning |
|---|---|---|
| PC → 0x020 | `20 hi lo lim crc` | Opening in 0.01 mm (0-4000) and current limit in % of 2 A |
| 0x120 → PC | `A0 hi lo mA_hi mA_lo crc` | 10 Hz: opening and servo current |

The gripper keeps its last grip during a stop: it runs from the always-on supply, so an E-stop does not drop the object. It also freezes the opening when it sees the broadcast `F7`.

## Bus load
See `power_and_safety.md`: about 23 % of 500 kbit/s in a streamed move.
