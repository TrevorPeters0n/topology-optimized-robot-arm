# Power, fusing, E-stop and grounding

Numbers come from `electrical_sizing.py`. Regenerate with `python electrical_sizing.py && python write_power_doc.py`.

![Block diagram](out/block_diagram.png)

## 1. Supply: 24 V, 8.8 A (Mean Well LRS-200-24)
The SERVO42D manual limits the supply to 12-24 V, so 24 V is the most speed these drives allow.

Worst-case current assumes every motor sits at full phase current (P = I²R for two sine phases) while every joint delivers its peak power, at 92 % drive efficiency.

| Load | Current at 24 V |
|---|---|
| J1 | 0.43 A |
| J2 | 0.60 A |
| J3 | 0.48 A |
| J4 | 0.43 A |
| J5 | 0.21 A |
| Two lock coils, pull-in | 0.60 A |
| Base node, gripper servo at peak, relay coil | 0.76 A |
| **Total** | 3.51 A |

That is 40% of the supply rating. A 100 W supply would also run it; the 200 W one costs a few dollars more and runs cool without a fan.

## 2. Fuses and wires
A fuse protects the wire, not the motor. Sizes are at least 3 A so that charging the drives' input capacitors does not blow them.

| Fuse | Load | Bound | Fuse | Wire | Wire limit | Voltage drop |
|---|---|---|---|---|---|---|
| F1 | J1 drive | 0.43 A | 3 A | 20 AWG, 0.5 m | 7.5 A | 0.01 V |
| F2 | J2 drive | 0.60 A | 3 A | 20 AWG, 0.9 m | 7.5 A | 0.04 V |
| F3 | arm motor trunk (J3, J4, J5) | 1.13 A | 5 A | 18 AWG, 1.8 m | 10 A | 0.09 V |
| F4 | lock solenoids | 0.60 A | 2 A | 22 AWG, 1.2 m | 5 A | 0.08 V |
| F5 | logic and gripper (always on) | 0.76 A | 3 A | 22 AWG, 0.3 m | 5 A | 0.02 V |

The eleven conductors that pass through the 18 mm spindle bore fill 17% of it, so they can twist through ±170°.
The servo supply is 6 V at the box; at its 2.3 A peak the servo still sees 5.7 V (rated 4.8-6.8 V).

## 3. E-stop
A plain power cut would drop the arm, so the stop has an order:

1. **Contact A** (normally closed) opens. The base node broadcasts "stop and hold" to all drives and switches the lock coils off.
2. The springs push the pins into the J2 and J3 input wheels. At full speed J2 needs 0.19 s to stop at its design deceleration.
3. **Contact B** (normally closed) opens the relay coil circuit at the same instant. C1 (220 µF) keeps the coil up for a moment, then motor power drops.

Hold-up time: t = R_coil·C·ln(V₀ / V_release). With R = 1,100 Ω, C = 220 µF and V₀ = 23.0 V:

| Case | Release voltage | Capacitor | Time |
|---|---|---|---|
| Shortest allowed by the datasheet | 70 % of 24 V | -20 % | 0.06 s |
| Typical relay | 35 % | nominal | 0.24 s |
| Longest allowed by the datasheet | 15 % | +20 % | 0.54 s |

**Measure it during bring-up** and change C1 if it falls outside 0.2-0.5 s. If power goes before the pins are in, the arm falls at most one lock slot; that impact is one of the load cases the links are checked for.

Failure cases:

| What fails | What still works |
|---|---|
| Laptop or USB | Base node misses the heartbeat for 0.5 s and runs the stop sequence |
| Base node crashes | Contact B still cuts motor power. The lock coils run from the same switched 24 V, so the pins drop |
| Broken E-stop wire | Both contacts are normally closed, so a broken wire reads as pressed |
| Mains power | Coils and motors lose power together; pins drop, and the arm falls at most one slot |
| **Relay contact welds** | **Not covered in hardware.** Contact A still stops and locks the arm through the base node. Test monthly |
| **Lock pin jams** | **Not detected at rest.** The drive trips on position error when the joint next moves |

This is a careful hobby-grade stop, not a certified safety function. The arm is slow (J2 22.5°/s), but keep hands out of the elbow while the motors are on.

## 4. Energy returned by the motors
Stopping J1 from full speed frees 0.61 J. If none of it were lost, a 1,500 µF bus would rise to 37 V, which is above the drives' limit. It is lost: the motors burn 29 W in their windings while holding, which is 11 J in the 0.4 s J1 takes to stop. Lowering the loaded shoulder at full speed returns at most 5.7 W before gearbox losses. No brake resistor is needed. Check the bus voltage in the GUI on the first fast moves.

## 5. Grounding
* One star point in the control box joins supply V−, the fuse block returns, the base node and the CAN shield.
* The star point is bonded to mains earth at the supply. This is a protective extra-low-voltage circuit.
* The CAN shield connects at the control box end only.
* CAN ground runs with the pair. The CANable is not isolated, so plug the laptop in before switching the arm on.

## 6. CAN bus load
| Frames | Rate | Payload | Load |
|---|---|---|---|
| position reports, 5 drives | 250 /s | 8 bytes | 33.8 kbit/s |
| speed reports, 5 drives | 100 /s | 4 bytes | 9.5 kbit/s |
| position targets, 5 drives | 250 /s | 8 bytes | 33.8 kbit/s |
| replies to targets | 250 /s | 3 bytes | 21.2 kbit/s |
| sync trigger | 50 /s | 2 bytes | 3.8 kbit/s |
| PC heartbeat | 10 /s | 3 bytes | 0.8 kbit/s |
| drive poll and reply | 100 /s | 3 bytes | 8.5 kbit/s |
| node status | 20 /s | 6 bytes | 2.3 kbit/s |
| **Total** | | | **114 kbit/s = 23%** |

Lengths include worst-case bit stuffing. Up to about 50 % is comfortable.

## 7. Base node circuit (perfboard, no custom PCB)

| Net | Parts |
|---|---|
| 24V_L → 5 V | Pololu D24V22F5 → ESP32 5V pin |
| SENSE (GPIO 34) | 10 kΩ to 3.3 V, 1 kΩ series, 100 nF to GND. Contact A to GND. High = stop |
| LOCK2-, LOCK3- (GPIO 25, 26) | IRLZ44N low side, 100 Ω gate, 10 kΩ gate pull-down, 1N4007 across each coil |
| COIL- (GPIO 27) | Same MOSFET stage. C1 220 µF 50 V and D3 1N4007 across the relay coil, R1 47 Ω in the COIL+ lead |
| VMOT (GPIO 35) | 100 kΩ / 10 kΩ divider, 100 nF, 3.3 V zener |
| CAN (GPIO 21 TX, 22 RX) | SN65HVD230 board, its 120 Ω removed |
| 6V_SERVO | Pololu D24V22F6 (6 V, 2.5 A) through an INA219 board, 1,000 µF 16 V at the output |
| PWM (GPIO 13) | 74AHCT125 buffer at 5 V, 100 Ω series |
| INA219 (GPIO 18 SDA, 19 SCL) | 3.3 V supply |

The servo has its own regulator, so a stalled servo cannot reset the ESP32.

The gate pull-downs keep the relay and both locks off while the ESP32 boots or resets.
