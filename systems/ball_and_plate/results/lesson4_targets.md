# Noisy sensors, with and without the filter

Simulated. Written by the lesson script.

Camera noise 1 mm, tilt noise 0.2°, 20 random seeds.

| Controller | Filter | Arrives within 3 s | Slowest | Circle under 15 mm | Worst RMS |
| --- | --- | --- | --- | --- | --- |
| PID | none | 3 of 20 | never | 2 of 20 | 17.9 mm |
| PID | Kalman | 20 of 20 | 0.74 s | 20 of 20 | 3.5 mm |
| LQR | none | 6 of 20 | never | 0 of 20 | 19.3 mm |
| LQR | Kalman | 20 of 20 | 0.76 s | 20 of 20 | 4.9 mm |

| Speed worked out by | Typical error, LQR from 100 mm |
| --- | --- |
| No filter | 367 mm/s |
| Kalman filter | 6 mm/s |
