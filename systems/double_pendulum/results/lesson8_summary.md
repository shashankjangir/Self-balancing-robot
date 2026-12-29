# Every method on the same tests

Simulated. Written by the lesson script.

| Test | PID, lower | PID, upper | PID, bend | LQR | MPC | Learned |
| --- | --- | --- | --- | --- | --- | --- |
| Recover from 3° on both, same way (within 5 s) | Not in 10 s, fail | 2.15 s, pass | 1.32 s, pass | 0.87 s, pass | 0.88 s, pass | Not trained yet |
| Recover from 3° on both, opposite ways (within 5 s) | Not in 10 s, fail | 1.55 s, pass | 2.12 s, pass | 0.93 s, pass | 0.99 s, pass | Not trained yet |
| Upright for 30 s from a 0.5° lean (within ±1°) | Falls, fail | ±1.11°, fail | ±0.62°, pass | ±0.74°, pass | ±0.72°, pass | Not trained yet |
| Largest lean caught, same way | 0.0° | 6.8° | 18.5° | 16.2° | 17.2° | Not trained yet |
| Largest lean caught, opposite ways | 0.0° | 6.0° | 6.2° | 8.5° | 8.5° | Not trained yet |
| Usual noise, no filter: recovered | 0 of 10 | 0 of 10 | 10 of 10 | 0 of 10 | 0 of 10 | Not trained yet |
| Usual noise, filter: recovered | 0 of 10 | 10 of 10 | 9 of 10 | 10 of 10 | 10 of 10 | Not trained yet |

| Test | Plan with feedback | Learned |
| --- | --- | --- |
| Swing up and stay within ±1° (within 15 s) | 4.24 s, pass | Not trained yet |
