# The model checked against MuJoCo

Simulated. Written by the lesson script.

Gentle waves: 6° tilts on both axes for 3 s.

| Number | Largest gap |
| --- | --- |
| Ball position | 11.7 mm |
| Tilt | 0.34° |
| Ball speed | 43.7 mm/s |

Sudden 5° command: largest speed gap in 0.5 s.

| Equations | Largest gap |
| --- | --- |
| Simple | 42.8 mm/s |
| With the offset | 5.0 mm/s |
| Ball goes backwards by | 1.28 mm |

Acceleration on a plate held at 5°. By hand: 0.611 m/s² rolling, 0.855 sliding.

| Ball | Acceleration in MuJoCo |
| --- | --- |
| Steel, 0.26 kg, 20 mm radius | 0.609 m/s² |
| Same size, 0.03 kg | 0.610 m/s² |
| Small, 10 mm radius | 0.608 m/s² |
| No friction | 0.853 m/s² |
