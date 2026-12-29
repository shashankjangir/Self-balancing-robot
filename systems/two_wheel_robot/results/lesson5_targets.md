# Moving 1 m and stopping

Simulated. Written by the lesson script.

Real sensors with a Kalman filter. The plan has no frozen target; these are measurements.

The plan: 5 s, top speed 0.23 m/s, largest lean 5.1°, most volts 4.5.

| Method | Within 5 cm for good | Past the goal | Largest lean | Top speed | Most volts |
| --- | --- | --- | --- | --- | --- |
| Plan with feedback | 4.59 s | -0.020 m | 5.1° | 0.23 m/s | 4.6 V |
| PID, asked for 1 m | 9.06 s | -0.017 m | 6.5° | 0.26 m/s | 7.4 V |
| LQR, asked for 1 m | never | falls | falls | falls | 7.4 V |
| Plan without feedback | never | falls | falls | falls | 7.4 V |

The same plan on a robot that is not as expected.

| Changed | Within 5 cm for good | Off at 12 s |
| --- | --- | --- |
| Same robot | 4.59 s | -0.025 m |
| Body 30% heavier | 4.59 s | -0.025 m |
| Battery at 6.6 V | 4.59 s | -0.025 m |
| Battery at 5 V | 4.59 s | -0.025 m |
| Gearbox friction 0.02 N·m | 4.52 s | -0.035 m |
