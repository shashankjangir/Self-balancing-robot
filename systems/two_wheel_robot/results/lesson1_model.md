# The model

Simulated. Written by the lesson script.

Lean grows like exp(7.30 t), doubling every 0.095 s.

| Falling from 1°: passes | 10° | 30° | 85° |
| --- | --- | --- | --- |
| Time | 0.41 s | 0.56 s | 0.70 s |

Largest gaps between MuJoCo and the equations up to 30°: 0.06 mm, 0.099°, 0.03 mm/s, 0.09°/s.

One volt upright and still: 1.09 m/s² forwards and -11.2 rad/s² of lean.

| Motor at | Stall torque | Free speed | Robot's top speed |
| --- | --- | --- | --- |
| 12 V | 0.628 N·m | 170 rpm | 0.62 m/s |
| 8.4 V | 0.439 N·m | 119 rpm | 0.44 m/s |
| 7.4 V | 0.387 N·m | 105 rpm | 0.38 m/s |
| 6.6 V | 0.345 N·m | 93 rpm | 0.34 m/s |
