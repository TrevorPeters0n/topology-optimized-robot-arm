# Print list

33 pieces, **107 h** and **2.24 kg** on one printer. Times and grams come from slicing every STL with OrcaSlicer 2.3.2 (P1S, 0.4 mm nozzle, Generic ABS, the settings below). Nine parts need the P1S; the rest also fit the Voron 0.2, which can run in parallel: 35 h 07 min of the total.

**Material:** ABS everywhere, except the two `lock_spring` rings in TPU 95A. Enclosure closed, 100 °C plate, cool down slowly. The STL files in `exports/stl` already stand in the right direction: do not rotate them, the strength check assumes these layer directions.

**Shrinkage:** print `outer_spacer` and `clamp_plate` first. If the 25 mm or 37 mm bearing fits are tight or loose by more than 0.1 mm, set the filament shrinkage in the slicer before the long prints.

**Order:** check the purchased parts against `hardware_checklist.md` before printing anything marked †.

| Part | Qty | Size [mm] | Printer | Orientation | Walls / infill | Support | Time each | Filament |
|---|---|---|---|---|---|---|---|---|
| `turret` † | 1 | 104 × 96 × 150 | P1S | ring-pulley flange down, gearbox roof up | 6 / 100 % | yes | 15 h 02 min | 411 g |
| `base_body` | 1 | 190 × 170 × 94 | P1S | as modelled, plate down | 4 / 30 % | yes, belt window | 13 h 30 min | 301 g |
| `forearm` † | 1 | 76 × 232 × 80 | P1S | bearing side down, coupling side up | 6 / 100 % | yes | 11 h 01 min | 203 g |
| `control_box_tray` † | 1 | 244 × 206 × 62 | P1S | floor down | 3 / 20 % | no | 9 h 49 min | 247 g |
| `upper_a` † | 1 | 91 × 181 × 26 | P1S | flat, outer face up | 6 / 100 % | yes | 7 h 39 min | 196 g |
| `upper_b` † | 1 | 92 × 187 × 26 | P1S | flat, outer face up | 6 / 100 % | yes | 7 h 20 min | 151 g |
| `j4_pulley_128T` | 1 | 83 × 83 × 25 | Voron 0.2 or P1S | pulley down, trunnion up | 5 / 60 % | yes, under the pulley | 4 h 18 min | 41 g |
| `ring_pulley_160T` | 1 | 104 × 104 × 20 | Voron 0.2 or P1S | top face down | 4 / 50 % | no | 3 h 59 min | 39 g |
| `wrist_body` | 1 | 93 × 44 × 57 | Voron 0.2 or P1S | rear face down, bearing bore up | 4 / 50 % | yes | 3 h 52 min | 63 g |
| `gripper_frame` † | 1 | 64 × 88 × 57 | Voron 0.2 or P1S | flange down | 4 / 50 % | yes | 3 h 43 min | 57 g |
| `spindle` | 1 | 66 × 66 × 82 | Voron 0.2 or P1S | flange down | 6 / 100 % | no | 3 h 42 min | 87 g |
| `base_deck` | 1 | 92 × 138 × 36 | P1S | flat face down, bearing tube up | 4 / 40 % | no | 3 h 02 min | 58 g |
| `control_box_lid` | 1 | 244 × 206 × 6 | P1S | top face down | 3 / 20 % | no | 2 h 58 min | 95 g |
| `j3_input_cap` † | 1 | 110 × 61 × 40 | Voron 0.2 or P1S | outer face down, posts up | 4 / 40 % | small, lock pocket | 2 h 33 min | 45 g |
| `j2_input_cap` † | 1 | 109 × 58 × 40 | Voron 0.2 or P1S | outer face down, posts up | 4 / 40 % | small, lock pocket | 2 h 24 min | 41 g |
| `roll_hub_80T` | 1 | 53 × 53 × 37 | Voron 0.2 or P1S | pulley down, shaft up | 5 / 100 % | no | 2 h 00 min | 25 g |
| `estop_pod` | 1 | 72 × 72 × 52 | Voron 0.2 or P1S | top face down, open end up | 3 / 30 % | no | 1 h 44 min | 51 g |
| `j2_input_plate` † | 1 | 123 × 60 × 6 | P1S | flat | 4 / 40 % | no | 1 h 13 min | 23 g |
| `j3_input_plate` † | 1 | 113 × 61 × 6 | Voron 0.2 or P1S | flat | 4 / 40 % | no | 1 h 12 min | 22 g |
| `jaw` | 2 | 48 × 42 × 49 | Voron 0.2 or P1S | rack down, finger up | 4 / 100 % | yes, under the rod guides | 0 h 48 min | 16 g |
| `clamp_plate` | 1 | 50 × 50 × 9 | Voron 0.2 or P1S | nut pockets down | 5 / 60 % | no | 0 h 40 min | 11 g |
| `estop_plate` | 1 | 65 × 65 × 3 | Voron 0.2 or P1S | flat | 3 / 40 % | no | 0 h 28 min | 9 g |
| `lock_wheel` | 2 | 50 × 50 × 8 | Voron 0.2 or P1S | flat | 6 / 100 % | no | 0 h 24 min | 5 g |
| `lock_spring` | 2 | 32 × 32 × 8 | Voron 0.2 or P1S | flat | 3 / 100 % | no | 0 h 23 min | 3 g |
| `lock_hub_j3` † | 1 | 26 × 26 × 8 | Voron 0.2 or P1S | flat | 6 / 100 % | no | 0 h 13 min | 2 g |
| `wrist_retainer` | 1 | 44 × 44 × 2 | Voron 0.2 or P1S | flat | 4 / 100 % | no | 0 h 13 min | 2 g |
| `roll_retainer` | 1 | 29 × 29 × 4 | Voron 0.2 or P1S | flat | 4 / 100 % | no | 0 h 12 min | 2 g |
| `lock_hub_j2` † | 1 | 26 × 26 × 8 | Voron 0.2 or P1S | flat | 6 / 100 % | no | 0 h 12 min | 2 g |
| `pinion` | 1 | 20 × 20 × 8 | Voron 0.2 or P1S | flat | 6 / 100 % | no | 0 h 12 min | 2 g |
| `outer_spacer` | 1 | 37 × 37 × 10 | Voron 0.2 or P1S | on end | 4 / 100 % | no | 0 h 10 min | 2 g |

Gear teeth (`ring_pulley_160T`, `j4_pulley_128T`, `roll_hub_80T`) use 0.12 mm layers; everything else 0.20 mm. `pinion` can also be printed in tough resin.

![](img/prints_a.png)

![](img/prints_b.png)
