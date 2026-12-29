# Two-wheel robot, lesson 8: wrap-up

Every method on the same tests, and an answer to the question behind this phase: **are the chosen motors good enough?**

## All methods

Simulated, with real sensors: noise, 1° of accelerometer bias and 0.5°/s of gyro bias. All use the Kalman filter, except the C++ controller, which has its own complementary filter.

| Method | Upright 30 s | Holds ±0.10 m for 30 s | Pitch error (at most 2°) | Largest lean caught | Largest push survived | 1 m move |
|---|---|---|---|---|---|---|
| PID | Pass | ±0.029 m, Pass | 0.26°, Pass | 15° | 0.18 N·s | 9.06 s |
| PID in C++ | Pass | ±0.042 m, Pass | 1.45°, Pass | 13° | 0.32 N·s | 8.49 s |
| LQR | Pass | ±0.035 m, Pass | 0.26°, Pass | 16° | 0.22 N·s | **falls** |
| MPC | Pass | ±0.037 m, Pass | 0.26°, Pass | 14° | 0.18 N·s | 4.74 s |
| Planned move | - | - | - | - | - | 4.59 s |
| Learned | Not trained yet | | | | | |

These are single runs with one set of noise. Over 20 sets, the C++ controller held position in 19 and missed in one, at 0.157 m ([lesson 4](two-wheel-robot-4-kalman.md) explains why).

The C++ controller's safety targets:

| Target | Measured | Result |
|---|---|---|
| Cut-off at 30° of tilt | At 30° by its own estimate; up to 35.7° in truth | Pass, with a delay to know about |
| Cut-off after 12 ms without IMU data | 12 ms | Pass |
| 250 Hz pitch loop | Simulated at 250 Hz | Pass in simulation |
| Loop under 2 ms; 10 minutes without a missed deadline | Not measured | Open until the ESP32 |

## Are the motors fast enough?

The plan lists this as a main risk. We gave LQR perfect sensors and full knowledge of each motor and battery, and looked for the largest lean and push that it could recover from.

| Battery and gearbox | Top speed | Largest lean | Largest push |
|---|---|---|---|
| 8.4 V (full), 47:1 | 0.44 m/s | 20° | 0.40 N·s |
| **7.4 V (nominal), 47:1** | **0.38 m/s** | **17°** | **0.34 N·s** |
| 6.6 V (low), 47:1 | 0.34 m/s | 15° | 0.30 N·s |
| 6.0 V, 47:1 | 0.31 m/s | 14° | 0.28 N·s |
| 7.4 V, 34:1 | 0.53 m/s | 22° | 0.48 N·s |
| 6.6 V, 34:1 | 0.47 m/s | 20° | 0.42 N·s |
| 7.4 V, 20:1 | 0.88 m/s | 29° | 0.78 N·s |

**The answer: they are enough to balance, but the margin is thin.**

- At 7.4 V they meet every target that can be simulated, apart from the one position miss in 20 above. A low battery costs about 2° and 12% of the push.
- The largest push is about 3 N for a tenth of a second. That is a light tap. With real sensors it is less: 0.18 to 0.32 N·s.
- **Speed is what runs out, not torque.** The 20:1 gearbox has less than half the torque and survives more than twice the push.

**Suggestion:** look at the same motor with a gearbox near **34:1** before buying. On a low battery it does better than the 47:1 on a full one. We do not suggest 20:1 from this simulation alone. It would run at higher currents while balancing, and we model neither current limits nor heat. The 34:1 and 20:1 rows scale the 47:1 motor's data. They are not taken from another data sheet.

## If the robot is not as modelled

| Changed, without telling the controller | LQR and Kalman: furthest | Push | C++: furthest | Push |
|---|---|---|---|---|
| Nothing | ±0.035 m | 0.22 N·s | ±0.042 m | 0.32 N·s |
| No rotor inertia | ±0.038 m | 0.24 N·s | ±0.054 m | 0.36 N·s |
| Twice the rotor inertia | ±0.031 m | 0.18 N·s | ±0.058 m | 0.28 N·s |
| Body 30% heavier | ±0.035 m | 0.26 N·s | ±0.043 m | 0.40 N·s |
| Centre of mass at 0.05 m | ±0.031 m | 0.32 N·s | ±0.043 m | 0.32 N·s |
| Centre of mass at 0.11 m | ±0.042 m | 0.14 N·s | ±0.079 m | 0.30 N·s |
| Gearbox friction 0.02 N·m | ±0.039 m | 0.20 N·s | ±0.048 m | 0.30 N·s |
| Slippery floor, grip 0.2 | ±0.033 m | 0.22 N·s | ±0.042 m | 0.32 N·s |

All still hold their position. The simpler C++ controller survives larger pushes than LQR with the Kalman filter in every row but one, where they tie. A Kalman filter trusts its model, and a push is not in the model.

## What worked, and what did not

- **PID** did everything asked of it, slowly. Its speed limit is what kept it safe.
- **LQR** was the smoothest, but falls when the goal jumps by 0.5 m.
- **MPC** fixed that with one extra limit, at a cost in computing that the ESP32 is unlikely to afford.
- **The complementary filter** is good enough, if the accelerometer is well calibrated.
- **The planned move** was the quickest way to cover 1 m, and used only 4.6 V.

## What the simulation leaves out

Play in the gears, delay in the electronics, current limits and heat, a battery that sags, and floors that are not flat. Play and delay matter most, because both make a robot shake. Expect to lower the lean gains on the real one. The rotor inertia, masses and sensor biases are assumptions to be measured.

## Interview questions

**1. Why does a two-wheel robot fall, and how does it stay up?**
Its centre of mass is above the axle, so any lean grows. Ours doubles every 0.095 s. The wheels drive towards the lean, to get back under the body.

**2. Why use three PID loops instead of one?**
Distance, speed and lean change at very different rates, and one motor command must serve them all. Each outer loop gives the next one a target. Only the lean loop touches the motors, so nothing fights the balancing.

**3. Why must it lean before it moves?**
Driving forwards tips the body backwards. It has to lean forwards first, so that the two cancel. The optimiser found this too: its plan starts with negative volts.

**4. What is back EMF, and why did it matter?**
A turning motor makes a voltage against yours, so its torque falls with speed. At 7.4 V ours has nothing left at 0.38 m/s. LQR fell on a 0.5 m jump because it went too fast to catch itself.

**5. Complementary or Kalman filter?**
Complementary: one line, no model, but it passes on the whole accelerometer bias (1.45° of error from a 1° bias and the gyro). Kalman: 0.26°, because it knows that a leaning robot should be falling. It reacted worse to pushes.

**6. Why not use the accelerometer alone?**
It feels the robot's own acceleration as well as gravity. It was 4.1° wrong on average during a push, and LQR without a filter fell in 20 of 20 runs.

**7. How do you know that the model is right?**
We derived the equations by hand and compared them with MuJoCo at 200 random states. They matched within 0.0001. That shows that the two agree, not that they match a real robot.

**8. How is the C++ tested without a robot?**
Python calls the same source inside the simulation. The tests check the targets, compare its volts with the Python version, and cause each fault on purpose: a fall, a silent IMU and numbers that are not finite.

**9. Why does a fault latch?**
A robot that restarts by itself when someone picks it up can hurt them. A person must clear the fault and arm it.

**10. What went wrong on the way?**
Our first PID gains worked in every test, then failed when we removed the rotor inertia, which was a guess. We chose gains that work with none of it and with twice as much. MPC's first speed limit worked with perfect sensors and fell with real ones.

**11. Would you buy these motors?**
They pass, but with a thin margin: 17° and 0.34 N·s at best. A 34:1 gearbox gives 22° and 0.48 N·s. I would check its current and heat, then choose it.

**12. What can the simulation not tell you?**
Whether the ESP32 meets its deadlines, and how gear play and delay behave. Those need the real robot.

## Run it yourself

```powershell
.venv\Scripts\python systems\two_wheel_robot\lessons_two_wheel_robot.py
```

This runs all eight lessons and takes about four minutes.
