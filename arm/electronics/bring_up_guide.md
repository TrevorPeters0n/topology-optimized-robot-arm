# Bring-up guide: first power to first move

Take the steps in order. Each one ends with a check. **Do not mount the gearboxes' output links until step 6 passes.**

You need: multimeter, Ø2 mm hex keys, small screwdriver, laptop with the project installed, a USB cable, a 1 kg mass, safety glasses.

## 0. Before any power
1. Check the fuses: F1 3 A, F2 3 A, F3 5 A, F4 2 A, F5 3 A.
2. With the plug out, measure between 24 V and GND on both buses. It must not read as a short (a few hundred ohms or a slowly rising value is normal).
3. Check earth: less than 1 Ω from the plug's earth pin to the supply case.
4. Press the mushroom. Contacts A and B must both read open. Release it: both closed.

> **Mains.** The supply's input terminals are live when plugged in. Fit the cover before plugging in, and pull the plug before opening the box.

## 1. Supply and relay
1. Pull all fuses. Switch on. Trim the supply to **24.0 V**. The drives are rated to 24 V, so do not go above it.
2. Fit F5. Flash the base node from `software/firmware/base_node` (Arduino IDE, board "ESP32 Dev Module", core 3.x).
3. After one second with the mushroom released, the relay clicks in. Press the mushroom: it drops out.
4. **Measure the hold-up time** from press to the motor bus falling (phone at 240 fps on a multimeter or LED). Target 0.2-0.5 s.

*Check:* the mushroom drops the relay even with the base node's USB unplugged and the node held in reset.

## 2. One drive at a time: ID, current, calibration
Do this **on the bench, with the motor shaft free**. Connect one drive at a time, because all of them start as ID 1.

1. Wire motor, V+, GND, CAN H and L. Fit the 120 Ω jumper for this step only.
2. On the drive's screen: Menu → **Cal**. The shaft turns slowly for about a minute. It must be unloaded.
3. Menu → **CanRate** = 500K, **CanCRC** = SUM-8, **CanRSP** = Enable.
4. Menu → **CanID** = 1 for J1, 2 for J2, 3 for J3, 4 for J4, 5 for J5. Put a label on the motor.
5. Menu → **Protect** = Disable on J2, J3 and J4. The drive's stall protection releases the motor, which would let those joints fall. The PC software watches for stalls instead.
6. Remove the jumper. Only J5 gets it back.

The GUI sets mode (SR_vFOC), current (2.0 A; 1.0 A on J5) and heartbeat by itself at every start.

*Check:* from `arm/software`, with only that drive connected:

```powershell
python -m armlib.tools scan
```

## 3. The bus
1. Connect all five drives and the base node as one chain. Terminators: CANable **on**, J5 **on**, all others off.
2. Power off, measure H to L: **60 Ω**. 120 Ω means one terminator is missing; 40 Ω means one too many.
3. Run `scan` again. It must list IDs 1-5, the base node and the gripper (both are the same board).

## 4. Directions
Still with free motor shafts.

```powershell
python -m armlib.tools turn 2
```

This turns one motor by what would be +5° at the joint. Positive means: J1 counter-clockwise from above, J2, J3 and J4 lift, J5 clockwise seen from behind the gripper.
If it turns the wrong way, set `direction=-1` for that drive in `arm_params.py`.

## 5. Sensors and locks
1. Hold a magnet to each hall sensor. `python -m armlib.tools io` shows 0 near the magnet and 1 away from it. If nothing changes, turn the magnet over.
2. `python -m armlib.tools lock 1` pulls both pins. They must retract fully and snap back on `lock 0`.
3. Pull the plug with the pins out. Both pins must drop.

## 6. Mount J2 and J3 and test the locks with no arm
1. Fit the J2 module with a bare 200 mm stick on its coupling. Press the mushroom while it turns. The stick must stop within one slot (0.3° at the joint).
2. Repeat with J3.

**Do not go on until both locks hold with the power off.**

## 7. First homing
1. Assemble the arm (`docs/assembly_guide.md`). Put it in the parked pose: shoulder at 100°, elbow folded back to −145°, wrist straight.
2. Start the GUI, speed slider at 10 %:

```powershell
python gui.py --backend can
```

3. Keep one hand on the mushroom. Click **Enable motors**, then **Home**. Order: wrist pitch, roll, elbow, shoulder, base.
4. Home twice. The joint readings must repeat within 0.1°.
5. Measure the true angle at home with a level on the upper arm (J2 = 90°) and adjust `HOME_DEG` if a magnet sits off its mark.

## 8. First moves
1. Jog each joint 5° with the buttons, at 10 % speed. Then 50 %, then 100 %.
2. Press the mushroom during a slow J2 move, then during a fast one. The arm must stop and hold.
3. Block J1 gently with a cushion. The GUI must report "J1: blocked" within a second.
4. Watch the bus voltage in the GUI during fast moves. It must stay below 25 V.

## 9. Stiffness test and sag correction
1. Arm horizontal, dial gauge under the tool point. Hang 1 kg. Read the deflection.
2. Compare with the prediction in the report. Within ±30 % is a good result for printed parts.
3. Put the measured joint stiffness into `software/armlib/compliance.py`, then switch on **Correct for sag** in the GUI.

## If something goes wrong

| Symptom | Likely cause |
|---|---|
| `no reply from CAN ID n` | Wrong ID or bit rate; H and L swapped; motor bus off because the mushroom is pressed |
| Works with one drive, fails with five | Terminators; shield grounded at both ends |
| Motor hums or jumps | Not calibrated, or coil pairs mixed. Calibrate again after any motor wiring change |
| `the base node does not answer` | F5 blown, base node not flashed |
| `the joint locks did not follow the command` | Stop still latched, or F4 blown |
| Homing magnet not found | Arm not near the parked pose, or magnet upside down |
