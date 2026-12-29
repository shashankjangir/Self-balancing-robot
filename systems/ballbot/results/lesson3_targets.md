# LQR compared with PID

Simulated. Written by the lesson script.

| Target | Required | PID | LQR |
| --- | --- | --- | --- |
| Recover from a 5° lean, slowest of 8 directions | within 3 s | 0.96 s (Pass) | 0.78 s (Pass) |
| Hold position for 30 s | within ±0.10 m | ±0.020 m (Pass) | ±0.016 m (Pass) |

| Other measurements | PID | LQR |
| --- | --- | --- |
| Largest lean caught along x | 15° | 13° |
| Largest lean caught diagonally | 20° | 18° |
| Off centre after 30 s of a steady 5 N push | 0.000 m | 0.257 m |
| Effort for one 5° recovery (torque squared, added over time) | 0.49 N²·m²·s | 0.66 N²·m²·s |
| Most torque of one wheel's motor, 5° diagonal | 0.90 N m | 1.52 N m |

LQR's gains. Each row makes one torque.

|  | x | y | lean x | lean y | x speed | y speed | lean x rate | lean y rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| towards x | -9.66 | 0.00 | -42.01 | 0.00 | -9.57 | 0.00 | -8.40 | 0.00 |
| towards y | 0.00 | -9.66 | 0.00 | -42.01 | 0.00 | -9.57 | 0.00 | -8.40 |

Set turning at 2 rad/s while recovering from 5°: upright after 0.77 s, below 0.1 rad/s after 8.9 s, having turned 343° in 20 s.
