# Double pendulum, lesson 2: which angle should PID watch?

The project plan said that PID would probably do badly here. The answer turned out to be more interesting: it depends on which angle you give it.

## The problem

PID turns **one** error into one action (see [cart pendulum lesson 2](cart-pendulum-2-pid.md)). Here two rods must be kept up. So which angle is "the error"?

We tried three, always with the same structure: one PID loop on an angle, plus a PD loop on the cart position.

![PID on one angle, PD on the cart](../systems/double_pendulum/results/diagram_pid.svg)

| Watches | Why you might choose it |
|---|---|
| The lower rod, $\theta_1$ | It is what the cart moves directly, as in the cart pendulum |
| The upper rod, $\theta_2$ | It is the end you want to keep up |
| The bend, $\theta_2 - \theta_1$ | It is what grows fastest. A single sensor on the second hinge measures it |

$$F = K_p\,e + K_i\!\int\! e\,dt + K_d\,\dot e + C_p\,x + C_d\,v$$

## Finding the gains

Five gains for a system that falls this fast are hard to tune by hand. A program searched instead, in [tune_double_pid.py](../systems/double_pendulum/tune_double_pid.py). It tries thousands of sets and keeps those with the lowest cost, the same cost that LQR will use in lesson 3. It searched twice from different random starts for each angle.

| Watches | P | I | D | Cart P | Cart D | Worst error grows at |
|---|---|---|---|---|---|---|
| Lower rod | 23 | −1490 | 56 | 2.8 | 146 | +0.50 per second |
| Upper rod | −557 | −1490 | −69 | −314 | 11.6 | −0.72 per second |
| Bend | −52 | −119 | −0.8 | −0.79 | −0.69 | −0.46 per second |

The last column decides everything. **Positive means that errors grow**, however slowly, so it must fall. The largest I gain that the search allowed was 1490, and two rows use all of it.

The minus signs look odd. If the upper rod leans right, the cart is pushed *left*. That tips the lower rod right, which carries the upper hinge under the upper rod.

## Results

Simulated, with perfect measurements.

| Target | Required | Lower rod | Upper rod | Bend |
|---|---|---|---|---|
| Recover from 3°, same way | within 5 s | Falls, fail | 2.15 s, pass | 1.32 s, pass |
| Recover from 3°, opposite ways | within 5 s | Falls, fail | 1.55 s, pass | 2.12 s, pass |
| Upright for 30 s from 0.5° | within ±1° | Falls, fail | ±1.11°, fail | ±0.62°, pass |

![Three PIDs from a 1 degree lean](../systems/double_pendulum/results/lesson2_pid.png)

**The obvious choice fails.** Even from a start of 0.1°, the PID on the lower rod is past 30° after 5.65 s. Its swings get larger each time.

**The bend passes all three.** We did not expect this.

## Why the lower rod cannot work

Suppose the controller did its job perfectly and held the lower rod exactly upright. What would the upper rod do? It would fall, and the controller would never know, because it does not look.

In the language of transfer functions, force to $\theta_1$ has a **zero** at $s = +8.0$. That is this hidden fall. It lies between the two unstable poles, at 4.9 and 11.0. To stop the fast fall the controller must react quickly, but a positive zero punishes quick reactions. Here the two demands clash.

From force to the bend, the zeros all lie at or very near 0 (the largest is +0.05), so nothing hidden falls fast. Holding the rods in line does not hide a fast fall: they then move almost like one rod, and the gentle cart loop can manage that.

## What it cannot do

The PID on the bend looks as good as LQR so far. These tests show the price:

| Test | Upper rod | Bend | LQR (lesson 3) |
|---|---|---|---|
| Steady 1 N push for 20 s | 0.003 m off centre | Runs to the end of the rail and falls | 0.109 m off centre |
| Largest jump of the wanted cart position | 0.20 m | 1.00 m | 1.00 m |
| Upper angle sensor reads 0.1° too much | Cart passes 1.4 m after 169 s | Cart passes 1.4 m after 6 s | Still on the rail after 240 s |

The last row matters most. The I term adds up the error for ever. If the sensor is wrong by a tenth of a degree, the sum never stops growing, and the cart must keep moving to balance it. **Every real sensor is a little wrong**, so this PID would run off a real rail within seconds. Lesson 3 needs no I term and does not have this problem.

You cannot simply leave the I term out. In a separate search without it, no set of gains was stable for any of the three angles. The sum is doing hidden work: it carries information about the motion that the controller does not measure.

## Try it on the dashboard

1. Choose **PID on the lower rod** with both angles at 0.5°. Press Play and wait.
2. Choose **PID on the bend** and start from 3° and −3°.
3. While it balances, hold **Push right** gently.
4. Set **Angle I** to 0. How long does it stay up?
5. Choose **PID on the upper rod** and move **Wanted cart position** by 0.4 m at once.

## Run it yourself

```powershell
.venv\Scripts\python systems\double_pendulum\lessons_double_pendulum.py 2
```

To search for the gains again (about a minute):

```powershell
.venv\Scripts\python systems\double_pendulum\tune_double_pid.py
```
