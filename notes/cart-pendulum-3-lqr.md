# Cart pendulum, lesson 3: LQR

In lesson 2 we chose five PID gains by trying sets of numbers. LQR lets the maths choose them.

![LQR catching a 30 degree lean](../systems/cart_pendulum/results/lesson3_lqr.gif)

## The idea

**LQR** stands for linear quadratic regulator. You say what you care about, and it finds the gains that do best by that measure.

- **Linear:** it uses a straight-line approximation of the system, which is good near upright.
- **Quadratic:** errors are squared, so one big error is worse than several small ones.
- **Regulator:** it holds the system at one point.

## The state

Four numbers describe everything about the cart and pole at one moment. Together they are called the **state**:

$$s = [\,x,\ \theta,\ \dot x,\ \dot\theta\,]$$

These are the cart position, pole angle, cart speed and pole speed. If you know them and the force, you can predict what happens next.

LQR multiplies each one by a gain and adds them up:

$$F = -K s = -(k_1 x + k_2\theta + k_3\dot x + k_4\dot\theta)$$

![LQR block diagram](../systems/cart_pendulum/results/diagram_lqr.svg)

This is called **state feedback**. PID used two loops, one inside the other. Here there is one loop, and all four numbers act on the force together. One arrow now carries four signals, and $K$ is a row of four gains.

The sensors measure only $x$ and $\theta$. For now the speeds come from how far each measurement moved in the last 4 ms, as in lesson 2.

## Step 1: a linear model

Lesson 1 gave the exact equations, with sines and cosines. Close to upright, a small change in the state has a proportional effect, so the equations simplify to:

$$\dot s = A s + B F$$

$A$ says how the system moves by itself. $B$ says what a push does. Finding them is called **linearising**: nudge each number slightly and see how the accelerations change. That is what `linearise` does in [cart_pendulum.py](../systems/cart_pendulum/cart_pendulum.py).

The controller acts every 4 ms and holds its force in between, so A and B are converted to "from one step to the next" (`discretise`).

## Step 2: say what you care about

LQR minimises a total cost, added up over every step:

$$J = \sum \left( s^T Q\, s + R F^2 \right)$$

$Q$ is the price of error and $R$ is the price of force. Raw values are hard to choose, so we use **Bryson's rule**: decide how much of each you accept, and use one over its square.

| We accept | Value | Price |
|---|---|---|
| Cart error | 0.1 m | $1/0.1^2$ |
| Lean | 5° | $1/(5°\text{ in radians})^2$ |
| Force | 2 N | $1/2^2$ |

This means "10 cm off centre is as bad as leaning 5° or pushing with 2 N". The speeds have no price of their own. Only the ratios matter: doubling every price gives the same gains.

## Step 3: solve for the gains

The best gains come from the **Riccati equation**. The idea behind it is to work backwards. Suppose you know the cost of being in any state at the next step. Then you can choose the best force now, which gives the cost of being in any state now. Repeat until nothing changes.

SciPy solves this in one line, in [lqr.py](../systems/cart_pendulum/lqr.py). The result:

| Gain on | Value |
|---|---|
| Cart position | −19.2 N/m |
| Pole angle | −56.7 N/rad |
| Cart speed | −14.1 N·s/m |
| Pole speed | −10.2 N·s/rad |

With the minus sign in $F=-Ks$, a pole leaning right gets a push to the right, as in PID.

**Look at the cart's gain.** If the cart is too far right, LQR pushes it further right. That looks wrong, but it tips the pole left, and the cart can then follow it home. We had to work this trick out for PID. LQR found it by itself.

## What the tolerances do

![Three force tolerances](../systems/cart_pendulum/results/lesson3_tolerances.png)

Accepting more force brings the cart home sooner, but the push gets violent. At 10 N it hits the motor's limit. This trade between speed and effort is the main choice in LQR.

## Results

Simulated, with perfect measurements.

| Target | Required | PID | LQR | LQR result |
|---|---|---|---|---|
| Recover from a 10° lean | within 3 s | 0.58 s | 0.63 s | Pass |
| Hold the cart for 30 s | within ±0.05 m | ±0.014 m | ±0.014 m | Pass |

| Other measurements | PID | LQR |
|---|---|---|
| Largest starting lean recovered | 32° | 33° |
| Off centre under a steady 1 N push | 0.000 m | 0.052 m |
| Effort to recover from 10° (force squared, added over time) | 2.9 N²·s | 3.6 N²·s |

![PID and LQR compared](../systems/cart_pendulum/results/lesson3_comparison.png)

The two are close:

- **LQR brings the cart home faster.** It is back in about 2 s, while PID is still 4 cm off at 4 s.
- **PID handles a steady push better.** LQR has no I term, so it settles 5 cm off centre. An I term can be added to LQR, but we have not done that.
- **LQR is not "better" because it is optimal.** It is optimal for the cost we wrote down, and only near upright with an accurate model.

The 2 N tolerance was picked after comparing five sets of tolerances. All five met the recovery and hold targets.

So why bother? With PID we had to invent the two-loop structure and tune five numbers. The same LQR recipe works for the ball-and-plate and the double pendulum, where inventing loops by hand gets much harder.

## Try it on the dashboard

Choose **LQR** under Control and press Play.

1. Set **Accepted force** to 0.5 N, then 10 N, and push the cart each time.
2. Set **Accepted cart error** to 0.5 m. LQR stops caring much where the cart is.
3. Hold a steady push with the slider. Compare where the cart settles with LQR and with PID.
4. Double the **Pole length**. LQR still uses the old model. Does it cope?

## Run it yourself

```powershell
.venv\Scripts\python systems\cart_pendulum\lesson3_lqr.py
```
