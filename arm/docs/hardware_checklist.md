# Hardware checklist: measure before you print

StepperOnline blocks automated page reads, so the drawing dimensions below are typical catalogue values, not confirmed ones.
Each one lives in `arm_params.py` with a `VERIFY` tag. Measure the part, change the number, run `python cad/build_all.py`, then print.

**Order the two gearboxes, the two flange couplings, one SERVO42D and one lock solenoid first.** Everything else can wait until these are measured.

## Dimensions that change printed parts

| Part | Measure | Value used | Where in `arm_params.py` | Printed parts affected |
|---|---|---|---|---|
| EG23-G50-D8 | Output pilot Ø and height | 40 × 3 mm | `EG23.pilot_d`, `pilot_h` | turret |
| | Output bolt circle and thread | 52 mm, M5 | `EG23.bolt_circle`, `bolt` | turret |
| | Body length | 89.5 mm (listed) | `EG23.length` | J2 module plate |
| | Input shaft Ø and flange | 8 mm, NEMA 23 pattern (47.14 mm) | `EG23.in_*` | J2 module plate, lock hub |
| EG17-G50 | Output pilot Ø and height | 26 × 2 mm | `EG17.pilot_d`, `pilot_h` | upper arm |
| | Output bolt circle and thread | 34 mm, M4 | `EG17.bolt_circle`, `bolt` | upper arm |
| 14 mm flange coupling | Flange Ø, thickness, bolt circle, hub Ø | 47 × 6, BC 36, Ø25 | `CPL14` | upper arm |
| 8 mm flange coupling | Same | 31 × 4, BC 23, Ø15 | `CPL8` | forearm |
| SERVO42D | Height behind the motor with the screen | 17 mm | `DRIVER_LEN` | clearances |
| DS3218 | Ear holes | 49.5 × 10 mm | `cad/parts.py`, `gripper_frame` | gripper frame |
| DS3218 | Spline Ø | 5.9 mm bore in the pinion | `cad/parts.py`, `pinion` | pinion. If the printed spline slips, screw the pinion to the metal horn supplied with the servo |
| JF-0530B | Body, plunger travel | 30 × 16 × 15, 10 mm | `cad/parts.py` | J2, J3 module caps |

## Forces and stiffnesses that the analysis assumes

| Test | How | Expect | If it fails |
|---|---|---|---|
| Solenoid pull at 24 V, 6 mm gap | Luggage scale | > 2.5 N. Sellers list 2.5 N and 5 N for the same part number | Softer lock spring, or JF-0630 |
| Lock spring force, pin out | Same | 1.0-1.5 N | Trim the spring |
| TPU lock ring twist | 100 g on a 100 mm arm on the hub | ≈1 N·m/rad (J2): the arm end drops ≈10 mm | Change infill |
| Relay hold-up time | Scope or a phone at 240 fps on the drive screens | 0.2-0.5 s | Change C1 |
| Servo current at a 30 N squeeze | Kitchen scale between the jaws | note the INA219 value | Sets the GUI's grip limit |
| **Tip sag under 1 kg** | Dial gauge, arm horizontal | about 2.75 mm (`docs/report.pdf` section 7) | Enter the measured stiffness in `compliance.py` |

## Gearbox backlash
≤ 20 arcmin is the catalogue limit. Gravity holds J2 and J3 against one side in normal poses. With the upper arm near vertical the load changes sign and the tip can shift by up to 0.33° × 300 mm ≈ 1.7 mm.
