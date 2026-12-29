# Noisy sensors, with and without a Kalman filter

Simulated. Written by the lesson script.

20 runs with different random noise, each leaning in a different direction.

| Controller | Noise | Recovers within 3 s | Slowest | Holds within ±0.10 m | Furthest |
| --- | --- | --- | --- | --- | --- |
| PID, no filter | 1 × usual | 0 of 20 | not in 4 s | 18 of 20 | ±0.106 m |
| LQR, no filter | 1 × usual | 0 of 20 | not in 4 s | 0 of 20 | over 1 m |
| PID and Kalman filter | 1 × usual | 20 of 20 | 1.04 s | 20 of 20 | ±0.040 m |
| LQR and Kalman filter | 1 × usual | 20 of 20 | 0.88 s | 20 of 20 | ±0.029 m |
| LQR and Kalman filter | 5 × usual | 10 of 20 | not in 4 s | not tested | not tested |

Typical error of each estimate (root mean square):

|  | Position | Lean | Speed | Lean rate |
| --- | --- | --- | --- | --- |
| Sensors and differences | 2.0 mm | 0.51 ° | 0.689 m/s | 1.00 °/s |
| Kalman filter | 0.4 mm | 0.05 ° | 0.003 m/s | 0.41 °/s |
