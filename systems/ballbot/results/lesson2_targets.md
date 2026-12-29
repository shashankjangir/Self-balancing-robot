# PID on the ballbot

Simulated. Written by the lesson script.

| Target | Required | PID |
| --- | --- | --- |
| Recover from a 5° lean, slowest of 8 directions | within 3 s | 0.96 s (Pass) |
| Hold position for 30 s | within ±0.10 m | ±0.020 m (Pass) |

| Lean towards | Recovers from 5° in |
| --- | --- |
| 0° | 0.96 s |
| 30° | 0.96 s |
| 45° | 0.96 s |
| 90° | 0.96 s |
| 135° | 0.96 s |
| 200° | 0.96 s |
| 270° | 0.96 s |
| 330° | 0.96 s |

Largest lean recovered: 15° along x, 20° diagonally.

Off centre after 30 s of a steady 5 N push: 0.501 m without the I term, -0.000 m with it.
