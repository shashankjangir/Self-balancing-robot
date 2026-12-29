# Swinging up

Simulated. Written by the lesson script.

| Target | Required | Measured | Result |
| --- | --- | --- | --- |
| Swing up from hanging and stay within ±1° | within 15 s | 4.24 s | Pass |

| The plan and the run | Plan | Run |
| --- | --- | --- |
| Duration | 5.0 s | - |
| Peak force | 5.2 N | 6.9 N |
| Effort | 16.1 N²·s | 21.0 N²·s |
| Furthest from the centre | 0.55 m | 0.55 m |

Settling time when the simulated system differs from the model, and the controller is not told:

| System | No feedback | Feedback | Feedback and filter |
| --- | --- | --- | --- |
| Exactly as modelled | Not in 20 s | 4.24 s | 4.31 s |
| Upper rod 20% heavier | Not in 20 s | 4.79 s | 5.34 s |
| Upper rod 20% lighter | Not in 20 s | 4.26 s | 5.26 s |
| Lower rod 20% heavier | Not in 20 s | 4.23 s | 5.26 s |
| Upper rod 5% longer | Not in 20 s | 4.37 s | 5.29 s |
| Cart 20% heavier | Not in 20 s | 4.26 s | 4.35 s |
| Cart friction 5 times higher | Not in 20 s | 4.22 s | 4.27 s |
| Hinge friction 2 times higher | Not in 20 s | 4.23 s | 4.26 s |
| Hinge friction 5 times higher | Not in 20 s | Not in 20 s | Not in 20 s |
| All masses 10% heavier | Not in 20 s | 4.24 s | 4.29 s |

With sensor noise. Up means both rods within 20°. The first column is 1 s to 3 s after the plan ends.

| Noise | Filter | Up at the first try | Up after 15 s | Within ±1° after 15 s |
| --- | --- | --- | --- | --- |
| 0.1× | No | 5 of 5 | 5 of 5 | 5 of 5 |
| 1× | No | 19 of 20 | 19 of 20 | 0 of 20 |
| 1× | Yes | 20 of 20 | 20 of 20 | 20 of 20 |
| 2× | Yes | 5 of 5 | 5 of 5 | 4 of 5 |
| 3× | Yes | 5 of 5 | 5 of 5 | 0 of 5 |
| 5× | Yes | 5 of 5 | 5 of 5 | 0 of 5 |

From 10 random starts, spinning at up to 10 rad/s: up and settled in 10 of 10 within 40 s, after 8.1 s at best and 11.3 s at worst.
