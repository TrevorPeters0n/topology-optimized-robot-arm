# Decisions log

Every open choice in the design, with the options considered and the reason for the winner. The short version is in the report.

## D1. Shoulder and elbow reducers: purchased 50:1 planetary plus a belt stage
Options: printed cycloidal, worm (NMRV030), capstan, belts only, planetary + belt.

| Option (J2) | Torque | Stiffness | Backlash | Falls without power? | Cost | Verdict |
|---|---|---|---|---|---|---|
| Printed cycloidal | 10-30 N·m plausible | 243-1,468 N·m/rad measured in papers | 0.2-2.6° measured | yes | ~$25 | Too soft: 2.5-15 mm of payload sag from J2 alone |
| Worm NMRV030, 80:1 | 17 N·m max, below the 27 target | high | ≤ 1° (10 mm at the tip) | no | ~$40 | Fails torque and backlash |
| Capstan, steel cable | ok with a ~Ø160 drum | high on paper | ~0 | yes | ~$20 | Drum does not fit beside the arm; cable tension creeps a printed drum |
| **EG23-G50 + 2:1 GT2 belt** | **25 / 50 N·m** | **~7,900 N·m/rad (class value)** | ≤ 20 arcmin, closed by gravity | yes, so D5 | **$47** | **Chosen** |

J3 uses the same idea one size down (EG17-G50, 10 / 20 N·m, 391 g, $36) with a 1:1 belt. The belt folds the motor beside the gearbox (narrower joint) and leaves room for the power-off lock.

## D2. Base, wrist pitch and wrist roll: GT2 belts, no gearbox
Gravity does not preload J1 or J5, so gearbox backlash would show directly at the tip (20 arcmin = 3.5 mm at J1). Belts have none. J1 24:1 in two stages, J4 8:1 and J5 5:1 in one.

## D3. NEMA 17 on all joints; a 21 mm pancake on J5 only
The full-size motor at the wrist would add 0.24 kg at 0.5 m reach (1.2 N·m at the shoulder). Same frame, same driver, same wiring.

## D4. No gravity spring, no elbow motor at the shoulder
Numbers in `analysis/01_sizing.md` section 3. The spring would move the shoulder gearbox into its own backlash in most poses.

## D5. Falling arm: spring-applied pin locks on J2 and J3, with a delayed-cut E-stop
* Purchased spring-applied brakes are £150-290 each at RS. Brake motors block the rear shaft that the SERVO42D encoder needs.
* A solenoid pin lock costs about $10 per joint and fails safe.
* The E-stop's first contact tells the drives to stop and hold; its second drops the power relay, held up about 0.3 s by a capacitor. If software is dead, power still drops and the pins still fall.

## D6. Electronics: MKS SERVO42D over CAN
Comparison in `electronics/comparison.md`.

## D7. 24 V bus
The SERVO42D manual limits the supply to 12-24 V.

## D8. Homing switches now, output encoders later if needed
See `electronics/comparison.md` section 2.

## D9. Link material: ABS
It prints on both machines and tolerates warm motors; PLA creeps near 55 °C. Analysed with E = 2,100 MPa, 33 MPa along and 24 MPa across layers.

## D10. Single-plane arm
The upper arm sits beside the turret and the forearm steps back inside it, so the tool point lies in the J1 plane. IK stays closed-form with no lateral offset.

## D11. Deflection target: ≤ 2 mm from the payload, backlash excluded. Missed at 2.75 mm
The gearboxes, belt and J1 bearing alone give 1.73 mm, so no link shape can reach 2 mm. The links add 1.02 mm after optimisation (5.4 mm with first-pass plates).
The controller aims higher by the predicted sag instead (`compliance.py`, the "Correct for sag" box in the GUI). It needs the payload mass typed in and one dial-gauge test.
To meet it without software: a stiffer J3 reducer (0.77 mm) first, then a fibre-filled filament for the upper arm (0.56 mm).

## D12. Topology objective: 65 % weight on payload sag
Round 1 weighted the motion load cases and gave very strong, not very stiff links (SF 1.6-7, 2.1 mm of sag). Strength is not what limits this arm, so round 2 minimises the sag the user notices and keeps the other cases as the remaining 35 %.

## D13. Volume fractions 36 / 36 / 19 %
A sweep of five fractions per link (`topo/sweep`) shows the knee at 36 % for the turret and upper arm: 44 % adds 45-115 g for at most 7 % less sag. The forearm's curve is still falling at 19 %, but 24 % adds 57 g beyond the elbow for about 0.05 mm, so 19 % stays.

## D14. Upper arm printed in two halves
At 368 mm it fits neither printer. The joint is at 150 mm from the shoulder, where bending is moderate and both halves stay under 190 mm. Four M5 bolts, two dowels.

## D15. The wrist, base and gripper are conventional parts
They are bearing housings and gear teeth. Their shape is set by the bearings, so optimisation would save a few grams.

## D16. The drives' own stall protection is off on J2, J3 and J4
On a stall the SERVO42D **releases** the motor (manual 3.9). On a joint that holds a load, that drops the arm. The PC watches following error instead and reacts with stop, hold and lock.

## D17. J4 has no lock
With the power off the wrist can droop onto its 1:8 belt friction. It carries at most 1.3 N·m, so the worst case is a wrist that swings down, not a falling arm. Park before switching off.

## D18. Software limits on J2-J5, a hard stop on J1 only
J1 has a printed stop because over-rotation would tear the cable bundle. The others rely on soft limits and the collision check.

## D19. Gripper electronics moved into the control box
One ESP32 runs the E-stop, locks, relay and gripper. That removes a board from the forearm and one firmware.

## D20. The E-stop button is a separate pod
It did not fit over the mains compartment, and it belongs on the operator's side, outside the arm's reach.

## D21. build123d used directly, without build123d-mcp
The MCP server was not set up. The CAD uses the build123d library from the project's environment, and every part was rendered and inspected with pyvista.

## D22. Fixes found while writing the assembly guide
Roll-retainer screws reached their nuts by 0.1 mm (now full depth). The gripper's hub screws had no tool access (now four key holes). The servo ear holes were 2.5 mm too close. The upper-arm bolt pockets were shorter than the bolts. The optimised forearm touched the 80T pulley at ±110° of J4 (now 1 mm clear). The turret roof was 1.4 mm thick after the clearance cut (now 3 mm).

## D23. Every drive is polled in every 100 ms cycle
The drives stop by themselves after 500 ms without a frame. The first version polled one drive per cycle, so each was polled about every 500 ms and joint moves longer than that could stop short. The tests missed it because they ran the emulator at 4x speed. Polling all five costs 7 kbit/s, and `test_long_move_at_real_speed_is_not_cut_short` now covers it.
