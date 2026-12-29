# Balancing with noisy sensors

Simulated. Written by the lesson4 script.

| Controller | Sensor noise | Recovers in 3 s | Slowest | Holds ±0.05 m | Furthest |
| --- | --- | --- | --- | --- | --- |
| PID | 0.5°, 2 mm | 0 of 20 | never upright | 0 of 20 | ±0.417 m |
| LQR | 0.5°, 2 mm | 0 of 20 | never upright | 0 of 20 | ±1.061 m |
| LQR and Kalman filter | 0.5°, 2 mm | 20 of 20 | 1.65 s | 20 of 20 | ±0.042 m |
| LQR and Kalman filter | 1.0°, 4 mm | 4 of 20 | never upright | 18 of 20 | ±0.071 m |

| Pole speed worked out by | Typical error |
| --- | --- |
| Differences of the sensor | 177°/s |
| Kalman filter | 1.8°/s |
