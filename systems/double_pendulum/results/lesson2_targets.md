# PID on one angle

Simulated. Written by the lesson script.

| Target | Required | PID on the lower rod | PID on the upper rod | PID on the bend |
| --- | --- | --- | --- | --- |
| Recover from 3° on both, same way | within 5 s | Not in 10 s, fail | 2.15 s, pass | 1.32 s, pass |
| Recover from 3° on both, opposite ways | within 5 s | Not in 10 s, fail | 1.55 s, pass | 2.12 s, pass |
| Upright for 30 s from a 0.5° lean | within ±1° | Falls, fail | ±1.11°, fail | ±0.62°, pass |

The best gains the search found. Growth is that of the worst error: it must be negative.

| Watches | P | I | D | Cart P | Cart D | Growth |
| --- | --- | --- | --- | --- | --- | --- |
| Lower | 23 | -1490 | 56 | 2.8 | 146 | +0.50 /s |
| Upper | -557 | -1490 | -69 | -314 | 11.6 | -0.72 /s |
| Bend | -52 | -119 | -0.8 | -0.79 | -0.69 | -0.46 /s |

PID on the lower rod, starting at only 0.1°: past 30° after 5.65 s

| Other measurements | PID on the upper rod | PID on the bend | LQR (lesson 3) |
| --- | --- | --- | --- |
| Off centre after 20 s of a steady 1 N push | 0.003 m | Falls | 0.109 m |
| Largest jump of the wanted cart position (tried up to 1 m) | 0.20 m | 1.00 m | 1.00 m |
| Upper angle sensor reads 0.1° too much | Cart passes 1.4 m after 169 s | Cart passes 1.4 m after 6 s | Still on the rail after 240 s |
