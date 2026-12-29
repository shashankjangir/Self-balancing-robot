# Every method on the same tests

Simulated. Written by the lesson script.

Real sensors: noise, a 1° accelerometer bias and a 0.5°/s gyro bias. The shared Kalman filter, except for the C++ controller, which has its own complementary filter.

| Method | Upright 30 s | Holds ±0.10 m for 30 s | Static pitch error (2°) | Largest lean caught | Largest push survived | 1 m move, within 5 cm |
| --- | --- | --- | --- | --- | --- | --- |
| PID | Pass | ±0.029 m, Pass | 0.26°, Pass | 15° | 0.18 N·s | 9.06 s |
| PID in C++, own filter | Pass | ±0.042 m, Pass | 1.45°, Pass | 13° | 0.32 N·s | 8.49 s |
| LQR | Pass | ±0.035 m, Pass | 0.26°, Pass | 16° | 0.22 N·s | falls |
| MPC | Pass | ±0.037 m, Pass | 0.26°, Pass | 14° | 0.18 N·s | 4.74 s |
| Planned move | - | - | - | - | - | 4.59 s |
| Learned | Not trained yet | Not trained yet | Not trained yet | Not trained yet | Not trained yet | Not trained yet |

Are the motors fast enough? Perfect sensors, and controllers that know the motor and battery. The push lasts 0.1 s, on the centre of mass.

| Battery and motor | Stall torque each | Top speed | LQR: largest lean | LQR: largest push | MPC: largest push |
| --- | --- | --- | --- | --- | --- |
| Full, 8.4 V | 0.44 N·m | 0.44 m/s | 20° | 0.40 N·s | 0.38 N·s |
| Nominal, 7.4 V | 0.39 N·m | 0.38 m/s | 17° | 0.34 N·s | 0.34 N·s |
| Low, 6.6 V | 0.35 N·m | 0.34 m/s | 15° | 0.30 N·s | 0.30 N·s |
| Very low, 6.0 V | 0.31 N·m | 0.31 m/s | 14° | 0.28 N·s | 0.28 N·s |
| 7.4 V, 34:1 gearbox | 0.28 N·m | 0.53 m/s | 22° | 0.48 N·s | 0.46 N·s |
| 6.6 V, 34:1 gearbox | 0.25 N·m | 0.47 m/s | 20° | 0.42 N·s | 0.40 N·s |
| 7.4 V, 20:1 gearbox | 0.17 N·m | 0.88 m/s | 29° | 0.78 N·s | 0.76 N·s |

The robot is not what the controller believes. Real sensors.

| Changed | LQR with Kalman: furthest in 30 s | Largest push | C++: furthest in 30 s | Largest push |
| --- | --- | --- | --- | --- |
| As modelled | ±0.035 m | 0.22 N·s | ±0.042 m | 0.32 N·s |
| No rotor inertia | ±0.038 m | 0.24 N·s | ±0.054 m | 0.36 N·s |
| Half the rotor inertia | ±0.035 m | 0.22 N·s | ±0.041 m | 0.34 N·s |
| Twice the rotor inertia | ±0.031 m | 0.18 N·s | ±0.058 m | 0.28 N·s |
| Body 30% heavier | ±0.035 m | 0.26 N·s | ±0.043 m | 0.40 N·s |
| Centre of mass at 0.05 m | ±0.031 m | 0.32 N·s | ±0.043 m | 0.32 N·s |
| Centre of mass at 0.11 m | ±0.042 m | 0.14 N·s | ±0.079 m | 0.30 N·s |
| Gearbox friction 0.02 N·m | ±0.039 m | 0.20 N·s | ±0.048 m | 0.30 N·s |
| Slippery floor, grip 0.2 | ±0.033 m | 0.22 N·s | ±0.042 m | 0.32 N·s |
