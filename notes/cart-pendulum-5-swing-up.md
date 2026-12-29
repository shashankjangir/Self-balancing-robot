# Cart pendulum, lesson 5: swinging up

So far the pole always started near the top. Now it starts hanging straight down.

![Swinging up from hanging](../systems/cart_pendulum/results/lesson5_swing_up.gif)

## Why balancing is not enough

LQR uses a model that is only right near upright. At the bottom, pushing the cart right swings the pole the *other* way, so its reactions would be wrong. We need one method to get the pole up and another to hold it there.

We build two. The first is simple. The second plans ahead.

## Method 1: pump energy

Think of a child on a swing: push in time with the motion and it goes higher.

The energy of the pole, counted from standing still at the top, is:

$$E = \tfrac12 J\dot\theta^2 + mgl(\cos\theta - 1)$$

Hanging still it is −1.18 J. At $E = 0$ the pole has just enough energy to coast to the top. The energy changes only when the cart accelerates:

$$\dot E = -ml\,\ddot x\,\dot\theta\cos\theta \quad\text{(ignoring friction)}$$

So accelerate the cart in proportion to $E\,\dot\theta\cos\theta$, and the energy always moves towards zero. A gentle pull towards the centre keeps the cart on the rail, and LQR takes over near the top.

This needs no planning and starts from anywhere. But it only reacts to the present, and it uses more force than necessary.

## Method 2: plan the whole motion

**Trajectory optimisation** asks: of all the motions that swing the pole up in 2.5 s, which one uses the least force?

The time is cut into 60 pieces. The unknowns are the state and the force at every joint between pieces, 305 numbers in total. The computer adjusts all of them together until:

| Rule | Meaning |
|---|---|
| Physics | Each piece obeys the equations of motion from lesson 1 |
| Start | Hanging still, at the centre |
| End | Upright and still, at the centre |
| Force | At most 8 N, keeping 2 N of the motor in reserve |
| Rail | At most 0.7 m each way, keeping 0.3 m in reserve |

Among everything that obeys the rules, it looks for the lowest $\int F^2\,dt$. Making the physics a rule at every joint is called **direct collocation**.

It is like planning a drive on a map before leaving, instead of turning at every junction and hoping. Nobody tells it to swing back and forth. It discovers that by itself.

**The first answer was not the best.** The optimiser improves whatever guess it starts from, like walking downhill in fog: you reach the bottom of *a* valley, not necessarily the deepest one. A straight-line guess gave a motion with about 50% more effort. So [plan_swing_up.py](../systems/cart_pendulum/plan_swing_up.py) starts from six random guesses and keeps the best. Even so, this does not prove that nothing better exists.

## Following the plan

The plan is a list of forces. Playing it back works only if the real cart matches the model exactly. So we add feedback:

![Following a plan with feedback](../systems/cart_pendulum/results/diagram_swing_up.svg)

- The top path is **feedforward**: the planned force, known in advance.
- The lower path is **feedback**: it corrects any difference between the planned and actual state.

$K$ has become $K(t)$. The best gains at the bottom of the swing differ from those near the top, so LQR is solved again for every 4 ms of the plan. This is called **time-varying LQR**.

![The plan with and without feedback](../systems/cart_pendulum/results/lesson5_feedback.png)

The controller then works in stages, in [swing_up.py](../systems/cart_pendulum/swing_up.py):

| Situation | What it does |
|---|---|
| Swinging, away from the plan's start | Stops the swing, with LQR designed around *hanging* |
| Hanging still at the centre | Follows the plan |
| Near the top, at a speed it can catch | Balances with the LQR from lesson 3 |
| Knocked down or far off the plan | Starts again |

## Results

Simulated, with perfect measurements.

| Target | Required | Energy | Plan with feedback |
|---|---|---|---|
| Swing up and stay within ±1° | within 10 s | 2.89 s, pass | 2.42 s, pass |

| Other measurements | Energy | Plan with feedback |
|---|---|---|
| Peak force | 6.7 N | 5.5 N |
| Effort (force squared, added over time) | 26.3 N²·s | 12.1 N²·s |
| Furthest from the centre | 0.63 m | 0.50 m |

![Energy and plan compared](../systems/cart_pendulum/results/lesson5_comparison.png)

The plan needs less than half the effort. The next table changes the simulated cart without telling the controllers:

| Cart | Energy | Plan with feedback | Plan without feedback |
|---|---|---|---|
| Exactly as modelled | 2.9 s | 2.4 s | 2.5 s |
| Pole 30% heavier | 3.3 s | 2.4 s | Not in 15 s |
| Pole 30% lighter | 3.1 s | 2.5 s | 3.7 s |
| Cart 20% heavier | 3.4 s | 2.4 s | Not in 15 s |
| Pole 10% longer | 3.8 s | 2.8 s | Not in 15 s |
| Cart friction 5 times higher | 3.6 s | 2.4 s | Not in 15 s |
| Masses 10% heavier, cart friction 3 times higher | 3.6 s | 2.4 s | Not in 15 s |
| Lesson 4's sensor noise | Not in 15 s | Not in 15 s | Not in 15 s |

Two lessons in one table:

- **A plan without feedback is fragile.** A slightly wrong model is enough to ruin it.
- **Sensor noise still breaks all of them.** They work out speeds from raw differences, like lesson 2. The filter from lesson 4 cannot help here, because its model is only right near upright. The usual answer is an **extended Kalman filter**, which linearises again at every step. We have not built one.

## Try it on the dashboard

Set the start **Pole angle** to 180°.

1. Choose **Swing-up by energy** and press Play. Then try **Swing-up by plan**.
2. Once it balances, hold a push until the pole falls. Watch how each one recovers.
3. Change the **Pole mass** or **Cart friction** and swing up again.
4. Add a little sensor noise. How much can it take?

## Run it yourself

```powershell
.venv\Scripts\python systems\cart_pendulum\lesson5_swing_up.py
```

The plan is saved in `results/swing_up_plan.csv`. To work it out again:

```powershell
.venv\Scripts\python systems\cart_pendulum\plan_swing_up.py
```
