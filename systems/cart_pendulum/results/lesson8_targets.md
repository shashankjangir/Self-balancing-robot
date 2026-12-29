# Every method on the same tests

Simulated. Written by the lesson8 script.

Balancing. Recovery must be within 3 s, and the cart must stay within ±0.05 m.

| Method | Recovers from 10° | Furthest cart in 30 s | Off centre under 1 N | Effort | Recovery, wrong model | Recovers with noise |
| --- | --- | --- | --- | --- | --- | --- |
| PID | 0.58 s, pass | ±0.014 m, pass | 0.000 m | 2.9 N²·s | 0.63 s | 0 of 5 |
| LQR | 0.63 s, pass | ±0.014 m, pass | 0.052 m | 3.6 N²·s | 1.23 s | 0 of 5 |
| LQR and Kalman filter | 0.63 s, pass | ±0.014 m, pass | 0.105 m | 3.5 N²·s | 1.34 s | 5 of 5 |
| MPC | 0.66 s, pass | ±0.014 m, pass | 0.062 m | 3.2 N²·s | 1.32 s | 0 of 5 |
| Learned: balance | Not trained yet |  |  |  |  |  |

Swinging up from hanging. It must be upright within 10 s.

| Method | Upright after | Effort | Wrong model | With noise |
| --- | --- | --- | --- | --- |
| Energy | 2.89 s, pass | 26.3 N²·s | 3.51 s | Never |
| Optimised plan | 2.42 s, pass | 12.1 N²·s | 2.36 s | Never |
| Learned: swing-up | Not trained yet |  |  |  |

Wrong model: cart 0.6 kg, pole 0.26 kg and cart friction 0.5 N·s/m, instead of 0.5, 0.2 and 0.1. Noise: that of lesson 4.
