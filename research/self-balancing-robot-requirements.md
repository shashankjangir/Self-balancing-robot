# Two-wheel self-balancing robot: hardware and software requirements

Prepared by BackendBot, 8 November 2026 (India time). Manufacturer documentation checked on that date. This is a design checklist, not a tested bill of materials or permission to operate hardware.

## Scope and assumptions

Build a small indoor two-wheel robot with an ESP32-class controller, two independent brushed geared motors, wheel encoders, a six-axis IMU and a battery. Start with USB serial logging and local controls. No server, cloud account, phone app, camera or Raspberry Pi is required.

Provisional design envelope: 0.5–1.5 kg total mass and 65–80 mm wheels. These are planning assumptions, not supported payload or performance claims. Test on a clear floor with a catch frame, not near a table edge. Final motor torque, gear ratio, battery capacity, chassis dimensions and controller gains depend on measured mass, wheel diameter, centre-of-mass height, inertia, traction and desired recovery behaviour.

Balance-only keeps the body upright but can drift across the floor. Hold-position additionally needs encoder-derived speed and position feedback. Encoders are included in this baseline even though an initial balance-only experiment can run without them. Encoders cannot detect ground slip; accurate long-term location would require external sensing.

The folder initially contained README.md ('pid control') and Git metadata. No applicable AGENTS.md was found in the project or C:\ root. This report is the only intended change; no existing code, calibration, fixtures, exports or configurations need migration.

## Required hardware checklist

Quantities are for one robot. Named parts are documented reference candidates, not a final purchase list.

| Qty | Item | Requirement / selection condition |
|---|---|---|
| 1 | ESP32 development board | Reference: ESP32-DevKitC V4 with WROOM module. USB programming, accessible GPIO, adequate regulated power and documented schematic. Use 3.3 V signals. [S1, S2] |
| 2 | Matched DC gearmotors with quadrature encoders | Reference: Pololu 25D MP 12 V, 47:1, #4865. Check loaded speed, current, backlash and acceleration before final selection. [S3] |
| 2 | Bidirectional motor-driver carriers | Reference: Pololu TB9051FTG #2997, one per wheel. Both wheels must reverse independently. [S4, S5] |
| 1 | Six-axis IMU breakout | Reference sensor: TDK ICM-42688-P. Choose a documented breakout with 3.3 V-compatible SPI or I2C and an accessible data-ready pin; verify the breakout schematic separately. No magnetometer required for pitch balance. [S6] |
| 2 | Identical rubber wheels | Matching diameter, grip and secure hubs; compatible with the selected motor shaft. Avoid loose press fits. |
| 2 + 2 | Motor brackets and hubs | Rigid mounting and matching shaft geometry; respect the motor manufacturer's screw-depth limits. |
| 1 set | Chassis, plates, spacers and fasteners | Rigid, square wheel alignment; adjustable battery location; protective guards/catch rails and no normal third contact point. |
| 1 | Assembled battery pack | Reference starting option: standard 2S LiPo, 7.4 V nominal, 8.4 V fully charged; provisional 1500–2200 mAh. Require documented discharge capability, connector, cell limits and handling instructions. [S10] |
| 1 | Matching balance charger and its power supply | Must support the exact battery chemistry and cell count; main lead, balance connection and adapters as required. A charger may need a separate input supply. [S10] |
| 1 | Regulated 5 V buck supply | Input range must cover the pack from full charge to planned cutoff, including load sag. Provisional output rating at least 1 A, verified thermally and for transient response. Powers board input, encoder supplies and driver logic. |
| 1 set | Signal-level conversion | At least six 5 V-to-3.3 V channels: four encoder signals plus two driver DIAG signals. Two SN74LVC125A buffers at 3.3 V provide eight channels; use suitable breakout boards, decoupling and defined unused inputs/enables. [S7] |
| 1 set | Voltage/current monitoring | Battery voltage divider, RC filtering and input protection sized for worst-case voltage and ADC limits; provision both drivers' current-monitor outputs with protected ADC inputs. Calibrate against instruments. |
| 1 each | Main switch and accessible motor emergency disconnect | DC-rated for expected fault/startup current. Motor disconnect must work independently of firmware; retaining logic power for diagnostics is useful. |
| 1 set | Fuse, holder and reverse-polarity protection | Fuse near battery positive, selected against wire/connector ratings and measured surge duration. Driver-board protection does not protect every supply branch. |
| 1 set | Power distribution, wire and locking connectors | Size by current, length, voltage drop and temperature; strain relief and insulated terminals. Do not carry motor current through a solderless breadboard or MCU header. |
| 1 set | Decoupling and suppression components | Bulk electrolytic near driver supply, local ceramic bypassing, motor suppression per manufacturer guidance; capacitance/voltage ratings selected after transient measurements. [S9] |
| 1 each | Arm/disarm control and status indicator | Physical button and LED, possibly the board LED if accessible; arming must be explicit. |
| 1 | USB data cable | Correct connector, data-capable, with a safe power arrangement for battery-powered logging. |
| 1 | Catch frame / raised-wheel stand | Secure restraint for first tests, with accessible disconnect and fingers clear of wheels. |

### Motor, driver and battery compatibility

**Documented motor reference:** #4865 is rated 12 V, approximately 170 RPM unloaded at that voltage, with 1.8 A extrapolated stall current and 6.4 kg·cm extrapolated stall torque. It has a 4 mm D shaft. Its encoder needs 3.5–20 V and produces outputs approximately equal to its supply; feed it 5 V and level-shift A/B. Counting all edges gives 48 counts per motor revolution; output counts use the exact gearbox ratio, approximately 2249 counts/revolution here. Stall values are not usable continuous ratings: Pololu advises generally staying at or below 25% of stall current and observing gearbox torque limits. [S3]

**Documented driver reference:** #2997 accepts 4.5–28 V motor power, requires a regulated 5 V logic supply, and is rated about 2.6 A continuous under the vendor's thermal conditions. DIAG is pulled up to 5 V on this carrier: level-shift it. The built-in typical 6.5 A chopping threshold is far above this motor's stall current and cannot protect its windings from sustained overload. Its current monitor is inaccurate during braking and at low currents; use it as a characterised protection signal, not precision torque measurement. [S4]

Toshiba specifies a 1.75 V minimum high input, supporting 3.3 V controller outputs with checked loading. Preserve default-disabled enable behaviour, pull ENB low as appropriate, and control EN so reset disables the bridge. PWM belongs on PWM1/PWM2 for drive/brake operation; do not apply ultrasonic PWM to EN/ENB. Insert the specified brake state during direction reversal. [S5]

**Engineering selection, still conditional:** a 2S pack stays below the 12 V motor rating and within driver voltage limits, avoiding motor overvoltage. Undervolting reduces torque and speed. First-order estimates at 8.4 V are about 119 RPM unloaded and 1.26 A stall per motor; these scale nominal specifications by voltage and are not measurements. A 70 mm wheel would then have about 0.44 m/s unloaded surface speed, with less under load and at low battery. If recovery is too slow, reconsider gearing/motor/pack together; do not simply increase battery voltage.

For this reference pair, specify a pack and distribution path initially capable of at least 5 A continuous and 10 A short pulses, subject to actual surge/reversal measurements. These are provisional component-selection margins, not predicted operating current. Reversal against back-EMF can draw more than a stationary-start estimate. Recalculate everything if motors change; especially do not substitute the higher-current HP variant without rechecking the entire power chain.

Calculate wheel speed using v = pi × diameter × RPM / 60. Use loaded motor curves at the actual supply voltage. Per-wheel translational torque is roughly mass × acceleration × wheel radius / 2 before rotational inertia, body pitch dynamics, friction and losses; that expression alone cannot establish balancing feasibility. Choose sustained operating points well below stall, with thermal and recovery headroom. Runtime in hours is approximately usable pack Ah / measured average battery A; capacity also adds mass. Do not treat the manufacturer's C-rating alone as validation of the assembled wiring.

### Mechanical and wiring requirements

- Place the combined centre of mass above the wheel axle for an inverted-pendulum design, centred laterally and near the axle vertically in side view when upright. Provide adjustment rather than assuming the geometric vertical is the zero-torque balance angle. A taller body changes dynamics; increasing height is not automatically an improvement.
- Mount the IMU rigidly, preferably near the axle/body centreline to reduce translational acceleration contamination. Record axis orientation. Avoid flexible mounting that adds unmeasured delay; isolate vibration at its source.
- Route battery positive through the fuse and main switch into separate motor and regulator branches. Feed driver VIN from the motor branch; feed 5 V logic/encoders/board input from the regulator; feed the IMU/buffers from a verified 3.3 V rail. Connect common ground with motor returns kept out of sensor return paths.
- Keep motor pairs short and twisted, and separated from sensor/encoder wires. Use short SPI/I2C wiring, correct 3.3 V pull-ups for I2C and a decoupled logic supply.
- Respect the exact development board's power scheme. Espressif says USB, 5 V header and 3.3 V header power are mutually exclusive on DevKitC V4. Do not connect external board power and ordinary USB power simultaneously; use a verified data/ground-only serial arrangement or suitable isolation. [S1]
- Avoid flash pins and boot-strap conflicts. Allocate four encoder inputs, four PWM outputs, enable control, two diagnostic inputs, IMU interface/data-ready, ADC inputs and arm/status signals before buying the board. Shared emergency disable must shut down both bridges. [S2]
- Protect ADC inputs from full battery voltage, current-monitor faults and power-sequencing backfeed. Use ADC1 if retaining future Wi-Fi compatibility on classic ESP32; verify the selected chip's ADC restrictions.
- Account for braking energy and supply overshoot. A bench supply or reverse-protected battery path may not absorb regeneration. Bulk capacitance alone does not guarantee safe clamping: measure the bus, and add an appropriately designed clamp/energy absorber if needed. Pololu documents damaging supply spikes from lead inductance and low-ESR capacitors. [S9]
- Set low-battery warnings and cutoff from the purchased cell manufacturer's limits, allowing for sag and stopping before control authority disappears. Add cell-level monitoring/protection appropriate to the pack; pack voltage alone can hide one depleted cell. A balance charger is not an in-use protection circuit. Secure and protect the pack against impacts; charge disconnected from the robot using the correct chemistry/profile and supervised procedures. [S10]

## Required tools

- Windows computer, editor, Git, USB serial terminal/plotter and vendor development toolchain.
- Multimeter, current-limited adjustable bench supply, soldering iron, solder, flux, cutters, stripper, heat-shrink and suitable crimp tools.
- Screwdrivers/hex keys, ruler/calipers, scale and means of cutting/drilling or printing a rigid chassis; access to fabrication is enough, ownership is unnecessary.
- Oscilloscope access to verify rail transients, PWM and timing before unrestricted battery testing; logic-analyser access for encoder/bus diagnosis is useful. Temperature measurement for motors/drivers/regulator.
- Catch frame, clear floor space and eye protection for fabrication. Never deliberately hold a powered motor at stall to measure it.

## Required software and firmware

### Development environment

Use C/C++ with Espressif ESP-IDF as the reference stack. Install its supported Windows toolchain, USB serial driver if needed, build/flash/monitor tools and an editor; pin the chosen released SDK and board/module version. The official stable pages inspected identified ESP-IDF v6.1, but support and exact APIs must be checked when installing. Arduino-ESP32 is an alternative, not an additional requirement. [S8]

Reuse vendor peripheral drivers: SPI/I2C for IMU, PCNT for quadrature encoders, LEDC or MCPWM for hardware PWM, GPTimer for periodic control scheduling, ADC for monitoring, NVS for versioned calibration, and watchdog/reset diagnostics. Check that any selected IMU library exposes raw data, timestamps, range/filter settings and error reporting; do not assume a generic MPU6050 library supports the ICM-42688-P. [S6, S8]

### Deterministic sensing and control

The following rates and thresholds are **provisional engineering targets**, not manufacturer guarantees or demonstrated robot performance.

1. Start with a 250 Hz balance cycle (4 ms). Use a hardware timer or synchronised data-ready notification to wake a high-priority task; do not perform blocking bus transfers/logging in the interrupt. Timestamp fresh IMU samples, measure elapsed time and record deadline misses. No catch-up bursts using stale measurements. Budget execution below 2 ms and initially target less than 0.2 ms start-time jitter, then verify under logging load.
2. Configure compatible IMU output rate, full-scale ranges and sensor anti-alias filtering; avoid sample clipping. Calibrate gyro bias while stationary, accelerometer offsets/scale where needed, axis/sign mapping and upright trim. Preserve calibration with units, version and integrity checks. [S6]
3. Start with a complementary pitch estimator: integrate the pitch gyro and correct slowly toward gravity-derived accelerometer pitch. Use an atan2 expression consistent with mounting axes and a filter coefficient derived from actual sample time. Acceleration during motion is not gravity; gate/reduce accelerometer correction when its validity is poor. Excess filtering introduces destabilising phase lag. Kalman filtering is optional.
4. Inner balance controller: pitch error drives common wheel effort; gyro rate supplies the damping/derivative measurement. Begin tuning with proportional and derivative action, zero integral; add bounded integral only if required. Limit outputs, lean references and integrator; implement anti-windup and reset integrators on disarm/fault. Explicitly define signs and units.
5. For hold-position, run a slower encoder speed loop, initially 25–50 Hz, producing a bounded lean setpoint for the balance loop. Add a still-slower position loop, initially 5–10 Hz, producing the speed target. Do not let an independent wheel-speed PID override the balancing effort. Tune inner to outer, one loop at a time.
6. Compute average wheel travel for forward displacement and wheel difference for heading/yaw correction. Handle mirrored motor/encoder signs, count overflow, atomic reads and low-speed quantisation. Verify the count convention by manually turning each wheel. Estimate velocity over an appropriate window rather than differentiating noisy individual counts. PCNT supports edge counting and glitch filtering. [S8]
7. Mix common balance effort and bounded differential turning effort into left/right commands. Limit turning so balance retains priority; account for clipping in anti-windup. Characterise motor deadband and wheel mismatch before compensating them.
8. Use hardware PWM; an initial 15–20 kHz target on PWM1/PWM2 is within the carrier's documented ceiling. Select PWM resolution from available clock frequency and verify the actual waveform. [S4, S8]

### Safety, telemetry and validation

- State machine: BOOT -> CALIBRATING -> DISARMED -> ARMED; any failure -> FAULT with disabled motor outputs. No motion on boot, upload, reset or calibration. Arm only after a fresh healthy IMU, adequate battery, cleared faults and stable near-upright posture, provisionally within 5 degrees for 1 second.
- Disable and latch on excessive tilt (initially 30 degrees), stale IMU (initially 12 ms), deadline failure beyond the defined control budget, invalid/nonfinite calculations, driver fault, encoder inconsistency, sustained overload, low battery or emergency disconnect. Validate each threshold; no automatic restart after a fall or fault.
- Current protection must combine appropriate hardware protection with bounded software current/stall-duration checks and timeout-to-disable. Do not infer zero motor current while braking from the carrier's current monitor. Validate thresholds against motor thermal limits.
- Feed watchdogs only on healthy progress. Reset must return to DISARMED, with hardware enable defaults preventing motion while firmware is unavailable. Watchdogs detect stalls; they do not replace a physical disconnect. [S8]
- Log timestamp, loop time/misses, raw IMU, pitch/rate, references, encoder counts/speed, left/right effort, battery, current estimates, saturation and fault reason. Decimate serial output, initially 20–50 Hz, into a bounded queue; drop telemetry before delaying control. Start without Wi-Fi/Bluetooth.
- Validate tuning/configuration inputs: finite numbers, units, bounds and version. Apply gain/calibration changes while disarmed; retain known-good values. Store only on deliberate save, never every cycle.
- Required eventual tests: estimator sign/known-angle checks; PID saturation and integrator reset; encoder sign/count conversion; invalid sensor/config input; stale samples and missed deadlines; boot/reset/fault-to-disable; bounded output mixing. A repeatable build and saved bench log are acceptance evidence. No tests or firmware are implemented by this report.

## Optional additions

OLED, buzzer, BLE/Wi-Fi remote, joystick, dashboard, SD-card logs, simulation, advanced state estimation/LQR, external position sensing and dedicated current sensors can follow a stable baseline. Remote control must add bounded commands and a command-expiry fail-safe. Cloud services, ROS, computer vision, autonomous navigation, a mobile application and automatic self-righting are outside the initial requirement.

## Staged acceptance checks (future work; none performed)

Do not progress until the previous stage passes. Physical testing requires a separate authorised hardware task. Record firmware/configuration version, wiring, battery condition, observed results and failures at each stage.

| Stage | Setup and check | Pass evidence |
|---|---|---|
| 1. Paper compatibility | Weigh design, choose wheels, estimate centre of mass and loaded torque/speed; inspect exact board/breakout/pack data sheets and complete pin/power budget. | One matched BOM and wiring diagram; documented full/empty voltage, stall/continuous current, thermal margins and fuse choice. |
| 2. Unpowered inspection | Battery disconnected: polarity, insulation, continuity, fuse, connector ratings, mounting, free wheels and emergency switch. | No shorts; physical disconnect independently opens motor power; protected battery and secure hubs. |
| 3. Logic-only power | Motors disconnected; current-limited supply; measure 5 V/3.3 V and signal translation, boot/reset/upload states. | Rails and GPIO levels inside specified limits; bridges disabled throughout boot/reset; no USB power backfeed. |
| 4. IMU and timing | Stationary and manually tilted, motors disconnected; log known angle/sign, bias, fresh sample timing and repeatability. | Pitch agrees with measured orientation (initial target within 2 degrees statically); 10 minutes with no stale samples/deadline faults, execution/jitter within target. No claim of dynamic accuracy from this test alone. |
| 5. Wheels raised | Catch frame; current-limited motor supply; one motor at a time, small commands and controlled reversals. | Correct direction and encoder sign/counts; hardware disable works; motor idle on reset; current/rails remain safe, no brownout or damaging bus overshoot. |
| 6. Fault injection | Supported robot; simulate IMU loss, invalid sample, loop overrun, low-battery signal, driver fault and emergency disconnect. | Both outputs disable within the specified detection budget; fault reason logged and manual rearm required. Test watchdog recovery and independent physical disconnect. |
| 7. Balance loop | Clear floor with catch frame; start near upright, conservative effort limits, outer loops off. | Initial target: 30 seconds upright without sustained saturation, excessive heat or resets; correct recovery direction and safe shutdown after a fall. Increase duration only after reviewing logs. |
| 8. Speed/position | Enable speed loop then position loop; mark floor reference and repeat at several battery levels. | Initial target: hold within +/-0.10 m for 30 seconds on the chosen non-slip floor, without degrading balance; document drift/slip and perturbations. This is a tuning target, not a promised specification. |
| 9. Endurance | Supervised operating run over planned battery range, with thermal and current records. | No resets, overheating or unexpected rearming; low-battery shutdown before loss of control; measured runtime and margins. Revalidate after mass, wheel, motor or battery changes. |

## Primary sources and evidence limits

All links below were checked on **2026-11-08**. Access dates are not document publication dates. Component facts above come from these sources; system layout, control architecture, estimates and acceptance targets are engineering proposals requiring validation.

- **S1 — Espressif ESP32-DevKitC V4 user guide:** power inputs, module/pin caveats and board documentation. <https://documentation.espressif.com/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html>
- **S2 — Espressif ESP32 datasheet:** electrical limits, GPIO restrictions and peripherals. <https://documentation.espressif.com/esp32_datasheet_en.html>
- **S3 — Pololu #4865 manufacturer product documentation:** motor specifications, exact ratio, encoder voltage/counting and motor/gearbox warnings. <https://www.pololu.com/product/4865>
- **S4 — Pololu #2997 manufacturer carrier documentation:** voltage/current capability, default enables, PWM modes and current/DIAG behaviour. <https://www.pololu.com/product/2997>
- **S5 — Toshiba TB9051FTG datasheet, version 1.1, 2019-03-14, hosted by carrier manufacturer:** input thresholds in section 10.2, reversal requirements in section 7.1. <https://www.pololu.com/file/0J1663/TB9051FTG_datasheet_en_20190206.pdf>
- **S6 — TDK ICM-42688-P datasheet, revision 1.6:** six-axis sensing, electrical interface, supply requirements and configuration. <https://product.tdk.com/system/files/dam/doc/product/sensor/mortion-inertial/imu/data_sheet/ds-000347-icm-42688-p-v1.6.pdf> Sensor product page: <https://www.invensense.tdk.com/en-us/products/6-axis/icm-42688-p>
- **S7 — Texas Instruments SN74LVC125A product documentation:** 1.65–3.6 V supply and inputs accepting up to 5.5 V; datasheet link and application guidance. <https://www.ti.com/product/SN74LVC125A>
- **S8 — Espressif ESP-IDF official documentation:** installation <https://docs.espressif.com/projects/esp-idf/en/stable/esp32/get-started/index.html>; encoder counting <https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/pcnt.html>; PWM <https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/ledc.html>; timer <https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/gptimer.html>; watchdogs <https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/wdts.html>. Stable documentation can change; pin the installed release.
- **S9 — Pololu, Understanding Destructive LC Voltage Spikes:** evidence for supply lead/capacitance transient hazards. <https://www.pololu.com/docs/0j16/all>
- **S10 — SkyRC B6neo series and B6neo+ instruction manual v1.20:** supported battery chemistries/cell counts, balance charging, power supply and standard battery parameters. <https://www.skyrc.com/b6neo-series> and <https://www.skyrc.com/download/B6neo%2B_100211_Instruction%20Manual_250509_V.120_none.pdf>. This substantiates charger requirements; no particular battery pack has been selected or certified compatible.

Limits: no supplier availability, Indian pricing, exact breakout board, battery model, charger kit contents, final schematic or finished mechanical design was verified. Browser retrieval of some PDF endpoints was intermittent; carrier pages, accessible manufacturer documents and extracted electrical tables supported the stated facts. No parts were purchased, toolchains installed, code written, firmware flashed or motors operated. No related automation exists for this task.
