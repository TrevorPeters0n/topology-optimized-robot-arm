# Topology-optimised robot arm

A 5-axis, 610 mm bench arm with topology-optimised ABS links, a 1 kg payload (gripper included), closed-loop NEMA 17 steppers on a CAN bus and a Python control program with a live 3D view.

![](arm/docs/img/hero.png)

> **Status: design and simulation only.** Nothing has been printed, bought or powered yet. All numbers are calculations, simulations or catalogue values. Read [what is checked and what is not](arm/docs/report.pdf) (section 11) before you spend money on it.

| | |
|---|---|
| Reach | 610 mm, shoulder axis to tool point |
| Payload | 1.0 kg with the 0.2 kg gripper |
| Joints | base, shoulder, elbow, wrist pitch, wrist roll |
| Lowest safety factor of a link | 3.8 |
| Tip sag from the payload | 2.75 mm (the target was 2 mm; the control program can correct for it) |
| Parts | about $834 without shipping or filament |
| Printing | 33 pieces, about 107 h, on a 256 mm printer |

**Start with [the design report](arm/docs/report.pdf)**: 25 pages with the derivations, the optimisation, stress results, electronics and software.

![](arm/docs/img/gui_play.png)

## Try it without hardware

You need Windows and Python 3.12.

```powershell
python -m venv .venv
```
```powershell
.\.venv\Scripts\pip install -r requirements.txt
```
```powershell
.\.venv\Scripts\python.exe arm\software\gui.py
```

This opens the simulated arm: enable the motors, home, jog joints or the tool, teach points, play them back, press E-stop.

| Option | What it does |
|---|---|
| (none) | Simulation |
| `--backend emulated` | The real CAN code against emulated drives |
| `--backend can --interface gs_usb` | The real arm through a CANable adapter |

### Make it a desktop app

```powershell
powershell -ExecutionPolicy Bypass -File .\arm\software\app\build_app.ps1
```

This builds `dist\Robot Arm\Robot Arm.exe` and puts a shortcut on the desktop. The app needs no Python. It carries its own copy of the dimensions, so run the script again after a change.

## Build it

1. [hardware_checklist.md](arm/docs/hardware_checklist.md): order five parts first and measure them
2. [BOM.md](arm/docs/BOM.md) (or [bom.csv](arm/docs/bom.csv)): parts, suppliers and prices
3. [print_list.md](arm/docs/print_list.md): material, orientation and time; files in `arm/exports/stl`
4. [assembly_guide.md](arm/docs/assembly_guide.md)
5. [bring_up_guide.md](arm/electronics/bring_up_guide.md): first power to first move

**Safety.** The control box contains mains voltage, and the arm can pinch and fall. The E-stop is a hobby design and is not certified. Build and use it at your own risk.

## Change it

Every dimension lives in [arm_params.py](arm/arm_params.py). After a change:

```powershell
cd arm\cad; ..\..\.venv\Scripts\python.exe build_all.py
```

That rebuilds STL, STEP, masses, URDF and the assembly (about 5 minutes). If an interface on an optimised link moved, rerun the link as well: `topo/make_setups.py`, `topo/run_topo.sh`, `cad/merge.py`, `analysis/fea_check.py`. The optimiser is [Topology Optimizer](https://github.com/TrevorPeters0n/topology-optimizer) (NVIDIA GPU needed). Clone it beside this project as `Topology Optimizer`, or set `TOPOPT_CLI` to its `topopt_cli.exe`.

| Folder | Content |
|---|---|
| `arm/analysis` | Sizing, load cases, finite-element check, collision check |
| `arm/cad` | Parts, links, assembly, merge, slicing, figures |
| `arm/topo` | Optimiser setups, logs, merged links, volume-fraction sweep |
| `arm/electronics` | Wiring harness, block diagram, power and safety, CAN protocol, bring-up |
| `arm/software` | GUI, kinematics, motion, CAN driver, emulator, ESP32 firmware, tests, desktop app |
| `arm/urdf` | URDF and meshes |
| `arm/docs` | Report, decisions, BOM, print list, assembly |
| `arm/exports` | STL, STEP, renders |

Tests: `cd arm\software; ..\..\.venv\Scripts\python.exe -m pytest` (about 3 minutes).

## License

[MIT](LICENSE). Designed and written with Claude, Anthropic's AI model.
