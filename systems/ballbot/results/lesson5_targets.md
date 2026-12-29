# Moving 1 m and stopping

Simulated. Written by the lesson script.

Arrived: within 5 cm of the end and within 1° of upright, for good. No target was set for this in the plan.

| Method | Arrived after | Most lean | Most torque on one axis | Effort |
| --- | --- | --- | --- | --- |
| Saved plan, move | 2.41 s | 8.5° | 1.91 N m | 3.9 N²·m²·s |
| Saved plan, diagonal | 2.41 s | 8.5° | 1.34 N m | 3.9 N²·m²·s |
| PID, target moved 1 m along x | not in 6 s | 8.3° | 2.50 N m | 2.0 N²·m²·s |
| LQR, target moved 1 m along x | falls | falls | 3.00 N m | - |
| MPC, target moved 1 m along x | 2.61 s | 12.2° | 3.00 N m | 5.9 N²·m²·s |
| PID, target moved 1 m diagonal | not in 6 s | 8.7° | 1.77 N m | 2.2 N²·m²·s |
| LQR, target moved 1 m diagonal | 2.27 s | 17.6° | 3.00 N m | 14.2 N²·m²·s |
| MPC, target moved 1 m diagonal | 2.50 s | 15.4° | 3.00 N m | 8.7 N²·m²·s |

| The plan along x, followed under other conditions | Arrived after |
| --- | --- |
| The torques alone, without feedback | falls |
| With usual sensor noise and a Kalman filter | 2.41 s |
| Body 2 kg heavier and centre of mass 4 cm higher than planned | 2.74 s |

LQR on a circle: typical distance from the target on the second lap.

| Circle | Told the position only | Told position, speed and lean |
| --- | --- | --- |
| 0.3 m, 8 s per lap | 225 mm | 28 mm |
| 0.5 m, 8 s per lap | 375 mm | 46 mm |
| 0.5 m, 5 s per lap | 570 mm | 109 mm |
