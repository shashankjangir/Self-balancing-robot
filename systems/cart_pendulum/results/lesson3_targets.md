# LQR compared with PID

Simulated. Written by the lesson3 script.

| Target | Required | PID | LQR | LQR result |
| --- | --- | --- | --- | --- |
| Recover from a 10° lean | within 3 s | 0.58 s | 0.63 s | Pass |
| Hold the cart for 30 s | within ±0.05 m | ±0.014 m | ±0.014 m | Pass |

| Other measurements | PID | LQR |
| --- | --- | --- |
| Largest starting lean recovered | 32° | 33° |
| Off centre under a steady 1 N push | 0.000 m | 0.052 m |
| Effort to recover from 10° | 2.9 N²·s | 3.6 N²·s |
