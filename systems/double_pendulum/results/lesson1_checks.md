# The model

Simulated. Written by the lesson script.

Largest relative gap between MuJoCo's accelerations and the equations, over 1,000 random states: 1.0e-14

A fall from 1°, worked out by both: largest angle gap 1.9e-05° in the first 2 s, 3.6e-03° in 4 s

Starting still with both rods leaning 1° the same way:

| Lean passes | Lower rod | Upper rod |
| --- | --- | --- |
| 10° | 0.38 s | 0.39 s |
| 30° | 0.53 s | 0.50 s |
| 90° | 0.75 s | 0.73 s |

The two ways it falls:

| Grows at | Doubles every | Upper lean ÷ lower lean |
| --- | --- | --- |
| 4.93 /s | 141 ms | 1.80 |
| 11.01 /s | 63 ms | -1.86 |
