# MPC compared with LQR

Simulated. Written by the lesson6 script.

| Target | Required | LQR | MPC | MPC result |
| --- | --- | --- | --- | --- |
| Recover from a 10° lean | within 3 s | 0.63 s | 0.66 s | Pass |
| Hold the cart for 30 s | within ±0.05 m | ±0.014 m | ±0.014 m | Pass |

| Other measurements | LQR | MPC |
| --- | --- | --- |
| Largest lean caught without hitting the rail end | 33° | 37° |
| Effort to recover from 10° | 3.6 N²·s | 3.2 N²·s |
| Off centre under a steady 1 N push | 0.052 m | 0.062 m |
| Recovery with lesson 4's sensor noise | Not in 10 s | Not in 10 s |

Furthest the cart gets from the centre. MPC was told to stay within 0.9 m.

| Start: position, outward lean | LQR | MPC |
| --- | --- | --- |
| 0.4 m, 25° | 0.907 m | 0.899 m |
| 0.6 m, 20° | 0.993 m | 0.908 m |
| 0.75 m, 10° | 0.970 m | 0.901 m |
| 0.8 m, 5° | 0.958 m | 0.901 m |

How far ahead MPC plans. The third column starts at 0.75 m, leaning 10° outwards. Times are from one PC and change from run to run.

| Look-ahead | Largest lean caught | Furthest cart | Typical plan | Slowest plan |
| --- | --- | --- | --- | --- |
| 0.02 s | 34° | 0.960 m | 0.02 ms | 0.4 ms |
| 0.1 s | 37° | 0.901 m | 0.03 ms | 1.0 ms |
| 0.2 s | 37° | 0.901 m | 0.05 ms | 0.4 ms |
| 0.5 s | 37° | 0.901 m | 0.10 ms | 1.4 ms |
| 1.0 s | 37° | 0.901 m | 0.18 ms | 2.7 ms |
