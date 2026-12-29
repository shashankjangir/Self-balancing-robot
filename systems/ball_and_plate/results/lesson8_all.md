# Every method on the same tests

Simulated. Written by the lesson script.

All but the first column use the usual sensor noise and the Kalman filter.

| Method | From 100 mm, perfect sensors | With noise, slowest of 5 | Circle RMS, worst of 5 | Off centre, bench 1° off level | Corner to corner: arrival, past it | Circle that leaves the plate |
| --- | --- | --- | --- | --- | --- | --- |
| PID | 0.70 s | 0.74 s | 3.5 mm | 1.0 mm | 2.51 s, 8.6 mm | falls off |
| LQR | 0.75 s | 0.75 s | 4.9 mm | 12.5 mm | 0.98 s, 6.9 mm | falls off |
| MPC | 0.76 s | 0.76 s | 5.1 mm | 13.0 mm | 0.99 s, 7.0 mm | 143 mm |
| Planned move | - | - | - | - | 0.95 s, 5.9 mm | - |
| Learned | Not trained yet | Not trained yet | Not trained yet | Not trained yet | Not trained yet | Not trained yet |
