# PID on each axis

Simulated. Written by the lesson script.

| Target | Required | PID | Result |
| --- | --- | --- | --- |
| 100 mm away to within ±10 mm | within 3 s | 0.70 s | Pass |
| Follow the circle, RMS error | under 15 mm | 3.4 mm | Pass |

| Controller | Arrives from 100 mm | Error after 15 s on a 1° bench |
| --- | --- | --- |
| P only | falls off | - |
| P and D | 0.75 s | 5.8 mm |
| PID | 0.70 s | 0.5 mm |
