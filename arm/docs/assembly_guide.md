# Assembly guide

Read `hardware_checklist.md` first: measure the gearboxes and couplings before printing the links.
Tools: 1.5-5 mm hex keys (4 mm ball-end, ≥ 200 mm long), soldering iron with insert tips, dial gauge, hacksaw and file for the shafts, medium threadlocker.

**General rules**
- Set heat-set inserts first, with the part cold: M3 and M4 where the table in each step says so.
- Put medium threadlocker on every metal-to-metal set screw. Keep it off the ABS: it cracks it.
- Do not force a bearing in. If it needs more than thumb pressure and a light tap, scrape the bore.
- File a 0.5 mm flat on each shaft under every set screw.

## 1. Base and J1

![](img/ex_base.png)
![](img/sec_base.png)

1. Set 4 M4 inserts in the deck posts of `base_body`.
2. Press the **lower 32008X cup** up into the base from below, the wide opening facing down. Press the **upper cup** in from the top, the wide opening facing up. This back-to-back ("O") arrangement resists tipping best.
3. Cut the 8 mm shaft: one piece 68 mm (J1 countershaft), one 67 mm (J2 stub).
4. Press two 608 bearings into `base_deck`, slide in the countershaft, then the 60T pulley and above it the 20T pulley. Leave the set screws loose.
5. Bolt the J1 motor under the deck with 4 M3×12 and fit its 20T pulley. Loop the 200 mm belt. Slide the motor in its slots until the belt gives about 2 mm under a light finger, then tighten.
6. Rest the deck on its posts with 4 M4×16, finger tight.
7. Fasten `ring_pulley_160T` under the turret with 6 M4×14 countersunk screws into the turret's inserts. The magnet (Ø6×3) goes in its pocket, flush, glued.
8. Grease the bearings. Drop the `spindle` with the upper cone on it into the base, then put the lower cone on from below.
9. Hold `clamp_plate` underneath with six M5 nuts in its pockets. Place the turret on the spindle and run six **M5×120** screws down through turret, spindle and plate.
10. **Set the preload.** Tighten the six screws a little at a time, in a star pattern. Stop when you can feel no rock at the top of the turret and it still turns with a light, even drag. A quarter turn more is too much for a printed spindle. Check again after a day: ABS settles.
11. Loop the 400 mm belt over the ring pulley and the countershaft, slide the deck outward to tension it, tighten the deck. Align the two upper pulleys by eye, then lock their set screws.

## 2. J2: gearbox, belt and lock

![](img/ex_shoulder.png)
![](img/sec_shoulder.png)

1. Slide the EG23-G50 into the turret from the back and fasten it through the front wall with 4 M5×12. The heads sit in the counterbores, so nothing touches the upper arm.
2. Fix the 8 mm stub in the gearbox's input clamp. It should stand 45 mm proud of the input face.
3. Bolt the J2 motor to `j2_input_plate` (4 M3×10, loose). Place the plate on the gearbox.
4. On the stub, in this order: 40T pulley, then the lock hub. Tighten the hub's set screw (M4×6, self-tapped in the 3.3 mm hole) onto a flat **now**: the next two parts cover it. Then slide on the TPU ring and the lock wheel.
5. Fit the 20T motor pulley and the 200 mm belt.
6. Slide the solenoid with its spring and the 6×16 pin into `j2_input_cap`. The pin must slide freely in its 6.1 mm hole: ream it if needed. Screw the solenoid down with 2 M3×8.
7. Press the 608 into the cap, place the cap over the stub, and run 4 **M5×50** through cap and plate into the gearbox.
8. Tension the belt with the motor slots.
9. **Test the lock by hand.** The pin snaps into a slot when you let go of the plunger, and the wheel then stops dead apart from the soft give of the rubber.

## 3. Upper arm and J3

![](img/ex_elbow.png)
![](img/sec_elbow.png)

1. Join `upper_a` and `upper_b`: two Ø4×12 dowels, then 4 M5×25 with nuts through the windows. The joint face must close with no visible gap. File the dowel holes, not the face.
2. Glue the J2 homing magnet in its pocket.
3. Put 4 M5 nuts in the hex pockets on the inner side, then bolt on the **14 mm coupling** with 4 M5×25.
4. Fasten the EG17-G50 with 4 M4×12 countersunk screws from the inside of the arm.
5. Build the J3 module like J2. Differences: `j3_input_plate` goes on the gearbox first with 4 M3×10 countersunk; the stub is 5 mm; the bearing is a 625; four M4×45 clamp cap and plate, with nuts in the back of the plate.
6. Slide the 14 mm coupling onto the J2 shaft and lock it through the two access holes. Keep a **1-2 mm gap** between the turret and the arm.

## 4. Forearm and J4

![](img/ex_fore.png)
![](img/sec_wrist.png)

1. Clear all support from the bearing seats. Press in the 6806 (pulley side) and the 608 (far side).
2. Bolt the 8 mm coupling into the round hub with 4 M4×16 and nuts. Glue the J3 magnet.
3. Put the J4 motor in from the inside with 4 M3×10, and fit the 16T pulley.
4. Set 4 M4 inserts in the wrist body. Place the wrist in the fork. Push `j4_pulley_128T` through the 6806 into the wrist and fasten it with 4 M4×25.
5. Drop an M8 nut into the slot in the wrist body and run the M8×45 through the 608 into it. It only needs to remove the side play: snug, with threadlocker.
6. Fit the 380 mm belt and tension it with the motor slots.

## 5. Wrist roll and gripper

![](img/ex_wrist.png)

1. Set 4 M3 inserts in the front of the wrist body and 4 in the flange of `roll_hub_80T`.
2. Glue 4 M3 nuts into `roll_retainer` and drop it into the wrist bore first, nuts to the back. It cannot go in later. Then follow: 6805, `outer_spacer`, 6805. Close with `wrist_retainer` and 4 M3×10.
3. Put the 200 mm × 6 mm belt around the hub **before** you push the hub through the two bearings. It cannot go on later.
4. Push the hub in, line up its four inner holes with the retainer and run in 4 M3×35. Tighten until the roll has no play but still turns freely.
5. Bolt the pancake motor up with its 16T pulley and tension the belt.
6. Bolt the bare gripper frame to the hub with 4 M3×10. The hex key goes in through the four holes in the front plate. The servo and rods cover these screws later.
7. Load the servo from the front (4 M3×16, self-tapping into the 3.3 mm holes). Connect it, move the gripper slider in the GUI to 50 %, then push on the pinion and fix it with the servo's own screw.
8. Slide each jaw onto the two 6 mm rods and mesh both racks with the pinion at the same moment, so that the jaws are symmetric. Glue 2 mm rubber on the jaw faces.

## 6. Wiring

Follow `electronics/out/harness_*.svg`, `electronics/out/wire_list.csv` and `electronics/bring_up_guide.md`.

- Pull the arm bundle up through the 18 mm spindle bore **before** you connect anything. Leave a loose 150 mm loop inside the turret. J1 turns ±170° and the bundle twists with it.
- Leave a loop at J2, J3 and J4 as well: about 80 mm of slack each, held 40 mm either side of the axis.
- Seat each hall sensor flush in its slot, marked face toward the magnet.

## 7. Control box

![](../exports/renders/control_box_open.png)

1. The mains side (left corner) is walled off. **Nobody works on it with the plug in.** Crimp, do not solder, the mains terminals. Earth goes to the supply case first.
2. Screw the supply down from below. Check its screw positions first: they are marked VERIFY.
3. Place the E-stop pod on your side of the bench, outside the arm's reach (≥ 650 mm from the J1 axis).

## 8. Bolt it down

Use all four M6 bolts into the bench. With 1 kg at full reach the arm tries to tip with about 15 N·m. A free-standing base would fall over.
