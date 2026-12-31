# SILy engineering roadmap

Discussion draft following nine design rounds. The [design brief](big-tyre-concept.md) records the decisions. The [lab workflow](pip-lab-workflow.md) covers Windows 11, GitHub and offline SSD transfer. No CAD, bench results or supplier quotations are implied.

**Parts before mass** — Resolve the entire bill of materials first, including the frame, panels, wiring and mounting hardware. Leave total mass unknown. Weigh the selected components, then cross-check the assembled robot on a scale. Use measurements for dynamics and motor validation. Revise the selection and weigh again if a part changes.

**A rough model comes first, on guesses.** `systems/sily/sily.py` lists a light, middle and heavy guess for each group of parts, and the dashboard simulates SILy with them. It leaves out suspension, a moving head, soft tyres and bumps. Guessed weights stay out of the parts register. They serve to compare layouts and to narrow the choice of motors and battery, not to accept a performance target.

**First finding: the weight sits too low for a 30° slope.** The torque that holds the wheels on a slope also turns the body backwards, and only the weight of the leaning body can balance that. Stronger motors do not help.

| Guess | Total | Body's centre above the axle | Steepest slope, leaning 30° | Centre needed for a 30° slope, leaning 30° |
|---|---|---|---|---|
| Light | 10.2 kg | 0.064 m | 7.2° | 0.25 m |
| Middle | 14.1 kg | 0.066 m | 8.7° | 0.22 m |
| Heavy | 20.8 kg | 0.067 m | 9.5° | 0.20 m |

The top of the head is only about 0.3 m above the axle. The ways out are a higher battery, lighter wheels, smaller wheels, a larger lean, a lower slope target, or a third point of contact for climbing. Decide this before the geometry. A low centre also means a large lean whenever SILy speeds up or brakes.

The SILy tab of the dashboard, `/?system=sily`, also has the parts register. Mark bundled components as included elsewhere with a note identifying their parent. Split assemblies into additional rows when necessary. Export JSON before moving between browsers or machines. Entries remain local to each browser origin. The register only totals measured onboard items. It does not drive a simulation.

## Architecture

~~~text
Laptop / Windows lab PC                       SILy
Text-to-CAD → geometry + measured inputs       Phone / gamepad / laptop / voice / gestures
     ↓                                               ↓
MuJoCo ↔ SILy dashboard                       Pi 5, 4 GB ← depth, LiDAR, rear, proximity
     ↓                                               ├─ expressions MCU → face, lights, sounds
Tests, training and optimisation                     ├─ head control → pan and tilt
     ↓                                               └─ bounded motion requests
Versioned models and test cases → replay on Pi                ↓
                                              Balance MCU ← IMU and wheel feedback
                                                            ↓
                                              Two FOC drives → left and right wheels
~~~

The physical emergency stop, power protection and parking mechanisms need their own fault analysis. Treat the drawing as a functional layout. Select electrical interfaces after identifying the boards and motor controllers.

## Proposed milestones

| Stage | Work | Evidence needed to advance |
|---|---|---|
| 1. Baseline | Preserve all five educational systems. Verify a clean clone and offline SSD setup. Inventory the owned boards and workshop equipment. | Both PCs replay one reference case. Missing equipment details are listed explicitly. |
| 2. Parts selection | Compare Indian options by dimensions, interfaces, torque curves, electrical limits and availability. | Resolve every register line including fabricated parts. Keep mass-dependent performance open. |
| 3. Geometry | Build adjustable suspension, frame, battery, stand, helmet and dock envelopes in Text-to-CAD. | Check full travel, head sweep, tyre clearance, lifting load path, battery extraction and resting contacts. Confirm printer fit. |
| 4. Measurement and dynamics | Weigh the selected components and measure mass distribution. Then replace the guesses in the rough SILy model. | Reproduce each test below with saved inputs. Compare candidate designs against the same baseline. |
| 5. Prototype after approval | Characterise one commercial drive, then evaluate a supported bare chassis and finally the enclosed robot. | Compare measured current, temperature, backlash and recovery with predictions. Update model uncertainty before increasing speed. |
| 6. Onboard autonomy | Test the 4 GB Pi with simultaneous sensing and interaction. Add mapping, following, docking and memory controls. | Complete offline trials, including restart and lost communications. Report dropped frames, latency, peak memory and temperature. |
| 7. Research and release | Compare learned and conventional controllers. Optimise geometry using training courses, then test on unseen courses. | Publishable experiment record, assembly guide, maintenance procedures and cost comparison ready for review. |

## First calculations and tests

For 250 mm nominal tyres use 0.125 m radius initially. Replace it with measured loaded radius. At 15, 20 and 25 km/h the wheels need approximately 318, 424 and 531 rpm respectively. These are test points. Compare available torque at those speeds with the torque demanded during acceleration, braking and balance recovery.

At a steady 30° climb the gravity term per wheel is m × 9.81 × sin(30°) × 0.125 / 2, or about **0.307 N·m per kilogram of total robot mass** with equal load sharing. This omits rolling losses, acceleration and balance corrections. Check traction independently. A 60 mm edge is 48% of nominal wheel radius and needs a separate contact test.

| Scenario | Record |
|---|---|
| One-wheel bump and 50/60 mm edges | Travel, pitch, tyre contact, minimum clearance and motor saturation |
| Increasing slopes through 30° and beyond where feasible | Slip, current, thermal limits and ability to restart |
| Push, braking and head motion at low charge | Recovery distance, stopping distance, peak torque and falls |
| Front, rear and side rests | Self-righting outcome, contact points and head or rail interference |
| Two hours mixed use followed by parked interaction | Energy by mode, reserve, parked watts, additional minutes and pack mass |
| Home, hostel, campus and lab with internet disconnected | Manual control, obstacle response, local commands, recognition, navigation, docking and memory access |

Proposed first duty cycle for discussion includes 45 minutes of level driving, 15 minutes of rough ground, 30 minutes of standing interaction and 30 minutes of stop-and-go navigation. Measure parked time afterwards with the stand deployed. Compare packs by rerunning the motion tests at each pack mass.

## Indian sourcing and workshop plan

Use Indian sellers only. Record seller, listing URL, checked date, stock, quantity, unit price, GST, shipping, lead time, datasheet, replacement option and confidence. Mark unavailable items as gaps. Report owned equipment separately from new spending. Include charger, dock, protective hardware, connectors, fabrication, spares and workshop charges.

| Configuration | Selection rule |
|---|---|
| Budget | Lowest verified local cost. Explicitly list any missed targets. |
| Recommended | Prioritise reliable recovery, serviceable parts, offline operation and measured runtime. |
| Premium | Justify each extra cost with a measurable improvement over the recommended build. |

Keep the parametric build123d sources in a proposed systems/sily/cad/src folder with a root assembly and separate vendor references. Text-to-CAD CLI 0.11.30 was present during planning. Use STEP for machining, DXF for cut profiles, 3MF or STL for printing and GLB for display. Build simplified collision geometry separately and verify units, joint axes and inertia against CAD and measured parts.

## Engineering record

Keep SILy-specific models, tests, experiments and design records together under a proposed systems/sily folder. Connect through small dashboard and firmware adapters. Keep personal memories, credentials and private maps out of the repository and lab bundle.

For each revision save requirements, calculations with units, papers and datasheets, CAD parameters, material assumptions, software revision, test conditions, seeds, raw measurements, plots, failures, corrective decisions and retest results. Link released builds to the exact bill of materials, wiring diagram, calibration, assembly and maintenance instructions.

## Open before hardware selection

- Identify ESP32 variants and quantities from the photos when available. Confirm printer envelopes and workshop material options before releasing fabrication files.
- Agree on the mixed-use cycle, terrain conditions and acceptable trade-offs if Indian suppliers cannot meet every target.
- Define the display seam solution, enrolment and deletion rules, autonomous operating boundaries and command priority before integrating those systems.
