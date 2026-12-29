# Ballbot model

Simulated. Written by the lesson script.

Falling from a lean of 1° grows like e^(6.30 t) and doubles every 0.110 s.

| Tilt passes | Time |
| --- | --- |
| 10° | 0.47 s |
| 30° | 0.66 s |
| 60° | 0.80 s |

200 random planar starts and torques, 0.1 s each. Largest gaps between MuJoCo and the equations: position 0.08 mm, lean 0.017°, speed 3.2 mm/s, lean rate 0.56°/s.

Error of the equations in the lean rate after falling freely for 0.1 s:

| Starting lean | Along x | Halfway between x and y |
| --- | --- | --- |
| 5° | 0.1% | 0.3% |
| 10° | 0.0% | 0.9% |
| 20° | 0.0% | 1.9% |
| 30° | 0.0% | 0.8% |
| 40° | 0.0% | 3.7% |

What 3 N m on the ball asks from the wheels:

| Ball torque | Hardest-working wheel |
| --- | --- |
| 3 N m towards x or y | 1.29 N m |
| 3 N m towards both x and y | 1.76 N m |
| the same size, in the worst direction | 1.82 N m |

Each wheel is pressed on the ball with 41.6 N when the body is still. The force at the rim for the second row is 35.1 N, so the grip must be at least 0.84 times the pressing force.
