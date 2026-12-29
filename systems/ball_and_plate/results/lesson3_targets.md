# LQR compared with PID

Simulated. Written by the lesson script.

| Target | Required | PID | Result | LQR | Result |
| --- | --- | --- | --- | --- | --- |
| 100 mm away to within ±10 mm | within 3 s | 0.70 s | Pass | 0.75 s | Pass |
| Follow the circle, RMS error | under 15 mm | 3.4 mm | Pass | 4.8 mm | Pass |

| LQR's gain on | Value |
| --- | --- |
| Position | 2.59 rad/m |
| Tilt | 0.30 |
| Speed | 0.98 rad·s/m |

| Circle, RMS error | PID | LQR |
| --- | --- | --- |
| Goal has a speed | 3.4 mm | 4.8 mm |
| Goal is only a place | 23.7 mm | 24.0 mm |

Arrival from 100 mm, for more and more accepted tilt.

| Accepted tilt | Position gain | Speed gain | Servo lag 0.05 s | Servo lag 0.02 s |
| --- | --- | --- | --- | --- |
| 1° | 0.87 | 0.54 | 1.14 s | 1.64 s |
| 2° | 1.73 | 0.78 | 0.85 s | shakes |
| 3° | 2.59 | 0.98 | 0.75 s | shakes |
| 5° | 4.30 | 1.30 | 0.64 s | shakes |
| 10° | 8.54 | 1.93 | shakes | never |

Speed gain where the simple sum says it must start to shake: 1.94 and 0.78.
