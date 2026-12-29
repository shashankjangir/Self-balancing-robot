# Two-wheel robot, lesson 2: PID, and the real robot's code

This lesson balances the robot with PID, then writes the same controller in C++ with safety cut-offs. That C++ is the code meant for the ESP32.

![The C++ controller catching a lean and a push](../systems/two_wheel_robot/results/lesson2_pid.gif)

If P, I and D are new to you, read [cart pendulum lesson 2](cart-pendulum-2-pid.md) first.

## Three loops

The cart pendulum had two loops. This robot has three, each giving orders to the next:

![Three loops, one inside the other](../systems/two_wheel_robot/results/diagram_pid.svg)

| Loop | Question it answers | Runs |
|---|---|---|
| Distance | How fast should I go to get there? At most 0.15 m/s | 10 times a second |
| Speed | How far should I lean to reach that speed? At most 8° | 50 times a second |
| Lean | How many volts give that lean? | 250 times a second |

**To go forwards, it must first lean forwards.** So the speed loop never touches the motors. It only asks for a lean. If it drove the wheels itself, it would fight the balancing loop.

**Why different rates?** An inner loop must finish its job before the outer loop changes its mind. Lean changes in hundredths of a second and distance in seconds.

| Gain | Value |
|---|---|
| Lean P, D | 80 V/rad, 6 V·s/rad |
| Speed P, I | 0.8 rad per m/s, 0.4 rad per m |
| Distance P | 0.6 m/s per m |
| Heading P, D | 3 V/rad, 0.3 V·s/rad |

The D term uses the **gyro**, which measures turning speed directly. The cart pendulum had to work it out from the angle.

We first used 100 and 12 for lean P and D. They worked until we removed the rotor inertia, which is only a guess (lesson 1). Then the robot fell. The gains above work with none of it and with twice as much.

## Balance comes first

Both motors share one battery. If balancing needs 7 V, only 0.4 V is left for turning. The C++ code gives turning only what is left over, because a robot that turns late is fine and one that falls is not.

## The C++ controller

The files are in [controller/](../controller/balance_controller.hpp). They are plain C++17. They use no ESP32 code and never ask for memory while running, so the PC and the robot can compile the same source.

It holds four things: a filter for the lean (explained in lesson 4), the three loops, the mixing above, and a **state machine**.

![Disarmed, armed and fault](../systems/two_wheel_robot/results/diagram_states.svg)

The motors get power only in the ARMED state. Three things cause a fault:

| Fault | Why |
|---|---|
| Lean estimate past 30° | It cannot recover, and spinning wheels are dangerous |
| No fresh IMU sample for 12 ms | It is balancing on old news. Lean doubles every 0.095 s |
| A number that is not finite | One bad number would spread to every later result |

A fault **latches**: standing the robot up again does not restart it. A person must clear the fault and arm it. The robot may arm only after a full second within 5° of upright. In the simulation nobody holds the robot, so there it arms at once.

Python calls this code through a small library, built with `g++` the first time it is needed.

## Results

Simulated, from a 5° lean. *Real sensors* means random noise, an accelerometer that is 1° off and a gyro that is 0.5°/s off. Lesson 4 explains them.

| Target | Required | PID, perfect sensors | PID, real sensors | C++, real sensors | C++ result |
|---|---|---|---|---|---|
| Upright for 30 s | lean under 30° | 5.0° at most | 6.1° at most | 5.7° at most | Pass |
| Hold position for 30 s | within ±0.10 m | ±0.018 m | ±0.050 m | ±0.042 m | Pass |
| Static pitch error | at most 2° | 0.00° | 1.45° | 1.45° | Pass |

This is one set of random noise. With 20 sets, the C++ controller held position in 19. Lesson 4 shows what happened in the other one.

![Python and C++ on the same test](../systems/two_wheel_robot/results/lesson2_push.png)

Given the same sensor numbers, the two versions give the same volts to within 0.002 V. The curves above differ a little because the C++ version arms one step later, so the two runs are not quite the same.

### The cut-offs

| Knocked over by | Its own estimate at cut-off | True lean then | After truly passing 30° |
|---|---|---|---|
| +0.6 N·s | 30.8° | 31.3° | 5 ms |
| +1.0 N·s | 30.9° | 31.8° | 5 ms |
| −0.6 N·s | 30.9° | 35.7° | 19 ms |
| −1.0 N·s | 30.1° | 35.5° | 13 ms |

The code switches off at 30° **by its own estimate**. In a hard fall the estimate is behind, so the true lean was up to 35.7°. The motors stayed off afterwards in every case.

With the IMU unplugged, the motors were off 12 ms after the last sample.

"Off" is 0 V in this simulation, which brakes the wheels a little. On the robot the driver is disabled and the wheels coast.

## It must not go too fast

We asked it to go 1 m, with different speed limits for the distance loop.

| Allowed to ask for | Fastest it went | Result |
|---|---|---|
| 0.10 m/s | 0.18 m/s | Stays up |
| 0.15 m/s | 0.24 m/s | Stays up |
| 0.20 m/s | 0.32 m/s | Stays up |
| 0.25 m/s | 0.48 m/s | **Falls** |
| 0.30 m/s | 0.47 m/s | **Falls** |

The motors stop pushing at 0.38 m/s. To slow down, the robot must first drive its wheels *ahead* of its body, and that needs spare speed. Near the top there is none. We use 0.15 m/s.

## Not checked here

The plan also asks for a loop that takes under 2 ms and 10 minutes without a missed deadline. A PC cannot show that. Both wait for the ESP32.

## Try it on the dashboard

1. Choose **C++ controller** and press Play. Pull the robot gently with the mouse.
2. Pull hard until it falls. The status shows the fault, and it stays off until you press Reset.
3. Under Sensors, set **IMU unplugged** to 1 while it balances.
4. Choose **PID** and set **Lean D** to 0. Then try 40. Too little and too much both make it fall.
5. Set **Go to** to 1 m and watch it lean before it moves.

## Run it yourself

```powershell
.venv\Scripts\python systems\two_wheel_robot\lessons_two_wheel_robot.py 2
```
