# Cart pendulum, lesson 2: balancing with PID

In lesson 1 the pole fell because nothing reacted to it. Now something does.

![PID catching a 10 degree lean](../systems/cart_pendulum/results/lesson2_pid.gif)

## The idea

250 times a second, the controller measures the pole's angle and the cart's position, then chooses a force. **PID** builds that force from up to three simple reactions to an **error**, the gap between what you have and what you want:

| Term | Reacts to | In plain words |
|---|---|---|
| **P**, proportional | how big the error is now | "Further off, push harder" |
| **I**, integral | how much error has added up over time | "Still off after all this time? Push more" |
| **D**, derivative | how fast things are changing | "Already moving back? Ease off" |

Each term has a **gain**, a number that sets how strongly it reacts. Choosing gains is called **tuning**.

The standard PID **block diagram** looks like this:

![Textbook PID block diagram](../systems/cart_pendulum/results/diagram_pid.svg)

How to read it:

- A **box** multiplies the signal passing through it. $K_d\,s$ means "gain times rate of change", and $K_i/s$ means "gain times the total so far".
- A **circle** ($\Sigma$) is a summing junction: it adds or subtracts its inputs, using the signs beside them.
- A **dot** is one signal going to two places.
- The line running back underneath is the **feedback**. It turns open loop into **closed loop**.

## Building it up

Each column starts with the same 10° lean and adds one more piece.

![Three controllers compared](../systems/cart_pendulum/results/lesson2_build_up.png)

### 1. P on the angle: it swings

$$F = K_p\,\theta$$

If the pole leans right, push the cart right. This stops the fall, but the pole swings from side to side like a spring with no damping. When it reaches upright the push is zero, yet it is still moving, so it goes straight past.

The swing even grows slightly. The controller looks only every 4 ms, so each push is a little late, and late pushes add energy.

There is also a minimum gain. Near upright, P has to beat gravity, which needs $K_p > (M+m)g \approx 6.9$ N/rad. This controller uses 40.

### 2. Adding D: the pole stands, but the cart leaves

$$F = K_p\,\theta + K_d\,\dot\theta$$

D pushes against the motion, so the swing dies out and the pole is upright in under a second.

![Block diagram of the angle loop](../systems/cart_pendulum/results/diagram_angle_loop.svg)

Two differences from the textbook version:

- **The signs at the first circle are swapped.** Pushing right tips the pole left, so the error has to be measured minus wanted for the push to go the right way.
- **D acts on the measured angle, not on the error.** The behaviour is the same here, but a sudden change in the wanted angle would otherwise cause a sharp kick in the force.

The box with the bent line is a **limit** (saturation): the motor can never push harder than 10 N.

But look at the cart. The dashed line shows the problem: $x$ is never fed back. The cart rolls along at a steady speed, hits the end of the rail at about 2.9 s, and the pole falls. **The controller did its job perfectly: nobody told it to care where the cart is.** A controller only controls what you measure and give it an error for.

### 3. Adding a position loop: both behave

One force has to control two things. The trick is to notice how you would move a stick balanced on your hand: to go left, you first let it lean left, then follow it. So **leaning is how the cart travels**.

That gives two loops, one inside the other, called **cascade control**:

![Block diagram of the full cascade controller](../systems/cart_pendulum/results/diagram_cascade.svg)

- The slow outer loop asks for a small lean that will bring the cart home.
- The fast inner loop makes the pole follow that lean, instead of always aiming for 0°.

The two-wheel robot will use the same structure, with wheel speed and position on the outside.

Notice that to return from the right, the cart first moves slightly *further* right, to tip the pole left. It has to go the wrong way first. This is a property of the system, not a flaw in the controller.

## What the I term is for

In a perfect simulation the controller above does not need I. So here is a steady 1 N push on the cart that the controller is not told about, like a slightly tilted rail.

![A steady push with and without the I term](../systems/cart_pendulum/results/lesson2_side_push.png)

This is the "side push" arrow in the cascade diagram, which engineers call a **disturbance**. Without I, the cart settles 0.17 m off centre and stays there. The controller needs some error in order to push at all, so it stops where its push exactly cancels the 1 N. With I, the error keeps adding up until the cart is back at the centre.

I has a danger called **windup**. If the motor is already at its limit, the error keeps adding up without any effect, and that stored amount later causes a big overshoot. [pid.py](../systems/cart_pendulum/pid.py) stops adding while a limit is hit.

## Results

Simulated, with perfect measurements. The targets were fixed in the [project plan](../plans/project-plan.md) before the first run.

| Target | Required | Measured | Result |
|---|---|---|---|
| Recover from a 10° lean | within 3 s | 0.58 s | Pass |
| Hold the cart for 30 s | within ±0.05 m | ±0.014 m | Pass |

It recovers from a starting lean of up to 32°. The third target, swinging up from hanging, belongs to a later lesson: this controller only works near upright.

The gains came from a short comparison of six sets, all of which passed. They work well, but they are not claimed to be the best.

| Gain | Value |
|---|---|
| Angle P | 40 N/rad |
| Angle D | 6 N·s/rad |
| Position P | 0.15 rad/m |
| Position I | 0.05 rad/(m·s) |
| Position D | 0.2 rad·s/m |

**What this does not show yet:** the angle and position are measured perfectly here. Real sensors are noisy, and D makes noise worse because it reacts to every tiny change. Lesson 4 adds noise.

## Try it on the dashboard

Start the dashboard, choose **PID** under Control, and press Play.

1. Tap an arrow key to push the cart. Watch the force plot: the controller answers at once.
2. Set **Angle D** to 0. The pole swings wider and wider until it falls.
3. Restore the settings, then set all three **Position** gains to 0 and push once. The pole stays up while the cart drifts away.
4. Set **Angle P** below 7. It can no longer hold the pole up.

## Run it yourself

```powershell
.venv\Scripts\python systems\cart_pendulum\lesson2_pid.py
```

This writes the table, plots and video in `systems/cart_pendulum/results/`. The block diagrams are drawn by `block_diagrams.py`, in the same folder as the lesson script.
