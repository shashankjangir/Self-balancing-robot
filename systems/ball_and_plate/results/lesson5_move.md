# From corner to corner

Simulated. Written by the lesson script.

283 mm along the diagonal, with the usual noise and the Kalman filter. 20 random seeds.

| Method | Typical arrival within 10 mm | Slowest | Furthest past the corner | Largest command | Distance left after 1.1 s | Fell off |
| --- | --- | --- | --- | --- | --- | --- |
| LQR, one jump | 0.98 s | 0.98 s | 7.3 mm | 12.0° | 2.6 mm | 0 of 20 |
| Plan with feedback | 0.95 s | 1.86 s | 6.8 mm | 12.0° | 6.3 mm | 0 of 20 |
| Plan, no feedback | never | never | 0.0 mm | 12.0° | 69.7 mm | 0 of 20 |

Plans of other lengths, 5 seeds each. Sudden means a low price on changes of tilt.

| Planned time | Sudden: arrives | Goes past by | Smooth: arrives | Goes past by |
| --- | --- | --- | --- | --- |
| 1.0 s | 1.71 s | 16.5 mm | 1.48 s | 9.7 mm |
| 1.1 s | 1.59 s | 10.0 mm | 0.95 s | 6.7 mm |
| 1.3 s | 1.11 s | 4.8 mm | 1.10 s | 3.2 mm |
| 1.6 s | 1.37 s | 2.3 mm | 1.35 s | 1.7 mm |
