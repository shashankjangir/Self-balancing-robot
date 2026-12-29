# MPC compared with LQR

Simulated. Written by the lesson script.

| Target | Required | LQR | MPC |
| --- | --- | --- | --- |
| Recover from 3° on both, same way | within 5 s | 0.87 s, pass | 0.88 s, pass |
| Recover from 3° on both, opposite ways | within 5 s | 0.93 s, pass | 0.99 s, pass |
| Upright for 30 s from a 0.5° lean | within ±1° | ±0.74°, pass | ±0.72°, pass |

| Other measurements | LQR | MPC |
| --- | --- | --- |
| Largest lean caught, same way | 16.2° | 17.2° |
| Largest lean caught, opposite ways | 8.5° | 8.5° |
| Largest lean caught, lower rod only | 18.2° | 18.2° |
| Largest lean caught, upper rod only | 13.5° | 13.8° |
| Effort to recover from 3°, same way | 1.06 N²·s | 0.87 N²·s |
| Usual noise with the filter: recovered in 20 runs | 20 of 20 | 20 of 20 |

Furthest the cart gets. MPC was told to stay within 1.35 m. The rail ends at 1.5 m.

| Start: cart, outward lean of both rods | LQR | MPC |
| --- | --- | --- |
| 0.9 m, 4° | 1.056 m | 1.063 m |
| 1.1 m, 4° | 1.267 m | 1.274 m |
| 1.2 m, 4° | 1.372 m | 1.351 m |
| 1.3 m, 3° | 1.451 m | 1.379 m |

How far ahead MPC plans. The cart column starts at 1.2 m, both rods leaning 4° outwards. Times are from one PC and change from run to run.

| Look-ahead | Caught, same way | Caught, opposite | Furthest cart | Typical plan | Slowest plan |
| --- | --- | --- | --- | --- | --- |
| 0.02 s | 17.2° | 8.5° | 1.378 m | 0.04 ms | 0.3 ms |
| 0.1 s | 17.2° | 8.5° | 1.377 m | 0.06 ms | 0.5 ms |
| 0.2 s | 17.2° | 8.5° | 1.356 m | 0.08 ms | 0.3 ms |
| 0.5 s | 17.2° | 8.5° | 1.351 m | 0.16 ms | 1.1 ms |
| 1.0 s | 17.2° | 8.5° | 1.351 m | 0.29 ms | 3.2 ms |
