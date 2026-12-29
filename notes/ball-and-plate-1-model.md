# Ball and plate, lesson 1: a ball that will not stay put

A new system: a ball rolls freely on a plate, and two servos tilt the plate. This lesson builds it, works out how it moves, and checks that against MuJoCo.

![The ball rolling off a level plate](../systems/ball_and_plate/results/lesson1_roll_off.gif)

## What is new here

- **Two directions at once.** The ball moves in x and in y, and there are two motors.
- **No falling over.** A pole that leans falls faster and faster. A ball at rest on a level plate just stays there. But if it rolls, nothing stops it, and it leaves the plate. This is called **neutral**: it neither runs away by itself nor comes back.
- **Following.** We will ask the ball to follow a moving target, not only to stay in one place.

| Symbol | Meaning | Value |
|---|---|---|
| $x, y$ | Ball position on the plate, from its middle | plate ends at ±150 mm |
| $\alpha$ | Tilt x. Positive lowers the +x side, so the ball speeds up towards +x | at most ±12° |
| $\beta$ | Tilt y. The same for y | at most ±12° |
| $u_x, u_y$ | The tilts that we ask the servos for | at most ±12° |
| $r$ | Ball radius | 20 mm |
| $m$ | Ball mass | 0.26 kg, solid steel |
| $T$ | Servo lag | 0.05 s |

The state has six numbers: $[x, y, \alpha, \beta, \dot x, \dot y]$.

## Where the 5/7 comes from

Take one direction, with the plate held at a tilt $\alpha$. Two things pull on the ball along the plate: gravity, $mg\sin\alpha$, and friction $f$, which acts where the ball touches the plate and points uphill.

$$m\ddot x = mg\sin\alpha - f$$

Friction also makes the ball turn. A solid ball has inertia $I=\tfrac25 mr^2$, and rolling without slipping means that it turns at $\dot x / r$:

$$I\,\frac{\ddot x}{r} = f\,r \quad\Rightarrow\quad f = \tfrac25 m\ddot x$$

Put the second into the first:

$$m\ddot x + \tfrac25 m\ddot x = mg\sin\alpha \quad\Rightarrow\quad \ddot x = \tfrac57\, g\sin\alpha$$

So 2 parts in 7 of gravity's pull go into spinning the ball. **The mass has cancelled, and so has the radius.** A heavy ball and a light one roll the same way.

A ball needs friction to roll. The slope may be at most $\tan\alpha = 3.5\mu$ before it slips. At 12° that needs only $\mu = 0.06$, and our plate has 0.8.

## The whole model

A servo does not reach the wanted tilt at once. We say that it closes the gap at a speed in proportion to the gap. This is a **first-order lag**: after $T = 0.05$ s, 63% of the gap is gone.

$$\dot\alpha = \frac{u_x-\alpha}{T} \qquad \dot\beta = \frac{u_y-\beta}{T}$$

$$\ddot x = \tfrac57\, g\sin\alpha \qquad \ddot y = \tfrac57\, g\cos\alpha\sin\beta$$

The $\cos\alpha$ is there because the y tilt sits on top of the x tilt. It is never below 0.978, so the two directions are nearly independent.

![One axis as a chain](../systems/ball_and_plate/results/diagram_chain.svg)

Each $1/s$ box is a running total. The command has to pass through the servo and two totals before it shows up as a position. That is why the controller has to look ahead: when the ball arrives at the middle, it is too late to start braking.

## What the simple equations leave out

They pretend that the ball is a point on the tilt axis. In truth its centre is above the axis, so tilting the plate also carries the ball sideways. With $H = 8 + 1.4 \times 20 = 36$ mm, the full equation in one direction is:

$$\ddot x = \tfrac57\left(g\sin\alpha + x\dot\alpha^2 - H\ddot\alpha\right)$$

- $x\dot\alpha^2$ is the **centrifugal** term: a turning plate throws the ball outwards.
- $H\ddot\alpha$ is the **contact offset**: a sudden tilt first moves the ball the *wrong way*.

We design with the simple equations and test on MuJoCo, which includes everything. Lesson 3 shows that the offset matters more than it looks.

## Can we trust the simulation?

![MuJoCo and the equations](../systems/ball_and_plate/results/lesson1_check.png)

Left: slow waves of 6° on both axes. Right: a sudden command of 5°.

| Check | Result |
|---|---|
| Waves, 3 s: largest gap in position | 11.7 mm |
| Waves: largest gap in tilt | 0.34° |
| Sudden command: largest gap in speed, simple equations | 42.8 mm/s |
| The same with the offset included | 5.0 mm/s |

The gap in the first row comes mostly from what we left out, and it adds up because nothing corrects it. With feedback it does not add up.

On a plate held at 5° the hand calculation gives 0.611 m/s² for rolling and 0.855 m/s² for sliding:

| Ball | Acceleration in MuJoCo |
|---|---|
| Steel, 0.26 kg, 20 mm radius | 0.609 m/s² |
| Same size, 0.03 kg | 0.610 m/s² |
| 10 mm radius | 0.608 m/s² |
| No friction | 0.853 m/s² |

## The targets, and how they are measured

The numbers come from the [project plan](../plans/project-plan.md). These sentences were fixed before any controller was tested.

- **Reach:** the ball starts still, 100 mm from the middle, 30° round from the x axis. From 3 s onwards it stays within 10 mm of the middle. A run lasts 6 s.
- **Follow:** the ball starts still in the middle. The goal goes round a circle of 60 mm radius once every 6 s. The first turn does not count. Over the next two turns, the RMS distance between ball and goal is under 15 mm. (RMS is a kind of average that counts large errors more.)

The controller runs 250 times a second.

## Try it on the dashboard

Choose **Ball and plate** and leave Control on manual.

1. Set the start position and speeds to 0 and press Play. Nothing happens. Now give the ball a small start speed.
2. Try to stop the ball in the middle with the arrow keys. This is hard, and shows what the controller has to do.
3. Change **Ball mass** and repeat the same tilt. Nothing changes.
4. Set **Plate friction** to 0. The ball now slides, and picks up speed faster.
5. Pause, drag the ball somewhere else, and press Play.

## Run it yourself

```powershell
.venv\Scripts\python systems\ball_and_plate\lessons_ball_and_plate.py 1
```
