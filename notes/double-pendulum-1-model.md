# Double pendulum, lesson 1: two rods, one motor

The cart pendulum had one rod. Now a second rod is hinged to the top of the first, and there is still only one force.

![Both rods falling with no controller](../systems/double_pendulum/results/lesson1_fall.gif)

## The system

| Symbol | Meaning | Value |
|---|---|---|
| $M$ | Cart mass | 0.6 kg |
| $m_1$, $L_1$ | Lower rod | 0.2 kg, 0.4 m |
| $m_2$, $L_2$ | Upper rod | 0.15 kg, 0.4 m |
| $b$ | Friction on the cart | 0.1 N s/m |
| $c$ | Friction in each hinge | 0.001 N m s/rad |
| $F$ | Force on the cart | at most ±20 N |
| $x$ | Cart position | rail ends at ±1.5 m |
| $\theta_1$, $\theta_2$ | Angle of each rod | 0 is upright, positive leans right |

Both angles are measured **from upright**, not from the other rod. If the lower rod leans 10° and the upper one stands straight, then $\theta_1 = 10°$ and $\theta_2 = 0$. This keeps the equations shorter. MuJoCo measures the second hinge against the first rod instead, so the code converts.

The state now has six numbers: $[x, \theta_1, \theta_2, v, \omega_1, \omega_2]$, the last three being the speeds.

Three things can move, and one motor moves them. A system with fewer motors than ways to move is called **underactuated**. The cart pendulum was too (two and one), but here the gap is wider.

## The equations of motion

The method is the one in [cart pendulum lesson 1](cart-pendulum-1-model.md): write the energies, then apply Lagrange's rule to each coordinate.

The centre of the lower rod is at $x + \tfrac{L_1}{2}\sin\theta_1$ sideways. The upper rod starts where the lower one ends, so its centre is at

$$x + L_1\sin\theta_1 + \tfrac{L_2}{2}\sin\theta_2 \quad\text{sideways},\qquad L_1\cos\theta_1 + \tfrac{L_2}{2}\cos\theta_2 \quad\text{up}$$

Three combinations of mass and length appear again and again, so give them names:

$$h_1 = m_1\tfrac{L_1}{2} + m_2 L_1,\qquad h_2 = m_2\tfrac{L_2}{2},\qquad h_3 = m_2 L_1 \tfrac{L_2}{2}$$

Lagrange's rule then gives three equations, one for each coordinate:

$$(M+m_1+m_2)\,\dot v + h_1\cos\theta_1\,\dot\omega_1 + h_2\cos\theta_2\,\dot\omega_2 = F - bv + h_1\sin\theta_1\,\omega_1^2 + h_2\sin\theta_2\,\omega_2^2$$

$$h_1\cos\theta_1\,\dot v + (\tfrac13 m_1 + m_2)L_1^2\,\dot\omega_1 + h_3\cos(\theta_1-\theta_2)\,\dot\omega_2 = h_1 g\sin\theta_1 - h_3\sin(\theta_1-\theta_2)\,\omega_2^2 - c\omega_1 + c(\omega_2-\omega_1)$$

$$h_2\cos\theta_2\,\dot v + h_3\cos(\theta_1-\theta_2)\,\dot\omega_1 + \tfrac13 m_2L_2^2\,\dot\omega_2 = h_2 g\sin\theta_2 + h_3\sin(\theta_1-\theta_2)\,\omega_1^2 - c(\omega_2-\omega_1)$$

What to notice:

- The first two terms of each right-hand side have the same shapes as in the cart pendulum: gravity pushes a leaning rod further over.
- The $h_3$ terms are new. They are the two rods pulling on each other through the hinge.
- All three accelerations appear in all three equations. To find them, collect the numbers in front of them in a 3 by 3 table, the **mass matrix**, and solve. [double_pendulum.py](../systems/double_pendulum/double_pendulum.py) writes that solution out, so it can handle thousands of states at once.

## Two ways to fall

Near upright, any small fall is a mixture of two patterns:

| Pattern | Grows at | Doubles every |
|---|---|---|
| Both rods lean the same way, the upper one 1.8 times as much | 4.93 per second | 141 ms |
| The rods lean opposite ways and fold up | 11.01 per second | 63 ms |

The first is like the single pendulum, which doubled every 125 ms. The second is **twice as fast**. It is the hard part of this system: in the time it takes to blink, it can grow tenfold.

From a start of 1° on both rods, with no controller:

| Lean passes | Lower rod | Upper rod |
|---|---|---|
| 10° | 0.38 s | 0.39 s |
| 30° | 0.53 s | 0.50 s |
| 90° | 0.75 s | 0.73 s |

## Can we trust the simulation?

![MuJoCo and the equations give the same motion](../systems/double_pendulum/results/lesson1_fall.png)

| Check | Result |
|---|---|
| Accelerations at 1,000 random states and forces | Match to 14 digits |
| A fall solved separately from the equations | Largest gap 0.00002° in 2 s, 0.004° in 4 s |
| Energy with friction switched off | Stays constant, apart from tiny rounding by the solver |

Notice how the gap grows between 2 s and 4 s. A freely tumbling double pendulum is **chaotic**: a tiny difference keeps growing. So no plan can be played back blindly for long. We will see this in lesson 5.

As before, this shows that the model matches the equations, not that it matches a real machine.

## The targets

The plan set three targets. The motor limit (±20 N) and the exact wording below were fixed before any controller was run. The controller runs 250 times a second.

| Target | How it is measured |
|---|---|
| Recover from 3° on both rods within 5 s | Start still. Both rods are within ±1° from 5 s on, and the cart does not hit the end of the rail. Done twice: leaning the same way (3°, 3°) and opposite ways (3°, −3°). Both must pass |
| Upright for 30 s | Start still with both rods at 0.5°. Both stay within ±1° for the whole 30 s |
| Swing up within 15 s | Start hanging still. Both rods are within ±1° from 15 s on |

## Try it on the dashboard

Choose **Double pendulum**, leave the controller off, and press Play.

1. Set both angles to 1°, then to 1° and −1°. Compare how soon each falls.
2. Slow it down to 0.1× and watch the rods fold.
3. Set both angles to 180° and drag the upper rod with the mouse. Let go.
4. Double the **Upper rod length**. Does it fall faster or slower?

## Run it yourself

```powershell
.venv\Scripts\python systems\double_pendulum\lessons_double_pendulum.py 1
```
