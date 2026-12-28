# Cart pendulum, lesson 1: why the pole falls

No controller yet. This lesson builds the system, shows that it falls, and checks that the simulation can be trusted.

![The pole falling with no controller](../systems/cart_pendulum/results/lesson1_fall.gif)

## The system

A cart slides on a rail. A pole is hinged to the cart and swings freely. The only thing we can control is the horizontal force on the cart: **no motor turns the pole directly**. That makes it a good first balancing problem, because a two-wheel robot also stays up by moving its base.

| Symbol | Meaning | Value |
|---|---|---|
| $M$ | Cart mass | 0.5 kg |
| $m$ | Pole mass | 0.2 kg |
| $l$ | Hinge to the pole's centre of mass | 0.3 m (the pole is 0.6 m long) |
| $I$ | Pole's inertia about its centre | 0.006 kg m² |
| $b$ | Friction on the cart | 0.1 N s/m |
| $c$ | Friction in the hinge | 0.001 N m s/rad |
| $F$ | Force on the cart | at most ±10 N |
| $x$ | Cart position | rail ends at ±1 m |
| $\theta$ | Pole angle | 0 is upright, positive leans right |

Four numbers describe the system at any moment, called its **state**: cart position, pole angle, and how fast each is changing. If you know the state and the force, you can work out what happens next.

## Why it falls

Balance the pole perfectly upright and gravity pulls straight down through the hinge, so nothing turns it. This is an **equilibrium**. But lean it slightly and gravity gets a sideways lever arm:

$$\text{turning effect of gravity} = m g l \sin\theta$$

It pushes the pole *further* the way it already leans. More lean gives more push, which gives more lean. That is an **unstable** equilibrium. A hanging pole is the opposite: gravity pulls it back, so it is stable.

Near upright the lean soon grows like $e^{5.54t}$, which means it **doubles about every 0.125 s**. From a start of only 1°:

| Tilt passes | Time |
|---|---|
| 10° | 0.54 s |
| 30° | 0.74 s |
| 90° | 0.97 s |

The first 10° takes more than half of that time, and the rest goes quickly. A controller must act early, while the lean is small.

Notice that the cart moves left as the pole falls right. Nothing outside pushes the pair sideways (apart from a little friction), so when the pole's mass goes one way the cart goes the other.

As a **block diagram**, a force goes in, and an angle and a position come out. Nothing comes back, so this is called **open loop**:

![Open-loop block diagram: force into the cart and pole, angle and position out](../systems/cart_pendulum/results/diagram_open_loop.svg)

## What feedback means

The pole always falls because nothing reacts to it. **Feedback** means measuring what the system is doing and using that to choose the action, over and over:

```text
measure the tilt -> compare with upright -> choose a force -> the pole moves -> measure again
```

If the pole leans right, push the cart right, so that the hinge moves back under the pole. You do the same when balancing a stick on your hand.

A fixed, pre-planned force cannot do this. Any small error or bump doubles about every 0.125 s, and a plan that never looks at the pole cannot correct it. Lesson 2 turns this idea into a PID controller.

## The equations of motion

The pole's centre of mass is at $x + l\sin\theta$ sideways and $l\cos\theta$ up. Using its velocity, the kinetic energy $T$ and potential energy $V$ of the whole system are:

$$T = \tfrac12 (M+m)\dot x^2 + m l \cos\theta\,\dot x\dot\theta + \tfrac12 (I + ml^2)\dot\theta^2, \qquad V = m g l \cos\theta$$

Lagrange's method turns energies into equations of motion. For each coordinate $q$ (first $x$, then $\theta$):

$$\frac{d}{dt}\frac{\partial (T-V)}{\partial \dot q} - \frac{\partial (T-V)}{\partial q} = \text{outside and friction forces on } q$$

This gives one equation for the cart and one for the pole:

$$(M+m)\ddot x + ml\cos\theta\,\ddot\theta = F - b\dot x + ml\sin\theta\,\dot\theta^2$$

$$ml\cos\theta\,\ddot x + (I+ml^2)\ddot\theta = mgl\sin\theta - c\dot\theta$$

What to notice:

- $\ddot x$ and $\ddot\theta$ appear in **both** equations. The cart and pole affect each other, which is why pushing the cart can control the pole.
- $mgl\sin\theta$ is the destabilising push described above.
- $ml\sin\theta\,\dot\theta^2$ is the swinging pole dragging the cart.

[cart_pendulum.py](../systems/cart_pendulum/cart_pendulum.py) solves these two equations for the accelerations.

### Transfer functions

Control engineers often write a system as a **transfer function**: output divided by input, using the Laplace variable $s$. Multiplying by $s$ means "rate of change of", and dividing by $s$ means "added up over time".

Keeping the lean small ($\sin\theta \approx \theta$, $\cos\theta \approx 1$) and ignoring friction, the two equations become:

$$\frac{\Theta(s)}{F(s)} = \frac{-4.55}{s^2 - 31.2} \qquad\qquad \frac{X(s)}{F(s)} = \frac{1.82\,(s^2 - 24.5)}{s^2\,(s^2 - 31.2)}$$

- The bottom is zero at $s = \pm 5.6$. These are **poles**. The positive one is the instability: it gives the growth of about $e^{5.6t}$ (5.54 once friction is included).
- The minus sign says that pushing the cart right tips the pole left.
- The top of the second one is zero at $s = \pm 4.95$. A positive **zero** means the cart has to go the wrong way first, which shows up in lesson 2.

## Can we trust the simulation?

The system is described twice: as parts in [model.xml](../systems/cart_pendulum/model.xml), where MuJoCo works out the motion itself, and as the equations above. If both agree, a mistake in either one is unlikely.

![MuJoCo and the equations give the same motion](../systems/cart_pendulum/results/lesson1_fall.png)

| Check | Result |
|---|---|
| Accelerations at 1,000 random states and forces | Match |
| Full 4 s fall, solved separately from the equations | Largest angle gap under 0.000001° |
| Energy with friction switched off | Stays constant |
| Exactly upright | Balanced, but unstable |
| Force limit and rail ends | Work as intended |

This shows that the model matches the equations, not that it matches a real cart. Real hardware adds motor delay, uneven friction and sensor noise.

## Run it yourself

From the project's main folder in PowerShell:

```powershell
.venv\Scripts\python systems\cart_pendulum\lesson1_fall.py
```

```powershell
.venv\Scripts\python -m pytest
```
