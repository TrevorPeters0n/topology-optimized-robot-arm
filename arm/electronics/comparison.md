# Electronics: options compared

## 1. Motor control

| | **(a) MKS SERVO42D CAN + USB-CAN** | (b) TMC5160 drivers + Teensy / ESP32 | (c) BTT Octopus Pro + Klipper |
|---|---|---|---|
| Coordinated motion | PC plans the move. All five drives start on one broadcast frame and stream targets at 50 Hz. Coordination is good to about one 20 ms frame | Best: one MCU steps every axis from one timer | Very good, but built for printer kinematics. A 5-axis arm needs a custom Klipper kinematics module or the generic manual-stepper route |
| Lost-step protection | **Closed loop: 14-bit encoder on each motor, stall and position-error trip** | None built in. StallGuard is a hint, not a position. Five encoders would be extra | None built in. Encoder support is only a monitor |
| Wiring | **4 bus wires + the motor supply, daisy-chained up the arm** | 4 motor wires per axis from the box: 20 wires through J1, plus 5 sensor cables | Same as (b) |
| Cost of drives and control (5 axes) | $115-135 drives + $38 USB-CAN = **≈$165** | ≈$30 MCU board + ≈$120-150 drivers + PCB or carrier ≈ **$180** | $80 board + ≈$120-150 drivers + a Raspberry Pi ≈ **$250** |
| Python GUI | **Direct: `python-can` from the laptop** | Own serial protocol and own real-time firmware | HTTP through Moonraker. Easy commands, slow live control |
| Custom firmware | One small helper board (E-stop, locks, relay, gripper) | All motion firmware | Kinematics module |
| Main weakness | 24 V limit, vendor documentation quality, position lost at power-off | Most work, most wires | Wrong tool for teach-and-play |

**Choice: (a).** The arm has two joints that lift a load against gravity, so knowing about a lost step matters more than
the last bit of path accuracy. It is also the only option where the wiring through the J1 bore stays thin.

**What (a) gives up.** The five drives run their own clocks, so a straight line is followed through 20 ms targets rather than one hardware timer.
In the emulator the tool stays well inside the mechanical deflection of the arm (see `software/tests/test_can.py`).

Prices were read on 2026-12-17: SERVO42D CAN [$22.89-23.99](https://www.aliexpress.com/item/1005005593922187.html) to [$27.07](https://abra-electronics.com);
CANable 2.0 $29.95 + $7.99 shipping; Octopus Pro $79.99; four TMC5160T about $119.52, eight drivers $179.56.
The manual is [MKS SERVO42D/57D CAN V1.0.9](https://github.com/makerbase-motor/MKS-SERVO42D-57D).

## 2. Knowing the joint angle after power-up

The SERVO42D counts motor turns only while it has power, so the arm must find itself after every power loss, including each E-stop.

| | Home switch per joint | Absolute encoder on each joint output (MT6701 / AS5048A) |
|---|---|---|
| After power-up | 30-60 s homing sweep | Ready at once |
| Sees gearbox backlash and belt stretch | No | Yes, about 0.1-0.35° with AS5048A-class parts |
| Extra parts | 5 hall sensors + 5 magnets, **≈$10** | 5 encoder boards + magnets on each axis centre + 2-3 more CAN nodes, ≈$60-90 |
| Space | One 4 mm pocket | Needs the end of every joint axis. J1 is a cable bore, and J2 and J3 end in gearbox shafts |
| Reads directly into the drive | **Yes, on its IN_1 input** | No |

**Choice: hall sensor + magnet per joint.** The arm is parked in a known pose, the locks hold it there, and homing takes less than a minute.
The encoder's one real benefit is seeing the gearbox backlash, and gravity already holds J2 and J3 against one side of it.
CAN IDs 0x22-0x24 are kept free so output encoders can be added on J2 and J3 later.

The homing routine crosses each magnet slowly in both directions and averages the edges. That cancels the sensor's hysteresis and the polling delay: the emulator shows under 0.1° error.

## 3. Gripper actuator

| | **Digital servo (DS3218 class) + rack and pinion** | Small stepper + lead screw | DC gearmotor + current limit |
|---|---|---|---|
| Mass | 60-67 g | 130 g + screw | 60-90 g |
| Holds without power | Partly (gear friction) | Yes | Partly |
| Driver | One PWM pin | A sixth SERVO42D or driver | H-bridge + encoder |
| Force control | Through supply current (INA219) | Through phase current | Through current |
| Cost | ≈$15-28 | ≈$40 | ≈$25 |

**Choice: servo.** Every gram at the gripper costs 6 N·mm at the shoulder. At 5 V the servo gives far more than the ≈26 N needed to hold 0.8 kg, so the base node limits the current.
The base node in the control box drives it over three wires, so no electronics ride on the forearm.
