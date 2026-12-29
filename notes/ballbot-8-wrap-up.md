# Ballbot, lesson 8: every method on the same tests

![A planned diagonal move](../systems/ballbot/results/lesson5_move.gif)

## The results

All simulated. The measurements are perfect unless the row says otherwise.

| Test | Required | PID | LQR | MPC | Learned |
|---|---|---|---|---|---|
| Recover from a 5° lean, slowest of 8 directions | within 3 s | 0.96 s, pass | 0.78 s, pass | 0.81 s, pass | not trained yet |
| Hold position for 30 s | within ±0.10 m | ±0.020 m, pass | ±0.016 m, pass | ±0.016 m, pass | not trained yet |
| Recoveries within 3 s with sensor noise and the Kalman filter | 20 of 20 | 20 of 20 | 20 of 20 | 20 of 20 | not trained yet |
| Largest lean caught along x | - | 15° | 13° | 15° | not trained yet |
| Largest lean caught diagonally | - | 20° | 18° | 21° | not trained yet |
| Target jumps 1 m along x, arrives after | - | not in 6 s | **falls** | 2.61 s | not trained yet |
| Target jumps 1 m diagonally, arrives after | - | not in 6 s | 2.27 s | 2.50 s | not trained yet |
| Off centre after 30 s of a steady 5 N push | - | 0.000 m | 0.257 m | 0.264 m | not trained yet |
| 5° recovery with a 14 kg body instead of 9 kg, centre of mass 10 cm higher | - | 3.92 s | 1.26 s | 1.37 s | not trained yet |

The first two rows are the project's targets, fixed before the first test. The "20 of 20" asks the first target of every noisy run. The other rows have no target.

The saved plans of lesson 5 are not balancing controllers, so they are only tested on the move. They arrive after 2.41 s, both along x and diagonally.

## What worked

- **Splitting the problem in two.** Every method treats x and y with the same planar equations, and that is accurate to about 1% at the leans where balancing happens.
- **All three designed controllers meet both targets**, in all eight directions.
- **The Kalman filter** turned 0 of 20 noisy recoveries into 20 of 20, for PID and for LQR.
- **The plan** makes the 1 m move with the least effort of all methods that arrive in time: 3.9, against 5.9 for MPC along x.

## What failed, and why

| Failure | Reason |
|---|---|
| LQR falls when the target jumps 1 m along x | It asks for 9.7 N m from motors that have 3, and tips itself further than it can catch |
| PID takes 10 s to settle after the same jump | Its I term adds up during the trip and carries it 28 cm too far |
| LQR and MPC sit 26 cm off centre under a steady push | They have no I term, and their model does not contain the push |
| PID is slow with a heavier, taller body | Its gains were picked for the normal body. With the heavier one it rocks back and forth several times before it settles. Recovery takes 3.92 s, over the 3 s that the normal robot must meet |
| MPC runs away with a speed limit and a 0.5 s look-ahead | To brake it must first go faster, and the plan ends before that pays off |
| The planned torques without feedback fall over | Small errors double every 0.11 s |

## Which one to choose

- **To stand still:** LQR with the Kalman filter. It is the simplest that does everything required. Add an I term if something pushes steadily.
- **To move on command:** a saved plan for known moves, or MPC with a lean limit for moves that are not known beforehand.
- **PID** is a good start on real hardware, because you can tune one loop at a time.

## What the simulation leaves out

- **The omniwheels.** The torque goes straight into the ball. Real rollers bump, slip and rub, and three wheels must squeeze the ball without letting go. This is the largest gap. At full torque they need a grip of 0.84 (lesson 1).
- **Motors that answer instantly.** Real ones have delay, gear play and less torque at speed.
- **A perfect ball on a flat floor.** Real balls are not quite round, and floors have bumps and slopes.
- **Which way it faces** is known exactly and is not controlled.
- **Sensor bias,** and any time spent on computing.

## Interview questions

**1. A ballbot moves in 3D. Why could you design its controller in 2D?**
Near upright the motion towards x and the motion towards y hardly affect each other. I checked it: after 0.1 s of free fall from a 10° diagonal lean, the planar equations were wrong by 0.9%. LQR agreed, because all gains between x and y came out as zero.

**2. What is different from a cart pendulum?**
The motor sits between the body and the ball, so its torque appears twice: it rolls the ball and it pushes the body back. The spinning ball also acts as extra mass. The rest of the equations are the same.

**3. How do you get from two torques to three omniwheels?**
Each wheel's force times its lever arm gives a torque on the ball. With wheels at 120° the sum is easy to invert, which gives one formula per wheel. With 2 N m motors I could allow 3 N m on each axis, using at most 1.82 N m on any wheel.

**4. Why does the robot catch a larger lean diagonally than along an axis?**
Each axis has its own torque limit, so the limits form a square. At the corner both axes push, which gives √2 times the torque. LQR caught 13° along x and 18° diagonally.

**5. Your LQR fell when the target moved by 1 m. What would you do?**
The error was so large that the motors hit their limit, which LQR does not know about. I compared two solutions. A planned move arrived in 2.41 s with 8.5° of lean. MPC with a lean limit arrived in 2.61 s. Moving the target gradually would be the cheapest option, but I did not measure it.

**6. When can a constraint make MPC worse?**
When the plan is too short to see why breaking it briefly is worth it. With a 0.8 m/s speed limit and a 0.5 s look-ahead, my robot rolled 6.5 m past the start instead of stopping at 1 m. To brake, a ballbot must first speed up. With 1.0 s it stopped at the target.

**7. The solver said "solved" every time. Why did you not trust it?**
"Solved" means that it found the best plan for the question that was asked. Here the question was wrong, because it ended after 0.5 s. Only a test of the complete loop shows that.

**8. Which speed did you have to estimate, and why did it matter?**
The gyroscope gives the lean rates, but nothing measures the ball's speed. Taking differences of positions gave an error of 0.69 m/s, which LQR turned into more than 6 N m of false torque. The Kalman filter brought the error down to 0.003 m/s.

**9. Why did PID survive the noise without a filter when LQR did not?**
Its gain on the ball's speed was about half as large, so the same noise caused less false torque. It still missed the recovery target in every run. A controller that is better with perfect sensors can be worse with real ones.

**10. What happens if the robot starts turning on the spot?**
Nothing bad for balance. The leans are defined in the room, and the torques are turned into the body's axes at every step. It recovered in 0.77 s while turning at 2 rad/s. But nothing brings it back to its old direction, because I left that out.

**11. How do you know that the simulation is right?**
I derived the equations by hand and compared them with MuJoCo at 200 random planar starts. Over 0.1 s the positions agreed within 0.08 mm and the leans within 0.02°. That shows that the two models agree, not that either matches a real robot.

**12. What would you test first on real hardware?**
Whether the wheels slip on the ball. The balance results use far less than the limit, but at full torque on both axes the wheels need a grip of 0.84 of the pressing force, and my simulation cannot show slipping there.

## Try it on the dashboard

1. Run the same start with PID, LQR and MPC, and push each with the mouse.
2. Jump **Target x** by 1 m with each one.
3. Raise **Body mass** to 14 kg and **Centre of mass height** to 0.5 m, and compare PID with LQR.

## Run it yourself

```powershell
.venv\Scripts\python systems\ballbot\lessons_ballbot.py
```

This runs all the lessons. It takes a few minutes. The tests are run with:

```powershell
.venv\Scripts\python -m pytest systems\ballbot
```
