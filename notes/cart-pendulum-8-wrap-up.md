# Cart pendulum, lesson 8: wrap-up

Every method on the same tests, then the questions an interviewer might ask.

![The pole swinging up from hanging and balancing](../systems/cart_pendulum/results/lesson5_swing_up.gif)

## Balancing

All results are simulated. Recovery must be within 3 s, and the cart must stay within ±0.05 m for 30 s.

| Method | Recovers from 10° | Furthest cart in 30 s | Off centre under 1 N | Effort | Recovery, wrong model | Recovers with noise |
|---|---|---|---|---|---|---|
| PID | 0.58 s, pass | ±0.014 m, pass | 0.000 m | 2.9 N²·s | 0.63 s | 0 of 5 |
| LQR | 0.63 s, pass | ±0.014 m, pass | 0.052 m | 3.6 N²·s | 1.23 s | 0 of 5 |
| LQR and Kalman filter | 0.63 s, pass | ±0.014 m, pass | 0.105 m | 3.5 N²·s | 1.34 s | 5 of 5 |
| MPC | 0.66 s, pass | ±0.014 m, pass | 0.062 m | 3.2 N²·s | 1.32 s | 0 of 5 |
| Learned | Not trained yet | | | | | |

"Wrong model" makes the cart 20% heavier, the pole 30% heavier and the cart friction five times higher, without telling the controller. "Noise" is lesson 4's: 0.5° and 2 mm.

## Swinging up

It must be upright within 10 s.

| Method | Upright after | Effort | Wrong model | With noise |
|---|---|---|---|---|
| Energy | 2.89 s, pass | 26.3 N²·s | 3.51 s | Never |
| Optimised plan | 2.42 s, pass | 12.1 N²·s | 2.36 s | Never |
| Learned | Not trained yet | | | |

## What we learned

- **With perfect sensors, every method that we designed passes.** The differences show up when something goes wrong.
- **The filter mattered more than the choice of controller.** PID, LQR and MPC all fail with noisy sensors. Adding the Kalman filter to LQR fixes it.
- **Only PID removes the error from a steady push,** because it is the only one with an I term.
- **MPC earns its cost near the limits.** Lesson 6 showed that it catches larger leans and keeps away from the end of the rail.
- **A plan needs feedback.** Lesson 5 showed that the same plan without feedback fails when the model is slightly wrong.
- **The swing-ups still fail with noise.** The filter of lesson 4 is only right near upright. An extended Kalman filter was written later, in [control.py](../common/control.py), and is used from the two-wheel robot on. It has not been tested on this system's swing-ups.

## Limits of the simulation

There is no motor delay, no friction that sticks, no backlash and no bending. The force arrives at once and exactly. The MPC's answer is treated as instant. A real cart would do worse than these numbers.

## Interview questions

**1. Why is the inverted pendulum a standard control problem?**
It is unstable, so doing nothing fails. It has two things to control, the cart and the pole, but only one motor. And it is simple enough to derive by hand. A two-wheel robot has the same structure.

**2. How fast does it fall, and why does that matter?**
A small lean doubles about every 0.125 s. The controller has to measure and act many times within that. We use 250 steps a second, which is about 31 steps per doubling.

**3. Why does your PID have two loops?**
One PID has one output and one target, but both the angle and the position matter. The inner loop holds a lean. The outer loop asks for a small lean that brings the cart home. The outer loop must be slower, so that the inner one looks instant to it.

**4. LQR pushes the cart away from the centre when it is off centre. Is the sign wrong?**
No. The cart must first move out so that the pole tips inwards, and then it follows the pole home. That shows up as a zero on the unstable side of the transfer function, so every good controller has to do it.

**5. How did you choose LQR's weights?**
With Bryson's rule: one over the square of the error I accept. I accepted 0.1 m, 5° and 2 N. I compared five sets, and all of them met the targets.

**6. Is LQR better than PID because it is optimal?**
Not by itself. It is optimal for the cost I wrote, on a linear model. PID was slightly faster here and has no offset under a steady push. LQR's advantage is that the same recipe works for systems where designing loops by hand is hard.

**7. Why did PID and LQR fail with a noisy sensor?**
They work out speeds from the difference of two measurements 4 ms apart. That turned 0.5° of noise into an error of about 177° per second. The Kalman filter brought it down to 1.8° per second by using the model as well.

**8. What does a Kalman filter do, in one sentence?**
It predicts the next state with the model, then moves that prediction part of the way towards the measurement, depending on which of the two it trusts more.

**9. What went wrong when you built the filter?**
Its covariance matrix slowly lost its symmetry to rounding. On an unstable system that error grows, and the filter broke. The Joseph form of the update keeps the matrix symmetric, and that fixed it.

**10. What does MPC add to LQR?**
Limits. It uses the same model and cost, but it plans knowing that the force stops at 10 N and that the rail ends. It caught a 37° lean where LQR managed 33°. Its price is solving an optimisation in every 4 ms step. The slowest took about 3 ms on a PC.

**11. How did you find the swing-up motion?**
With direct collocation. I cut 2.5 s into 60 pieces and let an optimiser choose all states and forces together, with the equations of motion as rules. The answer depends on the first guess, so I tried six and kept the gentlest.

**12. How do you know that your simulation is right?**
I derived the equations by hand and wrote them separately from the MuJoCo model. The accelerations agree at 1,000 random states, and the energy stays constant when friction is off. That checks the model against the maths. It does not check it against a real cart, which I have not built.

## Run it yourself

```powershell
.venv\Scripts\python systems\cart_pendulum\lesson8_wrap_up.py
```
