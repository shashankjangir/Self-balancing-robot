# Two-wheel robot, lesson 6: MPC

LQR falls when asked to jump 0.5 m, because it does not know that motors have a top speed. MPC can be told.

![MPC going 1 m](../systems/two_wheel_robot/results/lesson6_mpc.gif)

[Cart pendulum lesson 6](cart-pendulum-6-mpc.md) explains the idea: plan the next half second within limits, use the first step, and plan again. The solver and the code are the same. Only the limits are new.

## The limits

| Limit | Value | Kind |
|---|---|---|
| Forward volts | ±7.4 V | Hard: never broken |
| Turn volts | ±2 V | Hard |
| Lean | ±20° | Soft: broken only when nothing else is possible |
| **Speed** | **±0.25 m/s** | Soft |

On the cart, the important limit was the end of the rail. Here it is speed. The motors give nothing at 0.38 m/s, and a robot at top speed cannot catch itself.

So why not let the volt limit do the job? MPC's model already contains the back EMF. But it looks only half a second ahead, and after that it assumes that LQR takes over with *unlimited* volts. A plan can look fine for half a second and still lead to a place with no way back. The speed limit keeps it out of there.

## Results

Simulated, with perfect sensors, from a 5° lean.

| Target | Required | LQR | MPC | MPC result |
|---|---|---|---|---|
| Upright for 30 s | lean under 30° | 5.0° at most | 5.0° at most | Pass |
| Hold position for 30 s | within ±0.10 m | ±0.018 m | ±0.019 m | Pass |

Both catch a 17° lean and survive a push of 0.34 N·s. Near the middle MPC and LQR are the same controller, as on the cart.

### Asked to jump

| Distance | LQR | LQR's top speed | MPC | MPC's top speed |
|---|---|---|---|---|
| 0.2 m | 1.33 s | 0.17 m/s | 1.34 s | 0.17 m/s |
| 0.4 m | 1.76 s | 0.34 m/s | 3.58 s | 0.26 m/s |
| 0.5 m | **falls** | | 3.96 s | 0.26 m/s |
| 1.0 m | **falls** | | 5.85 s | 0.28 m/s |
| 2.0 m | **falls** | | 9.64 s | 0.29 m/s |

The times are until it stays within 5 cm of the goal.

![LQR and MPC asked to jump half a metre](../systems/two_wheel_robot/results/lesson6_speed_limit.png)

LQR leans 12°, speeds up past what the motors can match, and falls at full voltage. MPC leans, reaches its limit and stays there, upright, until it is time to brake.

At 0.4 m, LQR is twice as quick. It got away with 0.34 m/s. Caution has a price.

### Choosing the speed limit

| Speed limit | Time for 1 m, perfect sensors | Fastest it went | Real sensors |
|---|---|---|---|
| 0.1 m/s | over 16 s | 0.12 m/s | 10.50 s |
| 0.2 m/s | 7.09 s | 0.23 m/s | 5.63 s |
| 0.25 m/s | 5.85 s | 0.28 m/s | 4.75 s |
| 0.3 m/s | 4.99 s | 0.34 m/s | **falls** |
| 0.4 m/s | **falls** | | **falls** |

We first used 0.3 m/s. It worked with perfect sensors and fell with real ones, because it passes the limit by a few centimetres per second and there was too little left. We now use 0.25 m/s. A limit must leave a margin for what the model does not know.

It is odd that real sensors make it *quicker*. We did not look into why.

### How far ahead to look

| Look-ahead | Time for 1 m | Largest lean caught | Typical plan | Slowest plan |
|---|---|---|---|---|
| 0.04 s | falls | 14° | 0.07 ms | 0.3 ms |
| 0.1 s | falls | 14° | 0.07 ms | 0.4 ms |
| 0.2 s | falls | 14° | 0.17 ms | 0.4 ms |
| 0.5 s | 5.85 s | 17° | 0.20 ms | 2.5 ms |
| 1.0 s | 4.17 s | 17° | 0.50 ms | 7.4 ms |

On the cart, 0.1 s was enough. Here it is not. Slowing down takes this robot a good part of a second, so it must see the limit coming from further away.

The times are from one PC. The slowest plan at 1 s took longer than the 4 ms between steps, so it would miss its deadline. The ESP32 is far slower than a PC. **We do not plan to run MPC on the robot.** The lesson to take there is the speed limit, and the C++ controller has one.

## Try it on the dashboard

1. Choose **MPC** and set **Go to** to 1 m. Then do the same with **LQR**.
2. Set **Speed limit** to 0.4 m/s and try again.
3. Set **Look-ahead** to 0.1 s and try again.
4. Set **Lean limit** to 3°. It sets off much more gently.

## Run it yourself

```powershell
.venv\Scripts\python systems\two_wheel_robot\lessons_two_wheel_robot.py 6
```
