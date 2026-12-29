# Ballbot, lesson 6: MPC, and a limit that backfires

[Cart pendulum lesson 6](cart-pendulum-6-mpc.md) explains MPC. Here it plans both directions together. We also meet a case where adding a sensible limit makes the robot run away.

## The setup

The same model and cost as LQR in lesson 3, plus limits:

| Limit | Value | Kind |
|---|---|---|
| Torque on each axis | ±3 N m | Hard: never broken |
| Lean on each axis | ±12° | Soft: broken only if there is no better choice |

MPC looks 0.5 s ahead in 25 steps. Its plan has 308 unknowns, compared with 179 for the cart. The lean limit is a square, like the torque limit, so diagonally it allows about 17°.

## Results

Simulated, with perfect measurements.

| Target | Required | LQR | MPC | MPC result |
|---|---|---|---|---|
| Recover from a 5° lean, slowest of 8 directions | within 3 s | 0.78 s | 0.81 s | Pass |
| Hold position for 30 s | within ±0.10 m | ±0.016 m | ±0.016 m | Pass |

| Largest lean caught | LQR | MPC |
|---|---|---|
| Along x | 13° | 15° |
| Diagonally | 18° | 21° |

MPC catches more because it knows that the torque stops at 3 N m.

### A big jump in the target

In lesson 5, LQR fell when its target jumped 1 m along x. MPC gets the same jump, with three lean limits:

![Three lean limits](../systems/ballbot/results/lesson6_lean_limits.png)

| Lean limit | Most lean | Arrived after | Top speed |
|---|---|---|---|
| 12° | 12.2° | 2.61 s | 1.06 m/s |
| 8° | 8.0° | 2.76 s | 0.96 m/s |
| 5° | 5.0° | 3.02 s | 0.84 m/s |

This is the best reason to use MPC here. One number makes a wild request safe. Going from 12° to 5° costs only 0.4 s.

## The limit that backfires

A robot among people should not go fast. So we add a second soft limit: at most 0.8 m/s. The target jumps 1 m as before.

![A speed limit with three look-aheads](../systems/ballbot/results/lesson6_speed_limit.png)

| Look-ahead | Top speed | Furthest along x | Arrived after |
|---|---|---|---|
| 0.5 s | 1.26 m/s | 6.55 m | not in 6 s |
| 1.0 s | 0.87 m/s | 1.58 m | 4.66 s |
| 1.5 s | 0.90 m/s | 1.39 m | 4.18 s |

With a 0.5 s look-ahead the robot goes **faster** than without the limit, passes the target and keeps rolling. The solver reported success at every step. Nothing crashed. So what happened?

To brake, the robot must lean back. To lean back, the ball must first roll ahead of the body, so it must **speed up**. It is the wrong-way-first behaviour that we met on the cart. Now look at it from inside the plan:

1. The robot is at 0.8 m/s. Braking means breaking the speed limit for a moment.
2. Breaking the limit has a very high price.
3. The reward for braking, a stop at the target, comes later than 0.5 s. The plan sees little of it.
4. So the cheapest plan is not to brake yet. The next plan says the same, and so does the one after it.

Each plan is the best one by its own measure. Together they never stop. With a longer look-ahead the plan sees both the short excess and the long benefit, and it brakes. Even then it goes well past the target, because it starts braking late.

The lessons to take away:

- **A look-ahead must be longer than the wrong-way part of the motion**, with time to spare for the recovery.
- **A limit is part of the design.** Test it like a gain. Do not assume that it can only make things safer.
- **Limit the lean, not the speed.** The lean limit alone already kept the speed near 1 m/s.

For this reason our MPC limits only the lean by default. We first had the speed limit switched on, and found this in a test.

## Time

| Look-ahead | Unknowns | Typical plan | Slowest plan |
|---|---|---|---|
| 0.1 s | 68 | 0.09 ms | 23.9 ms |
| 0.5 s | 308 | 0.30 ms | 13.0 ms |
| 1.0 s | 608 | 0.58 ms | 14.2 ms |

The time between control steps is 4 ms. These times are from one busy PC and change from run to run. The slowest plans here took longer than 4 ms, and the simulation does not notice, because it waits for the answer. A real robot would need a rule for that, such as using the next torque of the previous plan.

## Try it on the dashboard

Choose **MPC** and press Play.

1. Set **Target x** to 1 m in one jump. Do the same with LQR.
2. Set **Lean limit** to 3° and repeat.
3. Set **Speed limit** to 0.8 m/s with a **Look-ahead** of 0.5 s, and jump the target by 1 m. Then set the look-ahead to 1.5 s while the robot is running away.
4. Lower **Torque limit** to 1 N m and start from a lean of 5°.
5. Set **Lean towards x** to 14° and **Lean towards y** to 0°, and compare LQR and MPC.

## Run it yourself

```powershell
.venv\Scripts\python systems\ballbot\lessons_ballbot.py 6
```
