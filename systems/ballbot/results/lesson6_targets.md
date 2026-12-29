# MPC compared with LQR

Simulated. Written by the lesson script.

| Target | Required | LQR | MPC |
| --- | --- | --- | --- |
| Recover from a 5° lean, slowest of 8 directions | within 3 s | 0.78 s (Pass) | 0.81 s (Pass) |
| Hold position for 30 s | within ±0.10 m | ±0.016 m (Pass) | ±0.016 m (Pass) |

| Largest lean caught | LQR | MPC |
| --- | --- | --- |
| Along x | 13° | 15° |
| Diagonally | 18° | 21° |

The target jumps 1 m along x, with three lean limits:

| Lean limit | Most lean | Arrived after | Top speed |
| --- | --- | --- | --- |
| 12° | 12.2° | 2.61 s | 1.06 m/s |
| 8° | 8.0° | 2.76 s | 0.96 m/s |
| 5° | 5.0° | 3.02 s | 0.84 m/s |

The same with a 12° lean limit and a speed limit of 0.8 m/s:

| Look-ahead | Top speed | Furthest along x | Arrived after |
| --- | --- | --- | --- |
| 0.5 s | 1.26 m/s | 6.55 m | not in 6 s |
| 1.0 s | 0.87 m/s | 1.58 m | 4.66 s |
| 1.5 s | 0.90 m/s | 1.39 m | 4.18 s |

Times are from one PC and change from run to run.

| Look-ahead | Unknowns | Typical plan | Slowest plan |
| --- | --- | --- | --- |
| 0.1 s | 68 | 0.09 ms | 23.9 ms |
| 0.5 s | 308 | 0.30 ms | 13.0 ms |
| 1.0 s | 608 | 0.58 ms | 14.2 ms |
