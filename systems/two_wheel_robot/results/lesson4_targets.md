# Filters compared

Simulated. Written by the lesson script.

The same LQR in the first three rows. Real sensors, 20 sets of random noise, 30 s from a 5° lean.

| Estimate from | Upright for 30 s | Holds ±0.10 m | Furthest | Static pitch error at most 2° | Worst |
| --- | --- | --- | --- | --- | --- |
| No filter | 0 of 20 | 0 of 20 | falls | 0 of 20 | falls |
| Complementary filter | 20 of 20 | 19 of 20 | ±0.102 m | 20 of 20 | 1.55° |
| Kalman filter | 20 of 20 | 20 of 20 | ±0.044 m | 20 of 20 | 0.27° |
| C++: PID, complementary filter | 20 of 20 | 19 of 20 | ±0.157 m | 20 of 20 | 1.55° |
| C++, held still for 1 s first | 20 of 20 | 20 of 20 | ±0.046 m | 20 of 20 | 1.55° |

Typical error while being pushed (the plot): accelerometer 4.1°, complementary 1.96°, Kalman 1.29°.

Other accelerometer biases, 20 s, one set of noise.

| Accelerometer bias | Complementary: pitch error | Furthest | Kalman: pitch error | Furthest |
| --- | --- | --- | --- | --- |
| 0° | 0.46° | ±0.031 m | 0.26° | ±0.044 m |
| 1° | 1.46° | ±0.069 m | 0.26° | ±0.035 m |
| 2° | 2.46° | ±0.109 m | 0.27° | ±0.028 m |
| 3° | 3.46° | ±0.149 m | 0.27° | ±0.028 m |
| 5° | 5.46° | ±0.231 m | 0.28° | ±0.029 m |
