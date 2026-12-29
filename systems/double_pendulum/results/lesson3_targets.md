# LQR compared with PID on the bend

Simulated. Written by the lesson script.

| Target | Required | PID | LQR |
| --- | --- | --- | --- |
| Recover from 3° on both, same way | within 5 s | 1.32 s, pass | 0.87 s, pass |
| Recover from 3° on both, opposite ways | within 5 s | 2.12 s, pass | 0.93 s, pass |
| Upright for 30 s from a 0.5° lean | within ±1° | ±0.62°, pass | ±0.74°, pass |

| Gain on | Value |
| --- | --- |
| x_m | 9.2 |
| theta1_rad | -110.5 |
| theta2_rad | 191.4 |
| v_m_s | 12.9 |
| omega1_rad_s | 4.3 |
| omega2_rad_s | 23.3 |

| Other measurements | PID | LQR |
| --- | --- | --- |
| Largest lean caught, same way | 18.5° | 16.2° |
| Effort to recover from 3°, same way | 0.50 N²·s | 1.06 N²·s |
| Largest lean caught, opposite ways | 6.2° | 8.5° |
| Effort to recover from 3°, opposite ways | 7.52 N²·s | 6.60 N²·s |

LQR with other accepted forces, from 3° the same way:

| Accepted force | Recovery | Peak force | Furthest cart | Largest lean caught |
| --- | --- | --- | --- | --- |
| 1 N | 1.03 s | 2.2 N | 0.119 m | 21.2° |
| 2 N | 0.87 s | 4.2 N | 0.100 m | 16.2° |
| 5 N | 0.71 s | 10.2 N | 0.085 m | 11.0° |
| 10 N | 0.65 s | 19.7 N | 0.079 m | 8.0° |
