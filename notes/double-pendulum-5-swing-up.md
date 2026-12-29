# Double pendulum, lesson 5: swinging up both rods

Both rods hang straight down. One force on the cart must bring them up, and they must arrive at the top together.

![Swinging up both rods](../systems/double_pendulum/results/lesson5_swing_up.gif)

## Why not pump energy?

The simple method from [cart pendulum lesson 5](cart-pendulum-5-swing-up.md) gave the pole just enough energy to reach the top. With one rod, the right energy nearly guarantees the right motion. With two it does not: the same energy can be shared between the rods in endless ways, and nearly all of them miss the top. We have to plan the motion.

## Planning it

The method is the same **direct collocation**: cut the time into 120 pieces, and choose all states and forces at once so that every piece obeys the equations of motion.

| Rule | Value |
|---|---|
| Start and end | Hanging still, then upright and still, both at the centre |
| Force | At most 14 N, keeping 6 N of the motor for corrections |
| Rail | At most 1 m each way, keeping 0.5 m |

**Many first guesses.** We tried 12 random guesses for each of five durations from 2.5 s to 5 s, 60 in all. Each rod could arrive either way round. In 25 cases the optimiser found nothing. The other plans needed very different efforts:

| Duration | Best effort found (force squared, added over time) |
|---|---|
| 2.5 s | 42.5 N²·s |
| 3 s | 26.8 N²·s |
| 3.5 s | 23.6 N²·s |
| 4 s | 19.4 N²·s |
| 5 s | 16.3 N²·s |

The worst plan needed 148 N²·s. We kept the gentlest, which takes 5 s. More time allows a gentler motion, as it did for every duration here. There may be better plans that we did not find.

**A better solver was needed.** Each round of the optimiser solves a quadratic program. The solver we first used, OSQP, stopped at its limit of 8,000 steps in every round we looked at, and none of 6 trial plans was ready after 60 rounds. We replaced it with an **interior-point method**, which needs about 20 steps, and added a small correction for the curve of the equations. The code is in [planning.py](../common/planning.py).

## Following it

![The stages of the controller](../systems/double_pendulum/results/diagram_swing_up.svg)

The plan and its changing gains $K(t)$ work as before. Two stages come first, because the plan begins from rest:

- **Spinning wildly:** the cart acts like a spring and a damper, $F = -15x - 4v$. A damper can only take energy out, so this always calms the rods in the end. Our first version used LQR here, and it never settled: a linear model is useless for a spinning rod.
- **Nearly at rest:** LQR designed about *hanging* stops the last of the swing.

## Results

Simulated, with perfect measurements.

| Target | Required | Measured | Result |
|---|---|---|---|
| Swing up and stay within ±1° | within 15 s | 4.24 s | Pass |

![The plan and what happened](../systems/double_pendulum/results/lesson5_swing_up.png)

| | Plan | Run |
|---|---|---|
| Peak force | 5.2 N | 6.9 N |
| Effort | 16.1 N²·s | 21.0 N²·s |
| Furthest from the centre | 0.55 m | 0.55 m |

The run differs slightly from the plan. The pieces are 42 ms long, so the plan itself is only nearly exact.

### When the model is wrong

The simulated system is changed, and the controller is not told:

| System | No feedback | Feedback | Feedback and filter |
|---|---|---|---|
| Exactly as modelled | Not in 20 s | 4.24 s | 4.31 s |
| Upper rod 20% heavier | Not in 20 s | 4.79 s | 5.34 s |
| Upper rod 20% lighter | Not in 20 s | 4.26 s | 5.26 s |
| Lower rod 20% heavier | Not in 20 s | 4.23 s | 5.26 s |
| Upper rod 5% longer | Not in 20 s | 4.37 s | 5.29 s |
| Cart 20% heavier | Not in 20 s | 4.26 s | 4.35 s |
| Cart friction 5 times higher | Not in 20 s | 4.22 s | 4.27 s |
| Hinge friction 2 times higher | Not in 20 s | 4.23 s | 4.26 s |
| Hinge friction 5 times higher | Not in 20 s | **Not in 20 s** | **Not in 20 s** |
| All masses 10% heavier | Not in 20 s | 4.24 s | 4.29 s |

- **Without feedback the plan fails even on a perfect model.** The cart pendulum's plan worked in that case. Here tiny errors grow too fast.
- **Too much hinge friction defeats it.** Three times the friction still works, four times does not. No motor turns the hinges, so energy lost there is hard to put back.

### With sensor noise

The cart pendulum's swing-ups could not stand sensor noise. This one can, thanks to the extended Kalman filter:

| Noise | Filter | Up at the first try | Within ±1° after 15 s |
|---|---|---|---|
| 0.1× | No | 5 of 5 | 5 of 5 |
| 1× | No | 19 of 20 | 0 of 20 |
| 1× | Yes | 20 of 20 | **20 of 20** |
| 2× | Yes | 5 of 5 | 4 of 5 |
| 3× | Yes | 5 of 5 | 0 of 5 |
| 5× | Yes | 5 of 5 | 0 of 5 |

At 3× and 5× it still swings up and stays up. It just trembles by more than 1°.

### From anywhere

From 10 random starts, spinning at up to 10 rad/s, it calmed the rods, swung up and settled in 10 of 10 cases, after 8.1 s to 11.3 s.

## Try it on the dashboard

Set both start angles to 180° and choose **Swing-up by plan**.

1. Press Play. Try it again at 0.25× speed.
2. When it balances, knock the rods over with the mouse and wait.
3. Set **Sensor noise** to 1× and switch the filter off.
4. Raise **Hinge friction** step by step. When does it stop working?

## Run it yourself

```powershell
.venv\Scripts\python systems\double_pendulum\lessons_double_pendulum.py 5
```

To work out the plan again (about half an hour):

```powershell
.venv\Scripts\python systems\double_pendulum\plan_double_pendulum.py
```
