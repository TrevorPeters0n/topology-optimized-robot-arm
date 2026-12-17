"""docs/print_list.md from exports/print_parts.json (geometry) and exports/print_times.json (OrcaSlicer)."""
import json
from pathlib import Path
A = Path(__file__).resolve().parents[1]; J = lambda p: json.loads((A / p).read_text()); R, T = J("exports/print_parts.json"), J("exports/print_times.json")
hm = lambda s: f"{int(s // 3600)} h {int(s % 3600 // 60):02d} min"
UP = dict(base_body="as modelled, plate down", base_deck="flat face down, bearing tube up", spindle="flange down", clamp_plate="nut pockets down", ring_pulley_160T="top face down", j2_input_plate="flat", j3_input_plate="flat", j2_input_cap="outer face down, posts up", j3_input_cap="outer face down, posts up",
    lock_wheel="flat", lock_spring="flat", lock_hub_j2="flat", lock_hub_j3="flat", j4_pulley_128T="pulley down, trunnion up", wrist_body="rear face down, bearing bore up", wrist_retainer="flat", outer_spacer="on end", roll_retainer="flat", roll_hub_80T="pulley down, shaft up", gripper_frame="flange down", pinion="flat", jaw="rack down, finger up",
    control_box_tray="floor down", control_box_lid="top face down", estop_pod="top face down, open end up", estop_plate="flat", turret="ring-pulley flange down, gearbox roof up", upper_a="flat, outer face up", upper_b="flat, outer face up", forearm="bearing side down, coupling side up")
tot = sum(T[r["name"]]["seconds"] * r["qty"] for r in R); g = sum(T[r["name"]]["grams"] * r["qty"] for r in R)
L = [f"# Print list\n\n{sum(r['qty'] for r in R)} pieces, **{tot / 3600:.0f} h** and **{g / 1000:.2f} kg** on one printer. Times and grams come from slicing every STL with OrcaSlicer 2.3.2 (P1S, 0.4 mm nozzle, Generic ABS, the settings below). "
     f"Nine parts need the P1S; the rest also fit the Voron 0.2, which can run in parallel: {hm(sum(T[r['name']]['seconds'] * r['qty'] for r in R if r['printer'] != 'P1S'))} of the total.\n",
     "**Material:** ABS everywhere, except the two `lock_spring` rings in TPU 95A. Enclosure closed, 100 °C plate, cool down slowly. The STL files in `exports/stl` already stand in the right direction: do not rotate them, the strength check assumes these layer directions.\n",
     "**Shrinkage:** print `outer_spacer` and `clamp_plate` first. If the 25 mm or 37 mm bearing fits are tight or loose by more than 0.1 mm, set the filament shrinkage in the slicer before the long prints.\n",
     "**Order:** check the purchased parts against `hardware_checklist.md` before printing anything marked †.\n",
     "| Part | Qty | Size [mm] | Printer | Orientation | Walls / infill | Support | Time each | Filament |\n|---|---|---|---|---|---|---|---|---|"]
D = {"turret", "upper_a", "upper_b", "forearm", "j2_input_plate", "j3_input_plate", "j2_input_cap", "j3_input_cap", "lock_hub_j2", "lock_hub_j3", "gripper_frame", "control_box_tray"}
for r in sorted(R, key=lambda r: -T[r["name"]]["seconds"]):
    t = T[r["name"]]; L.append(f"| `{r['name']}`{' †' if r['name'] in D else ''} | {r['qty']} | {' × '.join(f'{v:.0f}' for v in r['size'])} | {r['printer']} | {UP[r['name']]} | {r['walls']} / {r['infill']} % | {r['support']} | {hm(t['seconds'])} | {t['grams']:.0f} g |")
L.append("\nGear teeth (`ring_pulley_160T`, `j4_pulley_128T`, `roll_hub_80T`) use 0.12 mm layers; everything else 0.20 mm. `pinion` can also be printed in tough resin.\n\n![](img/prints_a.png)\n\n![](img/prints_b.png)\n")
(A / "docs/print_list.md").write_text("\n".join(L), encoding="utf8"); print(f"{tot / 3600:.1f} h {g:.0f} g")
