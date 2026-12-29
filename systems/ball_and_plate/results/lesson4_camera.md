# More about the filter

Simulated. Written by the lesson script.

LQR with a slower camera, 5 random seeds.

| Camera | Arrives within 3 s | Slowest | Circle under 15 mm | Worst RMS |
| --- | --- | --- | --- | --- |
| 250 Hz, Kalman filter | 5 of 5 | 0.75 s | 5 of 5 | 4.9 mm |
| 50 Hz, no filter | 0 of 5 | 3.82 s | 0 of 5 | 17.7 mm |
| 50 Hz, filter thinks every picture is new | 5 of 5 | 0.73 s | 5 of 5 | 4.8 mm |
| 50 Hz, filter skips old pictures | 5 of 5 | 0.76 s | 5 of 5 | 4.9 mm |

LQR and the filter, with and without room for speed changes that no servo made.

| Unknown change of speed | Off centre, bench 1° off level | Shoved at 0.2 m/s: ball gets to |
| --- | --- | --- |
| 0.0 m/s | 27.0 mm | 68.5 mm |
| 0.02 m/s | 12.7 mm | 42.2 mm |
| 0.2 m/s | 9.9 mm | 31.9 mm |
