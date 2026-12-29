# MPC compared with LQR

Simulated. Written by the lesson script.

Perfect sensors. Start: 5° lean.

| Target | Required | LQR | MPC | MPC result |
| --- | --- | --- | --- | --- |
| Upright for 30 s | lean under 30° | 5.0° at most | 5.0° at most | Pass |
| Hold position for 30 s | within ±0.10 m | ±0.018 m | ±0.019 m | Pass |

| Other measurements | LQR | MPC |
| --- | --- | --- |
| Largest lean caught | 17° | 17° |
| Largest push survived | 0.34 N·s | 0.34 N·s |

Asked to jump to a new position. Time until it is within 5 cm for good.

| Distance | LQR | LQR top speed | MPC | MPC top speed |
| --- | --- | --- | --- | --- |
| 0.2 m | 1.33 s | 0.17 m/s | 1.34 s | 0.17 m/s |
| 0.4 m | 1.76 s | 0.34 m/s | 3.58 s | 0.26 m/s |
| 0.5 m | falls | falls | 3.96 s | 0.26 m/s |
| 1.0 m | falls | falls | 5.85 s | 0.28 m/s |
| 2.0 m | falls | falls | 9.64 s | 0.29 m/s |

MPC asked to go 1 m, with other speed limits.

| Speed limit | Within 5 cm | Fastest it went | Within 5 cm, real sensors |
| --- | --- | --- | --- |
| 0.1 m/s | never | 0.12 m/s | 10.50 s |
| 0.2 m/s | 7.09 s | 0.23 m/s | 5.63 s |
| 0.25 m/s | 5.85 s | 0.28 m/s | 4.75 s |
| 0.3 m/s | 4.99 s | 0.34 m/s | falls |
| 0.4 m/s | never | falls | falls |

How far ahead it plans, asked to go 1 m. Times are from one PC and change from run to run.

| Look-ahead | Within 5 cm | Largest lean caught | Typical plan | Slowest plan |
| --- | --- | --- | --- | --- |
| 0.04 s | falls | 14° | 0.07 ms | 0.3 ms |
| 0.1 s | falls | 14° | 0.07 ms | 0.4 ms |
| 0.2 s | falls | 14° | 0.17 ms | 0.4 ms |
| 0.5 s | 5.85 s | 17° | 0.20 ms | 2.5 ms |
| 1.0 s | 4.17 s | 17° | 0.50 ms | 7.4 ms |
