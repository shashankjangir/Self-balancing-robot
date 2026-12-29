# Ball and plate, lesson 8: wrap-up

Every method on the same tests, what worked, and what did not. Everything here is simulated.

## All results

The first column has perfect sensors. All others use sensor noise and the Kalman filter.

| Method | From 100 mm, perfect sensors | With noise, slowest of 5 | Circle RMS, worst of 5 | Off centre, bench 1° off level | Corner to corner: arrival, past it | Circle that leaves the plate |
|---|---|---|---|---|---|---|
| Required | 3 s | 3 s | 15 mm | - | - | - |
| PID | 0.70 s | 0.74 s | 3.5 mm | 1.0 mm | 2.51 s, 8.6 mm | falls off |
| LQR | 0.75 s | 0.75 s | 4.9 mm | 12.5 mm | 0.98 s, 6.9 mm | falls off |
| MPC | 0.76 s | 0.76 s | 5.1 mm | 13.0 mm | 0.99 s, 7.0 mm | 143 mm |
| Planned move | - | - | - | - | 0.95 s, 5.9 mm | - |
| Learned | Not trained yet | Not trained yet | Not trained yet | Not trained yet | Not trained yet | Not trained yet |

Both targets are met by PID, LQR and MPC. The last three columns have no target. They show where the methods differ. The corner move is one run here, and [lesson 5](ball-and-plate-5-trajectory.md) has 20.

## What worked

- **PID.** Two separate loops are enough, and only PID has an I term. It was the best on a sloping bench and on the circle.
- **The Kalman filter.** Without it, no controller met the targets reliably once the sensors were noisy. It made more difference than the choice of controller.
- **Giving the goal a speed.** This cut the circle error from 24 mm to under 5 mm.
- **MPC at the edge.** It was the only one that kept the ball on the plate when the goal left it.

## What did not work

- **The planned move was no better than letting LQR jump.** The direct way is already good on an open plate.
- **PID on a long move.** Its I term collects error on the way, goes 8.6 mm past the corner and needs 2.5 s to settle.
- **High gains.** The speed gain has a hard ceiling that comes from the ball sitting above the tilt axis. LQR's model does not include this.
- **MPC with a strict limit.** With a high price on the limit, it slammed the plate and threw the ball off.
- **A filter that was too sure of its model.** It looked perfect until the bench was tilted or the ball was flicked.

Most of these have the same cause: the simple model leaves out what a sudden tilt does to the ball.

## Limits of this simulation

- The camera has no delay and no lost pictures. A real one has both.
- The servos have no backlash (free play in the gears) and no smallest step. Both would make the ball wander around the middle.
- The plate is perfectly flat and stiff, and the ball is perfectly round.
- The noise is random and centred on the truth. There is no fixed error, such as a camera that is mounted slightly crooked.
- Nothing here was checked on real hardware.

## Interview questions

**1. Why is the acceleration 5/7 g sin α, and not g sin α?**
The ball has to spin up as well as move. For a solid ball the inertia is 2/5 mr², so it acts as if it had 7/5 of its mass. MuJoCo gave 0.609 m/s² at 5°, against 0.611 by hand.

**2. Does a heavier ball need other gains?**
No. The mass cancels. In our test a 0.03 kg ball and a 0.26 kg ball rolled with the same acceleration to within 0.001 m/s². A hollow ball would differ, because its factor is 3/5 and not 5/7.

**3. Is this system unstable, like an inverted pendulum?**
No. A level plate with a ball at rest is neutral: the error neither grows nor shrinks. But P control alone makes it unstable. In our test the ball swung wider and fell off, so it needs D.

**4. Why can you use two separate PID loops?**
Each input moves one direction, and the coupling is only a factor of cos α, at least 0.978 here. LQR was free to mix the directions and chose gains of 0 between them.

**5. The ball follows the path exactly, but 24 mm late. What is wrong?**
The goal has a position but no speed, so the speed term brakes the ball all the time. Adding the goal speed brought the error down to 4.8 mm with LQR.

**6. You replace the servo with a faster one, and the plate starts to shake. Why?**
The ball sits above the tilt axis. A sudden tilt kicks it the wrong way, and a faster servo kicks harder. The speed gain must stay below T / (5/7 H). That is 1.94 at a lag of 0.05 s and 0.78 at 0.02 s. Lower the gain, filter the speed or bring the ball closer to the axis.

**7. How do you get the speed from a camera?**
Not by plain differences: 1 mm of noise at 250 Hz gave an error of 367 mm/s. A Kalman filter brought it down to 6 mm/s, by using the model and the measured tilt.

**8. The camera is five times slower than the control loop. What do you do?**
Predict at every step, and correct only when a new picture arrives. At 50 Hz our results were about the same as at 250 Hz. I would measure the delay next, because this simulation has none.

**9. When does MPC earn its extra work here?**
Only near the edge. In the middle it matches LQR within 0.01 s. With a goal that left the plate, LQR lost the ball and MPC kept it at 143 mm.

**10. Your MPC threw the ball off the plate while trying to respect a limit. How?**
The price on the limit was so high that it slammed the plate for a violation of a millimetre. Its model does not know that this kicks the ball. Lowering the price from 100 to 1 solved it in our tests.

**11. Was trajectory optimisation useful?**
Not for speed. The plan arrived in 0.95 s and a plain LQR jump in 0.98 s, and the plan's slowest run was worse. It would matter with obstacles, or when the direct way does not work, as in the pendulum's swing-up.

**12. Which one would you put on a real plate?**
PID with the Kalman filter. It met both targets, it was the best on the circle, and its I term handles a bench that is not level. I would add MPC only if the ball had to work close to the edge.

## Run it yourself

This makes every table, plot and video again, in two to three minutes:

```powershell
.venv\Scripts\python systems\ball_and_plate\lessons_ball_and_plate.py
```
