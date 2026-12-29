# Double pendulum, lesson 3: LQR

In lesson 2 we had to guess which angle to watch. LQR watches everything.

## What is new

Almost nothing, and that is the point. The recipe is exactly the one in [cart pendulum lesson 3](cart-pendulum-3-lqr.md):

1. Linearise about upright.
2. Say how much error and force you accept.
3. Let the Riccati equation find the gains.

Only the sizes change. $A$ is now 6 by 6, and $K$ has six gains instead of four. The same code, `Lqr` in [control.py](../common/control.py), serves every system in this project.

| We accept | Value |
|---|---|
| Cart error | 0.2 m |
| Lean of either rod | 3° |
| Force | 2 N |

## The gains

$$F = -K s$$

| Gain on | Value |
|---|---|
| Cart position $x$ | 9.2 N/m |
| Lower angle $\theta_1$ | −110.5 N/rad |
| Upper angle $\theta_2$ | 191.4 N/rad |
| Cart speed $v$ | 12.9 N·s/m |
| Lower speed $\omega_1$ | 4.3 N·s/rad |
| Upper speed $\omega_2$ | 23.3 N·s/rad |

**The two angles have opposite signs.** Leaning the lower rod right gives a push right, as always. Leaning the upper rod right gives a push *left*. LQR found by itself that the lower rod must be used as a tool to catch the upper one.

It also reacts mostly to the *difference* between the angles. That is the bend from lesson 2. LQR uses the bend too, but it also knows how the rods lean as a pair.

## Results

Simulated, with perfect measurements. The PID is the one on the bend.

| Target | Required | PID | LQR |
|---|---|---|---|
| Recover from 3°, same way | within 5 s | 1.32 s, pass | 0.87 s, pass |
| Recover from 3°, opposite ways | within 5 s | 2.12 s, pass | 0.93 s, pass |
| Upright for 30 s from 0.5° | within ±1° | ±0.62°, pass | ±0.74°, pass |

![PID and LQR compared](../systems/double_pendulum/results/lesson3_comparison.png)

| Other measurements | PID | LQR |
|---|---|---|
| Largest lean caught, same way | 18.5° | 16.2° |
| Largest lean caught, opposite ways | 6.2° | 8.5° |
| Effort to recover from 3°, same way (force squared, added over time) | 0.50 N²·s | 1.06 N²·s |
| Effort to recover from 3°, opposite ways | 7.52 N²·s | 6.60 N²·s |

LQR is quicker in both cases and stronger where it matters most, when the rods fold. The PID is gentler when both rods lean the same way, and even catches a slightly larger lean there. So LQR is not better at everything. Its real advantages are the ones lesson 2 measured: it survives a steady push and a sensor that is slightly wrong.

**Leaning opposite ways is much harder.** The limit drops from about 16° to 8.5°, because the folding pattern doubles every 63 ms and soon asks for more than 20 N.

## A gentle controller catches more

| Accepted force | Recovery | Peak force | Largest lean caught |
|---|---|---|---|
| 1 N | 1.03 s | 2.2 N | 21.2° |
| 2 N | 0.87 s | 4.2 N | 16.2° |
| 5 N | 0.71 s | 10.2 N | 11.0° |
| 10 N | 0.65 s | 19.7 N | 8.0° |

This surprised us. An aggressive LQR reaches the motor's limit sooner. From then on, the real force is smaller than the one it asked for, and its calculation no longer holds. A controller that asks for less stays honest for longer.

We use 2 N. It was picked after comparing 1.5, 2, 3 and 5 N, all of which met the balancing targets.

## Try it on the dashboard

Choose **LQR**.

1. Start at 8° and −8°, then at 9° and −9°.
2. Set **Accepted force** to 10 N and try 15° on both rods. Then try 1 N.
3. Move **Wanted cart position** to 0.8 m. Watch which way the cart goes first.
4. Drag the upper rod with the mouse while it balances.

## Run it yourself

```powershell
.venv\Scripts\python systems\double_pendulum\lessons_double_pendulum.py 3
```
