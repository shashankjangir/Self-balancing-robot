# Balancing systems: project plan

Written 28 December 2026. Status: phases 0 to 5 are built in simulation, except that no learned policy has been trained yet; see the [README](../README.md) for progress.

## Goal

Build a real two-wheel self-balancing robot. Before buying anything, learn control from the basics by simulating five balancing systems of increasing difficulty. The simulation results then decide which parts to buy.

There is no deadline. The pace is under 5 hours a week, so work is split into small lessons that each end with a visible result.

## Order of work

| Phase | System | Main new idea |
|---|---|---|
| 0 | Project setup | Reproducible simulation and tests |
| 1 | Single inverted pendulum on a cart | Feedback, PID, LQR and swing-up |
| 2 | Two-wheel self-balancing robot | Real motors, noisy sensors and loop timing |
| 3 | Ball-and-plate balancer | Control in two directions |
| 4 | Double inverted pendulum | A fast, highly unstable system |
| 5 | Ballbot | Balancing in 3D on one ball |
| 6 | Physical two-wheel robot | Parts, wiring, firmware and testing |

## How each system is done

Every simulated system (phases 1 to 5) follows the same lessons. A lesson may be split if it takes more than a week.

| Lesson | Work | Result |
|---|---|---|
| 1. Model | Derive the equations, build the MuJoCo model and check that the two agree | Video of the system falling with no control |
| 2. PID | Explain and tune PID | First balancing result, or a documented failure |
| 3. LQR | Linearise the system and design LQR | PID and LQR comparison |
| 4. Kalman filter | Add sensor noise and estimate the state | Results with estimated instead of perfect measurements |
| 5. Trajectory optimisation | Compute a motion and follow it | Swing-up or a planned move |
| 6. MPC | Control with explicit limits | Behaviour near motor and angle limits |
| 7. Reinforcement learning | Train a policy on the same task | Comparison with the designed controllers |
| 8. Wrap-up | Run every method on the same tests | Final results table, video, notes and interview questions |

PID and LQR come first so that each system has something to show early.

### What each method does on each system

| System | PID | LQR and MPC | Trajectory optimisation | Reinforcement learning |
|---|---|---|---|---|
| Cart pendulum | Angle loop, then cart position loop | Balance and return to centre | Swing-up | Swing-up and balance |
| Two-wheel robot | Pitch, speed and position loops | Balance and hold position | Move 1 m and stop | Balance and hold position |
| Ball-and-plate | One loop per axis | Hold and track | Fast point-to-point move | Hold and track |
| Double pendulum | Tried and reported; expected to do badly | Balance near upright | Swing-up | Balance first, then swing-up |
| Ballbot | One loop per tilt axis | Balance and hold position | Move 1 m and stop | Balance and hold position |

A Kalman filter is used on all five. On the two-wheel robot it is also compared with the simpler complementary filter.

The cart pendulum also gets a simple energy-based swing-up, as a baseline for the optimised one.

A method that fails is still a result. The notes will show how it failed and explain why.

## Targets

### Two-wheel robot

These come from the [requirements document](../research/self-balancing-robot-requirements.md) and match the CV.

| Target | Checked in simulation? | Checked on the real robot? |
|---|---|---|
| Static pitch error at most 2° | Yes, with modelled sensor noise and bias | Yes |
| Upright for 30 s | Yes | Yes |
| Hold position within ±0.10 m for 30 s | Yes | Yes |
| Motor cutoff at 30° tilt | Yes | Yes |
| Motor cutoff after 12 ms without fresh IMU data | Yes, by dropping samples | Yes |
| 250 Hz pitch loop | Yes, as the simulated update rate | Yes |
| Loop execution below 2 ms | **No** | Yes, measured on the ESP32 |
| 10 minutes without missed deadlines or stale samples | **No** | Yes, measured on the ESP32 |

A simulation on a PC cannot prove the last two. They stay open until phase 6.

### Other systems

These are starting targets. Each set is reviewed once the system's model and motor limits are fixed, then frozen before any controller is tested. After that, a missed target is reported as a miss.

| System | Starting targets |
|---|---|
| Cart pendulum | Recover from a 10° tilt within 3 s; hold the cart within ±0.05 m for 30 s; swing up and settle within 10 s |
| Ball-and-plate | Bring the ball from 100 mm away to within ±10 mm in 3 s; follow a slow circle with under 15 mm RMS error |
| Double pendulum | Recover from 3° on both links within 5 s; stay upright for 30 s; swing up and settle within 15 s |
| Ballbot | Recover from a 5° tilt within 3 s; hold position within ±0.10 m for 30 s |

**Cart pendulum, reviewed and frozen on 28 December 2026, before any controller was tested.** The numbers are unchanged; this says exactly how they are measured. The controller runs 250 times a second and may push with at most ±10 N.

- *Recovery:* starting still with a 10° lean, the pole is within ±1° of upright from 3 s onwards.
- *Hold:* starting still with a 1° lean, the cart never leaves ±0.05 m during 30 s.
- *Swing-up:* starting still and hanging down, the pole is within ±1° of upright from 10 s onwards.

**The other systems, 29 December 2026.** The target numbers above are unchanged. This says how they are measured:

- *Two-wheel robot:* starting still with a 5° lean, with sensor noise and bias. Each motor gets at most 7.4 V. The original targets give no starting lean, so the 5° was chosen while building the tests.
- *Ball-and-plate:* the ball starts still 100 mm from the middle and is within ±10 mm from 3 s onwards. The circle has a 60 mm radius and takes 6 s. The plate tilts at most 12°.
- *Double pendulum:* recovery starts still at 3° on both rods, once leaning the same way and once opposite ways, and both rods are within ±1° from 5 s onwards. Upright starts at 0.5° and never passes ±1° in 30 s. Swing-up is within ±1° from 15 s onwards. The force is at most ±20 N.
- *Ballbot:* recovery starts at 5° in eight directions, and the total lean is within ±1° from 3 s onwards. Hold starts at 1°. The torque is at most ±3 N·m for each direction.

Every test uses fixed actuator limits and saved random seeds, so results can be repeated.

## Tools

- **Python 3.12** in a `.venv` inside this project and ignored by git, with MuJoCo, NumPy, SciPy, Matplotlib and pytest. MPC uses the OSQP solver.
- **C++** for the two-wheel robot's controller, written without ESP32-specific code so that the simulation and the robot run the same source.
- **ESP-IDF** for the firmware, installed only in phase 6.
- **Reinforcement learning** is written in NumPy, so it needs no training library.

## Folder layout

Folders are created only when they are first needed.

```text
plans/        this plan
research/     requirements document
systems/      one folder per system: model, controllers, tests, results
common/       code used by more than one system
dashboard/    browser page to run and control every system by hand
controller/   C++ controller for the two-wheel robot
firmware/     ESP32 project (phase 6)
notes/        lesson notes and interview questions
```

## Definition of done

A simulated system is finished when:

- [ ] The MuJoCo model agrees with the derived equations
- [ ] All methods have been run on the same tests, including the ones that fail
- [ ] One command recreates the plots and pass/fail table
- [ ] A short 3D video or GIF is in the README
- [ ] Lesson notes explain the maths and design choices from the basics
- [ ] Interview questions have answers based on the measured results
- [ ] The automated tests pass

## Phase 6: the real robot

1. **Decide.** Use the simulation to set the required motor speed, torque, wheel size and battery. Agree a budget, then choose parts.
2. **Design.** Finish the parts list, pin map, wiring and chassis.
3. **Build and test in stages.** Follow the nine staged checks in the requirements document. Do not move on until the current stage passes.
4. **Compare.** Put the simulated and measured results side by side and explain the differences.

Buying parts and powering motors are always your decision and your action.

## Main risks

| Risk | What we do about it |
|---|---|
| The reference motors may be too slow. At 7.4 V nominal (8.4 V full), top speed is estimated at about 0.44 m/s with no load on a full battery | Test this in phase 2, including a low battery, before buying anything |
| The scope is large for under 5 hours a week | Finish PID and LQR first on each system; review the scope after phase 1 |
| Simulation looks better than reality | Model noise, delay, motor limits, friction and gear backlash; always label results as simulated |
| Double pendulum swing-up may not work reliably | Treat balancing and swing-up as separate results |
| Reinforcement learning may take long to train | Start with the cart pendulum and set a training limit before each run |

## Working rules

- **Teaching:** each lesson explains the idea from the basics, then builds it. No quizzes or exercises.
- **Git:** work goes straight into `main`, shared by both contributors. Pull before starting, and push when a piece of work is finished and its tests pass.
- **Public repository:** no personal details or secrets are committed.
- **Honest results:** simulated and measured results are never mixed, and targets are not changed after seeing the results.

## First step (done): phase 0 and the first cart pendulum lesson

1. Create the `.venv`, `.gitignore` and first folders.
2. Build the cart and pole in MuJoCo.
3. Explain why the pole falls and what feedback means.
4. Check the simulation against the equations of motion.
5. Record the first video, with no controller.
