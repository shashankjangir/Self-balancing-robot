# Ballbot, lesson 1: standing on one ball

A robot that stands on a single ball can fall in every direction. This lesson builds it, shows it falling, and finds out that the problem is really two problems we already know.

![The ballbot falling with no controller](../systems/ballbot/results/lesson1_fall.gif)

## The machine

The body stands on a ball. Three motors turn the ball underneath it, through three **omniwheels**: wheels with small rollers round the rim, which drive forwards but slide freely sideways. When the ball rolls, the robot moves, in any direction, without having to turn first.

| Symbol | Meaning | Value |
|---|---|---|
| $m_b$, $r$ | Ball mass and radius (a hollow ball) | 2.5 kg, 0.11 m |
| $m$ | Body mass | 9 kg |
| $l$ | Ball's centre to the body's centre of mass | 0.40 m |
| $I$ | Body's inertia about its centre of mass | 0.397 kg m² |
| $c$ | Friction between the body and the turning ball | 0.02 N m s/rad |
| $T_x$, $T_y$ | Motor torque that rolls the ball towards +x or +y | at most ±3 N m each |

## Two leans, eight numbers

On the cart pendulum one angle described the pole. Here the body can lean towards x, towards y, or anywhere between. Take the direction the body points, "up" along its middle, as an arrow $u$. Then:

$$\theta_x = \operatorname{atan2}(u_x, u_z) \qquad \theta_y = \operatorname{atan2}(u_y, u_z)$$

$\theta_x$ is the lean you see from the front, and $\theta_y$ is the lean you see from the side. The arrow does not change when the robot turns on the spot, so the two leans always refer to the room and not to the robot's own front.

The state has eight numbers: $x, y, \theta_x, \theta_y$ and how fast each one changes.

**What we left out: which way it faces.** The robot can also turn about its vertical axis. We do not control that. Friction in the drive slows any turning, and turning does not tip it over (lesson 3 measures this). Leaving it out saves two states and one input.

## The equations, for one direction

Look at x only. Three facts are enough:

- The ball rolls without slipping, so it turns by $\varphi = x/r$.
- The body's centre of mass is at $x + l\sin\theta$ sideways and $l\cos\theta$ above the ball's centre.
- The motor sits **between** the two. It turns the ball one way and the body the other way.

The energies are those of a cart and pole, plus the energy of the spinning ball, $\tfrac12 I_b\dot\varphi^2$. For a hollow ball $I_b = \tfrac23 m_b r^2$, so the spin acts like extra mass:

$$M = m + m_b + I_b/r^2 = 13.2\text{ kg} \qquad J = I + ml^2 = 1.84\text{ kg m}^2$$

Lagrange's method, as in [cart pendulum lesson 1](cart-pendulum-1-model.md), gives:

$$M\ddot x + ml\cos\theta\,\ddot\theta = \frac{\tau}{r} + ml\sin\theta\,\dot\theta^2$$

$$ml\cos\theta\,\ddot x + J\ddot\theta = mgl\sin\theta - \tau$$

where $\tau = T - c\,(\dot x/r - \dot\theta)$ is the motor torque less friction.

Compare this with the cart pendulum. The left side is the same. On the right, $\tau/r$ takes the place of the force on the cart. The new part is the $-\tau$ in the second line: **the motor also pushes the body back**. If the robot leans right, a torque that rolls the ball right helps twice. It moves the ball back under the body, and it turns the body upright.

For y the equations are the same, with $y$, $\theta_y$ and $T_y$.

## Is it fair to split it in two?

The two halves are exact when the robot leans along x or along y. Between them they are an approximation, because the body really moves in 3D. So we measured it. We let the robot fall for 0.1 s in MuJoCo and compared how fast it was then leaning:

| Starting lean | Error, leaning along x | Error, halfway between x and y |
|---|---|---|
| 5° | 0.1% | 0.3% |
| 10° | 0.0% | 0.9% |
| 20° | 0.0% | 1.9% |
| 30° | 0.0% | 0.8% |
| 40° | 0.0% | 3.7% |

At the leans where balancing happens, treating x and y apart costs less than 1%. This is called **decoupling**. It means that every method from the cart pendulum can be used here, twice.

## Can we trust the simulation?

![MuJoCo and the equations](../systems/ballbot/results/lesson1_check.png)

In MuJoCo nobody says "rolls without slipping". The ball rests on the floor and grips it through friction. That contact gives a little, so the match is very close but not perfect. Over 200 random starts and torques along x or y, each lasting 0.1 s, the largest gaps were:

| Number | Largest gap |
|---|---|
| Position | 0.08 mm |
| Lean | 0.017° |
| Speed | 3.2 mm/s |
| Lean rate | 0.56°/s |

Left alone, a lean grows like $e^{6.30t}$ and doubles every 0.110 s. From 1° it passes 10° at 0.47 s, 30° at 0.66 s and 60° at 0.80 s.

## From two torques to three wheels

The simulation puts the torque straight between body and ball. **The three wheels you see are only drawn.** Their slipping, their rollers and the squeeze on the ball are not simulated. But we can work out what they would have to do, and use that to choose honest limits.

![From two torques to three wheels](../systems/ballbot/results/diagram_three_wheels.svg)

The wheels touch the ball $\alpha = 45°$ down from its top, at $\beta_i$ = 90°, 210° and 330° round it. Wheel $i$ pushes the ball's surface sideways with force $f_i = \tau_i / r_w$, where $r_w = 0.05$ m is the wheel's radius. Force times lever arm (a cross product) gives each wheel's part of the torque on the ball:

$$r f_i\,(-\cos\alpha\cos\beta_i,\ -\cos\alpha\sin\beta_i,\ \sin\alpha)$$

Add up the three and solve for the wheels. The three angles are evenly spaced, so the answer is short:

$$\tau_i = \frac{r_w}{r}\left[-\frac{2}{3\cos\alpha}\,(t_x\cos\beta_i + t_y\sin\beta_i) + \frac{t_z}{3\sin\alpha}\right]$$

Here $(t_x, t_y, t_z)$ is the wanted torque on the ball. Rolling towards +x means turning about the y axis, so $t_y = T_x$ and $t_x = -T_y$. We keep $t_z = 0$.

We assume wheel motors of 2 N m. The most that this allows, with a little in reserve:

| Ball torque | Hardest-working wheel |
|---|---|
| 3 N m towards x or y | 1.29 N m |
| 3 N m towards both at once | 1.76 N m |
| The same size, in the worst direction | 1.82 N m |

So the limit is **±3 N m on each axis**. It was fixed before any controller was tested, together with the targets.

**A warning for a real machine.** At full torque on both axes a rim pushes with 35 N, while the body's weight presses each wheel on the ball with only 42 N. The grip must be 0.84 of the pressing force. Rubber on a dry ball may manage that. A dusty ball will not, and this simulation would not notice.

The motors also switch off beyond 45° of lean, as a real robot would.

## Try it on the dashboard

Choose **Ballbot** and leave Control off.

1. Press Play. It falls from its small starting lean.
2. Press Reset and drag the head with the mouse to pose it. Then press Play.
3. Tap the arrow keys. Left and right drive along x, up and down along y. Try to balance it by hand.
4. Set **Gravity** to 1 m/s². It falls slowly enough to catch.

## Run it yourself

```powershell
.venv\Scripts\python systems\ballbot\lessons_ballbot.py 1
```
