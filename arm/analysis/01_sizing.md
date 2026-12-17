# Phase 1: sizing and architecture

Masses used: **CAD** (upper arm with elbow drive 1.566 kg, forearm with J4 motor 0.732 kg, wrist 0.432 kg, payload 1.0 kg at the tool point, gripper included).
Regenerate with `python analysis/sizing.py && python analysis/write_sizing_doc.py`.

## 1. Static torque, derived

![](../docs/img/p1_fbd.png)

Sum of moments about the shoulder axis with the arm horizontal (every weight acts straight down, so each lever arm is its horizontal distance):

$$T_2 = g\sum_i m_i x_i \qquad T_3 = g\sum_{i \in \text{beyond elbow}} m_i (x_i - L_1) \qquad T_4 = g\sum_{i \in \text{beyond wrist}} m_i (x_i - L_1 - L_2)$$

| Joint | This calculation | Your estimate | Empty gripper-less arm |
|---|---|---|---|
| J2 shoulder | **14.5 N·m** | 13.5 N·m | 8.5 N·m |
| J3 elbow | **4.5 N·m** | 4.5 N·m | 1.4 N·m |
| J4 wrist pitch | **1.33 N·m** | ~1 N·m | 0.05 N·m |

The same numbers come out of the recursive Newton-Euler code, which is unit-tested against the gradient of potential energy. Agreement with your hand estimate is within 7 % at the shoulder.

## 2. Torque with acceleration, and the safety factor

Newton-Euler over 1,500 random poses with every joint at its speed limit and ± its acceleration limit. "Available" is the motor curve × 0.8 × ratio × efficiency.

| Joint | Ratio | Speed limit | Available [N·m] | Worst static | Worst with acceleration | Safety factor | Load/rotor inertia |
|---|---|---|---|---|---|---|---|
| J1 | 24:1 | 75 °/s at 300 rpm | 8.7 | 0.00 | 2.16 | **4.01** | 150.6 |
| J2 | 100:1 | 22.5 °/s at 375 rpm | 33.4 | 14.51 | 15.79 | **2.12** | 8.5 |
| J3 | 50:1 | 45 °/s at 375 rpm | 16.7 | 4.47 | 5.00 | **3.34** | 5.8 |
| J4 | 8:1 | 112.5 °/s at 150 rpm | 3.1 | 1.33 | 1.54 | **2.00** | 33.6 |
| J5 | 5:1 | 240 °/s at 200 rpm | 0.5 | 0.22 | 0.25 | **1.97** | 28.5 |

![](../docs/img/p1_motor_curve.png)
![](../docs/img/p1_sf_speed.png)

**Motor curve source.** Nanotec ST4118L1804-A at 24 V (48.5 mm NEMA 17, 1.8 A, 3.3 mH, 0.50 N·m), as tabulated in the PrintDB project from Nanotec's product page. StepperOnline's own curve page refuses automated access, so I could not read it. The transfer is justified by the electrical corner speed, which scales with V/(I·L): 24/(1.8·3.3) = 4.04 for Nanotec and 24/(2.0·3.0) = 4.00 for the 17HS19-2004S1. I did **not** scale the curve up by the motor's higher holding torque (0.59 vs 0.50 N·m), which leaves about 15 % in hand on top of the 20% derating.

**NEMA 17 vs NEMA 23 at the shoulder.** NEMA 17 at 100:1 reaches a safety factor of 2.12 at 22.5 °/s, inside your 18-30 °/s window, so by your own rule NEMA 23 is not needed.

## 3. Ways to reduce shoulder torque

* **Elbow motor at the shoulder:** saves only 1.2 N·m (8 %) because the gearbox must stay at the elbow, and adds a 300 mm torque belt whose stretch would add sag. Rejected.
* **Gravity spring:** the best spring (10 N·m) cuts peak J2 torque from 14.5 to 4.7 N·m. But the share of poses where the shoulder gearbox is nearly unloaded or reversed rises from 11 % to 75 %. Gravity is what holds a planetary gearbox against one tooth flank; take it away and its 20 arcmin of backlash (3.5 mm at the tip) becomes real play. Rejected.

![](../docs/img/p1_spring.png)

## 4. What happens when power is lost

A 50:1 planetary is backdrivable. Motor detent (0.022 N·m assumed) and friction hold about 3.0 N·m at J2 against 14.5 N·m of gravity, so the arm would fall through 90° in about 0.5 s, and the forearm in 0.4 s.

**Solution: a spring-applied pin lock on the gearbox input shaft of J2 and J3**, the same principle as the brakes in UR cobots. A solenoid holds a 6 mm pin out of a 12-slot wheel; lose power and the spring drops the pin in. It sits after the belt, so it also catches a broken belt.

| | J2 | J3 |
|---|---|---|
| Pin shear force at full load | 14 N | 4 N |
| Largest drop before the pin seats | 0.6° = 6.4 mm at the tip | 0.6° = 3.2 mm |
| Peak gearbox torque, caught from rest | 43 N·m | 16 N·m |
| Peak gearbox torque, caught at full speed | 46 N·m | 19 N·m |
| Gearbox momentary rating | 50 N·m | 20 N·m |

Peak torque uses the energy balance $T_{pk} = T + \sqrt{T^2 + 2K(T\theta + \tfrac12 I\omega^2)}$. The wheel hub is rubber (K = 1 and 0.8 N·m/rad at the input shaft); with a rigid hub the full-speed case would exceed the momentary rating.

## 5. Deflection

**Target: ≤ 2 mm of tip movement when the 1 kg payload is applied at full reach, excluding backlash.** Sag from the arm's own weight is repeatable, so the controller subtracts it; what the payload adds is what you notice.

| Source | Weight + payload [mm] | Payload only [mm] |
|---|---|---|
| J1 bearing stack | 0.52 | 0.21 |
| J2 gearbox + shaft | 1.56 | 0.64 |
| J3 gearbox + shaft | 1.13 | 0.77 |
| J4 belt | 0.10 | 0.10 |
| Turret | 0.60 | 0.25 |
| Upper arm | 1.11 | 0.56 |
| Forearm | 0.28 | 0.21 |
| **Total** | **5.31** | **2.75** |

Link rows: FE. Gearbox stiffness is the catalogue value for the PLE 60/40 class (2.3 and 0.7 N·m/arcmin); StepperOnline does not publish it for the EG series, so **this is the least certain number here** and the bring-up guide has a test for it.

![](../docs/img/p1_deflection.png)
![](../docs/img/p1_reducers.png)

## 6. Power

Every joint at its worst torque and speed at once, plus the gripper, locks and nodes: 46 W, or 1.9 A at 24 V. With every motor also drawing full rated current it is 76 W. The 211 W supply (LRS-200-24) covers that 2.8×.

**24 V, not 48 V:** the SERVO42D and SERVO57D manual (V1.0.9, section 1.3 and 14.1) limits the supply to 12-24 V. The speed lost to 24 V is already in the motor curve above.
