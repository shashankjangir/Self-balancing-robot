# Every method on the same tests

Simulated. Written by the lesson script.

| Test | Required | PID | LQR | MPC | Learned |
| --- | --- | --- | --- | --- | --- |
| Recover from a 5° lean, slowest of 8 directions | within 3 s | 0.96 s (Pass) | 0.78 s (Pass) | 0.81 s (Pass) | Not trained yet |
| Hold position for 30 s | within ±0.10 m | ±0.020 m (Pass) | ±0.016 m (Pass) | ±0.016 m (Pass) | Not trained yet |
| Recoveries within 3 s with sensor noise and filter | 20 of 20 | 20 of 20 | 20 of 20 | 20 of 20 | Not trained yet |
| Largest lean caught along x | - | 15° | 13° | 15° | Not trained yet |
| Largest lean caught diagonally | - | 20° | 18° | 21° | Not trained yet |
| Target moved 1 m along x: arrives after | - | not in 6 s | falls | 2.61 s | Not trained yet |
| Target moved 1 m diagonally: arrives after | - | not in 6 s | 2.27 s | 2.50 s | Not trained yet |
| Off centre after 30 s of a steady 5 N push | - | 0.000 m | 0.257 m | 0.264 m | Not trained yet |
| 5° recovery, body 14 kg instead of 9 and 10 cm higher | - | 3.92 s | 1.26 s | 1.37 s | Not trained yet |

The saved plans, followed with feedback, arrive after: move: 2.41 s, diagonal: 2.41 s.
