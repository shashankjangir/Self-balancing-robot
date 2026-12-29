# Cart pendulum, lesson 6: MPC

LQR does not know that the motor has a limit or that the rail ends. MPC does.

![MPC catching a 36 degree lean](../systems/cart_pendulum/results/lesson6_mpc.gif)

LQR drops the pole from this 36° start.

## The idea

**MPC** stands for model predictive control. At every step it does three things:

1. **Measure** the state.
2. **Plan** the best forces for the next half second, using the model.
3. **Use only the first force.** Throw the rest away, and start again 4 ms later.

![MPC block diagram](../systems/cart_pendulum/results/diagram_mpc.svg)

It is like driving: you look down the road and plan ahead, but you keep looking and changing the plan.

Throwing the plan away sounds wasteful, but it is where the feedback comes from. Lesson 5 showed that a plan followed blindly fails when the model is slightly wrong. A plan that is remade 250 times a second is always based on what really happened.

## MPC and LQR

MPC uses the same linear model and the same cost as [lesson 3](cart-pendulum-3-lqr.md):

$$J = \sum \left( s^T Q\, s + R F^2 \right)$$

The difference is a list of rules that the plan must obey:

| Limit | Value | Kind |
|---|---|---|
| Force | ±10 N | Hard: never broken |
| Cart position | ±0.9 m (the rail ends at 1 m) | Soft |
| Lean | ±30° | Soft |

LQR can be solved once, on paper, because it has no such rules. With them, there is no single set of gains that is right everywhere, so MPC has to solve the problem again at each step.

**Hard and soft limits.** We decide the force, so that limit can always be kept. Position and lean are different: if the pole starts at 36°, no force can make it 30° right away. With hard limits the problem would have no answer, and the controller would have nothing to do. A **soft** limit may be broken, but at a price far above any ordinary error, so it happens only when there is no better choice.

**What about after the half second?** A plan that ignores the future could finish with the pole about to fall. So we add the cost of everything after the plan ends, as if LQR took over from there. Lesson 3's Riccati equation gives that number.

## The solver

A quadratic cost with straight-line rules is called a **quadratic program**, or QP. It has one lowest point and no false ones, unlike the swing-up in lesson 5. That is why it can be solved quickly and dependably.

The plan has 25 steps of 20 ms. Its unknowns are the states, the forces and the amount by which each soft limit is broken: 179 numbers in all. We use a free solver called **OSQP**. Each solve starts from the last answer, which is nearly right already.

We cap the solver at 500 rounds of improvement, so one hard plan cannot hold everything up. If it stops early, we use the best answer it has.

The code is in [mpc.py](../systems/cart_pendulum/mpc.py).

## Results

Simulated, with perfect measurements.

| Target | Required | LQR | MPC | MPC result |
|---|---|---|---|---|
| Recover from a 10° lean | within 3 s | 0.63 s | 0.66 s | Pass |
| Hold the cart for 30 s | within ±0.05 m | ±0.014 m | ±0.014 m | Pass |

Away from the limits the two are almost the same, as they should be: same model, same cost.

### Near the end of the rail

The cart starts 0.75 m from the centre with the pole leaning 10° outwards. To catch the pole, the cart must first move closer to the end.

![LQR and MPC near the end of the rail](../systems/cart_pendulum/results/lesson6_rail_end.png)

LQR goes to 0.97 m, 3 cm from the end. MPC sees the limit coming, stops at 0.90 m and waits there while the pole tips inwards. The dotted lines are some of the plans it made. They lie almost on top of what really happened, so the model is good here.

| Start: position, outward lean | LQR's furthest | MPC's furthest |
|---|---|---|
| 0.4 m, 25° | 0.907 m | 0.899 m |
| 0.6 m, 20° | 0.993 m | 0.908 m |
| 0.75 m, 10° | 0.970 m | 0.901 m |
| 0.8 m, 5° | 0.958 m | 0.901 m |

In the second row MPC goes 8 mm past its limit. The limit is soft, and the model is only approximate at 20°. This is why the limit is 0.9 m and not 1 m: leave a margin.

### Limiting the lean

Here the cart returns from 0.8 m with three different lean limits.

![Three lean limits](../systems/cart_pendulum/results/lesson6_lean_limits.png)

With a 5° limit, the pole leans to 5° and stays there while the cart picks up speed. With LQR you could only make it gentler everywhere and hope that 5° is never passed. With MPC you just write down the number.

### Other measurements

| Measurement | LQR | MPC |
|---|---|---|
| Largest lean caught without hitting the rail end | 33° | 37° |
| Effort to recover from 10° (force squared, added over time) | 3.6 N²·s | 3.2 N²·s |
| Off centre under a steady 1 N push | 0.052 m | 0.062 m |
| Recovery with lesson 4's sensor noise | Not in 10 s | Not in 10 s |

- **MPC catches larger leans** because it knows that the force stops at 10 N, and plans around it.
- **A steady push still moves it off centre.** The model does not include the push, so every plan is a little wrong in the same way.
- **Noise still defeats it.** Like LQR, it works out speeds from raw differences. It would need a filter in front of it, as in lesson 4. The later systems have that combination.

## How far ahead to look

The third column repeats the 0.75 m start.

| Look-ahead | Largest lean caught | Furthest cart | Typical plan | Slowest plan |
|---|---|---|---|---|
| 0.02 s | 34° | 0.960 m | 0.02 ms | 0.4 ms |
| 0.1 s | 37° | 0.901 m | 0.03 ms | 1.0 ms |
| 0.2 s | 37° | 0.901 m | 0.05 ms | 0.4 ms |
| 0.5 s | 37° | 0.901 m | 0.10 ms | 1.4 ms |
| 1.0 s | 37° | 0.901 m | 0.18 ms | 2.7 ms |

Looking one step ahead sees the end of the rail too late. Beyond 0.1 s these two tests stop improving, because the cost added after the plan already covers the rest. We use 0.5 s, which leaves room to spare.

**Time is the price of MPC.** LQR needs four multiplications. MPC must finish a whole optimisation within the 4 ms between steps. The times above are from one PC and change a little on each run. They say nothing about the ESP32, which is far slower. The simulation also pretends that the answer arrives instantly.

## Which one to choose

- **LQR** when the limits are far away. It is simple, fast and nearly as good.
- **MPC** when working close to the limits is part of the job.

## Try it on the dashboard

Choose **MPC** under Control.

1. Set the start **Cart position** to 0.75 m and **Pole angle** to 10°. Press Play. Then do the same with **LQR**.
2. Set **Look-ahead** to 0.02 s and repeat.
3. Set **Lean limit** to 5° and start from 0.8 m with the pole upright.
4. Lower the **Force limit**. How little force can still catch a 10° lean?
5. Start at 36° with LQR, then with MPC.

If the pole falls past 60°, MPC stops pushing, because its model means nothing there. Press Reset to try again.

## Run it yourself

```powershell
.venv\Scripts\python systems\cart_pendulum\lesson6_mpc.py
```
