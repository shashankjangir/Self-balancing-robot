# SILy | Two-wheel balancing robot

Rounds 1–9 design brief. See the [SILy engineering roadmap](SILy-roadmap.md) for the proposed sequence and acceptance tests. The [earlier parts plan](real-machines-parts-and-cad.md) describes the smaller reference robot.

## Round 9 decisions

- ESP32 photos will follow later. Multiple printers are available. Select a printer and confirm its usable volume and material before splitting the panels.
- Use Text-to-CAD for parametric design. Keep SILy modular inside the existing repository so it can be extracted later.
- Maximise practical parked runtime after two hours of mixed operation while accounting for battery mass. Design for home, hostel, IIT Delhi campus and lab use. Essential functions must work offline.
- Source exclusively through Indian suppliers. Compare budget, recommended and premium configurations. Maintain a complete engineering record including unsuccessful trials.

## Round 8 decisions

- Reliability comes first when balancing performance, intelligence, cost and repairability. Simulation will determine candidate speed limits and ground clearance. Hardware tests must confirm the operating limits.
- Compare pneumatic off-road, solid rubber and airless honeycomb tyres at 250 mm nominal diameter. Record loaded radius, mass, grip, deflection and rolling resistance. Measure minimum clearance under compression and during braking. Use the same terrain, payload and test speeds for each candidate.
- Integrate the handle into the rear frame. Carry loads through the chassis, clear the moving head and preserve the battery removal path. Locate interchangeable panels with tabs, retain with captive screws and optionally use magnets for alignment.
- Provide power, emergency stop, mode selection, battery indication, microphone mute and camera privacy controls. Distinguish a controlled pause from emergency motor shutdown.
- Target two hours of mixed use plus additional parked companion time on the same pack. Measure parked consumption separately with the kickstand deployed and balance motors off. Budget usable Wh as mixed hours × average mixed watts plus parked hours × average parked watts, then account for losses and reserve.

### Owned equipment

The Raspberry Pi 5 with 4 GB RAM and ESP32 boards are already owned. Exclude these from new purchases pending an inventory of ESP32 quantities and variants. The [existing firmware](../firmware/README.md) targets the original ESP32 DevKitC and implements a radio link only. Confirm board compatibility before assigning balance, expression and transmitter roles.

### Dedicated SILy dashboard section

Preserve the five educational systems and their saved policies. Use a separate SILy model, configuration and run directory in the existing dashboard. Proposed order for discussion:

1. Interactive 3D model, exploded assembly, live suspension travel and terrain editor. Reproduce a one-wheel bump with each tyre and suspension candidate.
2. Plot torque, temperature and battery state alongside sensor coverage. Label simulated and measured values separately.
3. Add training, replay and side-by-side comparisons of saved runs, including results imported from the lab.
4. Add hardware-in-the-loop testing and physical telemetry. Default to simulation with no hardware output. Verify that switching back to a lesson cannot send live commands.

## Agreed direction

- Build a cute, high-performance two-wheel self-balancing companion, 350–450 mm tall, with a head that pans and tilts.
- Cover indoor floors, pavement, bumps, grass, gravel and rough outdoor ground. Prioritise acceleration, braking, push recovery and climbing over carrying cargo.
- Pursue the highest practical speed. Determine the limit through testing. Design for capability first and optimise cost afterwards. No spending limit or purchase has been approved.
- Accept voice commands. Reply through animated expressions and robotic sounds without spoken dialogue.

## Round 5 decisions

- Finish E is the primary build. Use interchangeable petrol teal panels with copper accents over graphite. The teal set itself must be removable. The earlier ivory views document shape only.
- Include a depth camera, LiDAR, rear camera and surrounding proximity sensors. Check coverage while the head turns, suspension moves and chassis pitches.
- Recognise multiple familiar people, remember individual preferences and adapt interactions. Support customisable personalities that develop through interaction and long-term memories the user can review, edit and delete.
- Keep essential features onboard. Allow optional cloud enhancements. Define enrolment, recording and cloud permissions before implementation.
- Plan for mapping, patrol, following, named destinations, scheduled activities and autonomous charging. Keep battery swapping available.
- Support a mobile app, game controller, voice commands, gestures and the existing laptop dashboard. Resolve command priority and connection loss before enabling motion.

## Round 6 architecture

- Use a Raspberry Pi 5 with 4 GB RAM, a dedicated balance MCU, dedicated motor controllers and a separate face and lighting controller.
- Compare brushless hubs with geared brushless motors using field-oriented control. At equal wheel speed compare torque, heat, reversing backlash, wheel assembly mass and battery draw including low-charge tests.
- Use a retractable kickstand and self-aligning mechanical cradle with charging contacts. Check stand clearance during lean, suspension compression and self-righting. Verify support before removing motor torque. Test failed approaches and power loss.
- Store personal memories locally. Cloud AI is optional. Keep identities, recordings, keys and personal maps out of shared lab exports by default.
- Modular electronics, replaceable sensors, accessory ports and future arm mounts. Available facilities include FDM, CNC, laser cutting, PCB manufacture and the IIT Delhi workshop.
- Design for personal use, reproducible research, portfolio demonstrations and possible commercial development. Track revisions, test evidence, serviceability and cost.
- Support both GitHub and external SSD transfers. See the [lab workflow proposal](pip-lab-workflow.md).

## Round 7 engineering decisions

- Begin with commercial motor controllers. Characterise motor current, heat, reversal response and faults before designing a custom controller PCB.
- Balance runtime, power, protection and serviceability in the swappable pack. Size usable energy from measured average watts over the two-hour duty cycle and check peak current separately.
- Compare a single swingarm with spring and damper, double wishbones with adjustable coilovers and a trailing arm. A trailing arm is a type of swingarm. Define distinct pivot positions and wheel paths before counting three designs. Compare full travel clearance, body pitch, wheel contact, settling time and mass on the same one-wheel bump.
- Extend the rigid-body model progressively with tyre deformation, drivetrain backlash, friction, battery discharge, thermal effects and sensor errors. Record which parameters are measured and which are assumptions.
- Train for balance, obstacle climbing, self-righting, navigation, terrain adaptation and disturbance recovery. Compare with conventional control on held-out courses. Include automated mechanical optimisation and recheck promising geometries against the same constraints.

## Proposed engineering layout for discussion

- Keep the balance controller and motor feedback independent of higher-level AI. Let an onboard computer handle mapping, recognition and behaviour. Test cloud, radio and AI failures independently.
- Attach sensor mounts, dock interfaces and protective rails to the inner frame. Use repeatable panel cutouts so a colour change leaves calibration and charging alignment intact.
- Compare a head-mounted depth camera with a fixed forward depth camera. Check LiDAR visibility past the tyres and rails, rear camera clearance during battery swaps and near-ground blind spots.

## Physical targets agreed in round 2

These are design goals awaiting simulation and hardware tests.

- Use 250 mm tyres with independent mechanical suspension on each side. Allow mass to follow performance. Track weight and inertia for each assembly.
- Cover gravel, grass, stones, rough trails and loose soil. Target 50–60 mm obstacles and climbs of 30° or more. Test steps, slopes and loose ground separately before combining them. Record surface, approach speed, run length and battery state. A 30° slope is a 58% grade.
- Use the extended runtime target from round 8. Define the mix of driving, climbing, standing balance and AI use before sizing the battery. Plan pack changes with the robot parked and supported.
- Recover from a fall using wheel motion and body shape. Check forward and backward falls separately, then assess side rests. Include head orientation, suspension compression and ground clearance in the contact model.
- Design for light rain and wet ground. Account for the neck, suspension openings, microphone, vents and battery hatch. No ingress rating has been established.
- Adapt speed to terrain, people and braking distance. Limit speed when sensing is uncertain. Keep high-speed sport mode for a closed course.

## Round 3 styling decisions

- Pair a cute, wide helmet head and small fixed ears with a rugged chassis. Add antennas only if the radio design needs them.
- Hide two displays behind one smoked-black visor. Animate expressions, symbols and reactions. Prototype the mouth across the centre gap before selecting displays. Consider placing the entire mouth on the inner portion of one panel or using a separate light strip if the seam is distracting.
- Layer curved ivory armour over graphite structure with orange accents. Expose the independent suspension, motor housings and selected structural details. Reserve covered mounts for removable arms. Leave arms off the first build.
- Use chunky tread, detailed rims, illuminated hub rings, headlights, rear lights, subtle underbody lighting and emotion-responsive LEDs.

## Round 4 selection

Use original concept B for the helmet, fixed ears, chest, suspension, wheels and headlights. Shorten C’s neck and slim down D’s rails. Aim for 60% cute and 40% aggressive. Use A’s round eyes and D’s smiling arcs in companion mode, with B’s focused expression in sport mode.

![Refined front, side, rear and three-quarter views](pip-four-views.png)

The rear hoop and battery hatch are proposals. Check the ear sweep, forward fall protection and pack removal path in CAD. The views show companion mode. Dimensions and linkages are illustrative.

![Six finish options](pip-colours.png)

Selected E teal/copper. Other studies are A ivory/orange, B white/blue, C graphite/red, D sage/yellow and F yellow/black. Letters on this sheet refer only to colours.

## Original silhouette studies

![Four styling concepts for SILy](pip-concepts.png)

A uses a rounded shell, B exposes angled suspension links, C raises the head on a visible neck and D wraps protective rails around the head. These are visual studies. Check the head sweep against the rails, tyre clearance at full compression, and visor clearance in a fall. The continuous face artwork also needs a physical display layout check.

Sketch a 420 mm robot with 250 mm tyres. The tyres reach about 60% of standing height, leaving 170 mm above their tops in front view. Compare a wide rounded visor and recessed pan-and-tilt neck against a smaller floating head. Check head clearance through full suspension travel and steering manoeuvres.

Try an ivory shell, dark graphite wheel arches, tangerine hubs and animated eyes. Explore curved, replaceable front and rear contact strips to protect the visor and help the body roll upright. Check the resting contact points and wheel traction before choosing the shell profile. Keep the central frame rigid and allow independent wheel movement.

## Drive and sensing

- Compare brushless hub motors and geared brushless drives with encoder feedback. At 250 mm diameter, 10, 15 and 20 km/h correspond to about 212, 318 and 424 wheel RPM. These are comparison points, not performance predictions. Reserve speed and torque for balance corrections.
- At equal ground force, 250 mm tyres require 3.57 times the axle torque of the 70 mm reference before accounting for heavier wheels or body changes. Compare torque at driving speed, reversal play, current and heat at low battery. Select drivers and battery together after this check.
- Mount a six-axis IMU rigidly on the central frame near nominal axle height. Use both wheel encoders for speed, turning and position hold. Monitor battery voltage and motor current. Keep balance control onboard the ESP32 and independent of radio and display updates.
- Put the social camera in the head and keep forward terrain sensing fixed to the chassis so the robot can look sideways while travelling. Evaluate blind spots, sunlight and changes in body pitch. Plan for microphones, a speaker and separate AI computing. Test loss of AI and radio while the balance controller remains active.

## Review order

1. Resolve the face display layout, privacy, autonomy boundaries, charging, fabrication and the mixed-use test cycle.
2. Decide all parts before weighing. Compare Indian options, check dimensions and complete the dashboard register first. Use measured component masses and verify the assembled robot before accepting mass-dependent results.
3. Update the MuJoCo model in a separate variant. Model both suspension arms, tyre contact and moving head. Test one-wheel bumps and self-righting before evaluating speed. Test lean recovery, turns, stopping distance, low voltage, sensor delay and wheel slip. Record torque and speed together.
4. After design approval, bench-test one drivetrain, then balance a bare frame in a catch rig. Verify tilt cutoff, radio loss response and emergency stop. Fit the shell, repeat the tests and increase speed gradually.
