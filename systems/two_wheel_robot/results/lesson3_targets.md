# LQR compared with PID

Simulated. Written by the lesson script.

Perfect sensors. Start: 5° lean.

| Target | Required | PID | LQR | LQR result |
| --- | --- | --- | --- | --- |
| Upright for 30 s | lean under 30° | 5.0° at most | 5.0° at most | Pass |
| Hold position for 30 s | within ±0.10 m | ±0.018 m | ±0.018 m | Pass |

| Other measurements | PID | LQR |
| --- | --- | --- |
| Largest starting lean caught | 17° | 17° |
| Largest push survived | 0.32 N·s | 0.34 N·s |
| Off centre after 15 s of a steady 0.3 N push | +0.001 m | +0.110 m |
| Effort to recover from 5° (volts squared, added over time) | 2.5 V²·s | 1.4 V²·s |

| Asked to jump to | PID | LQR |
| --- | --- | --- |
| 0.2 m | Stays up | Stays up |
| 0.3 m | Stays up | Stays up |
| 0.4 m | Stays up | Stays up |
| 0.5 m | Stays up | Falls |

Volts for each unit of error (metres, radians, seconds).

| Error in | Forward volts | Turn volts |
| --- | --- | --- |
| Distance | 28.9 | -0.00 |
| Lean | 66.8 | -0.00 |
| Heading | -0.0 | -5.69 |
| Speed | 48.9 | -0.00 |
| Lean speed | 6.4 | -0.00 |
| Turning speed | 0.0 | -0.20 |
