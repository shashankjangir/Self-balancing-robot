# Double pendulum, lesson 8: wrap-up

Every method, on the same tests.

![Knocked over, calmed, and swung up again](../systems/double_pendulum/results/lesson8_knocked_over.gif)

Here the swing-up controller balances, is hit with 25 N for 0.4 s, falls, and is balanced again 9.67 s after the start of the video.

## Results

All simulated.

| Test | PID, lower rod | PID, upper rod | PID, bend | LQR | MPC | Learned |
|---|---|---|---|---|---|---|
| Recover from 3°, same way (5 s) | Fail | 2.15 s, pass | 1.32 s, pass | 0.87 s, pass | 0.88 s, pass | Not trained yet |
| Recover from 3°, opposite ways (5 s) | Fail | 1.55 s, pass | 2.12 s, pass | 0.93 s, pass | 0.99 s, pass | Not trained yet |
| Upright for 30 s from 0.5° (±1°) | Fail | ±1.11°, fail | ±0.62°, pass | ±0.74°, pass | ±0.72°, pass | Not trained yet |
| Largest lean caught, same way | 0° | 6.8° | 18.5° | 16.2° | 17.2° | Not trained yet |
| Largest lean caught, opposite ways | 0° | 6.0° | 6.2° | 8.5° | 8.5° | Not trained yet |
| Usual noise, no filter: recovered | 0 of 10 | 0 of 10 | 10 of 10 | 0 of 10 | 0 of 10 | Not trained yet |
| Usual noise, filter: recovered | 0 of 10 | 10 of 10 | 9 of 10 | 10 of 10 | 10 of 10 | Not trained yet |

| Test | Plan with feedback | Learned |
|---|---|---|
| Swing up and stay within ±1° (15 s) | 4.24 s, pass | Not trained yet |

## What worked

- **LQR with the Kalman filter** is the best all-round choice for balancing.
- **The planned swing-up** reached the top every time, including with 20% errors in the masses and the usual sensor noise.
- **PID on the bend** passed every balancing target. The plan had expected PID to do badly.

## What failed, and why

| Failure | Reason |
|---|---|
| PID on the lower rod always falls | Holding that rod still hides the fall of the other one |
| PID on the upper rod misses ±1° by 0.11° | It throws the lower rod about to catch the upper one |
| PID on the bend runs off the rail with a 0.1° sensor error or a steady push | Its I term keeps adding up an error that never goes away |
| LQR without a filter slams the motor | Speeds worked out from noisy angles are mostly noise |
| With noise, LQR and the filter stay within ±1° from the first moment in only 8 of 20 runs | The filter needs a moment to find the speeds |
| Swing-up fails with 4 times the hinge friction | Energy lost in the hinges is hard to put back |

## Limits of the simulation

- The force on the cart is instant and exact. A real motor has delay, friction and gear play.
- Sensor noise is random with no steady error, except in one test of lesson 2.
- The rods are perfectly stiff and move in one plane. Nothing collides, so rods pass through the rail.
- The computer is always fast enough. Nothing here says that a small microcontroller could keep up.

The physical robot of phase 6 is the two-wheel robot. There is no plan to build this one.

## Interview questions

**1. What makes this harder than one pendulum?**
There is a second way to fall, with the rods folding, that doubles every 63 ms instead of 125 ms. And there is still only one motor for three moving parts.

**2. Can a PID balance it?**
In our simulation yes, if it watches the angle between the rods and has a PD loop on the cart. It met all balancing targets. But a sensor error of 0.1° drove the cart off the rail in 6 s, so I would not use it on hardware.

**3. Why did PID on the lower rod fail?**
The transfer function from force to that angle has a zero at +8.0, between unstable poles at 4.9 and 11.0. That limits any controller that sees only this angle. The best gains we found still let errors grow at 0.5 per second.

**4. Why do the LQR gains on the two angles have opposite signs?**
To catch the upper rod, its hinge must move under it. The hinge is the top of the lower rod, and to tip that rod right the cart must be pushed left.

**5. Why did a gentler LQR catch larger leans?**
It reaches the 20 N limit later. Accepting 1 N of force gave a catch of 21.2°, and accepting 10 N gave 8.0°. Once the force is cut off, LQR's calculation no longer holds.

**6. How did you know that your equations were right?**
I compared them with MuJoCo's accelerations at 1,000 random states. The largest relative gap was about 1e-14. Two separate descriptions are unlikely to share a mistake.

**7. Why use an extended Kalman filter?**
A swing-up passes through every angle, and a linear model about upright is wrong for most of them. The extended filter linearises about its present estimate. With it, 20 of 20 noisy swing-ups settled. Without it, none did.

**8. How was the swing-up found?**
By direct collocation: 120 pieces, with the physics as a rule for each. It ran from 60 random starts, because the optimiser finds only the best plan near its guess. The efforts ranged from 16 to 148 N²·s.

**9. Why does the plan need feedback, even with a perfect model?**
The plan is only nearly exact between its points, and near the top small errors double every 63 ms. Without feedback it failed in every case.

**10. What did MPC add?**
Little for catching leans: 17.2° against 16.2°. It helped at the end of the rail, where it stopped at 1.379 m and LQR went to 1.451 m. Its price is a solve at every step.

**11. What would you check before building it?**
Steady sensor errors, motor delay and hinge friction. The results depend on all three, and only the first and last were tested, in simulation.

## Run it yourself

All lessons at once, about 3 minutes with two processes:

```powershell
.venv\Scripts\python systems\double_pendulum\lessons_double_pendulum.py
```
