# The Kalman filter

Simulated. Written by the lesson script.

Usual sensor noise, start at 3° on both rods, 20 seeds. Recovered means within ±1° from 5 s to 10 s. Stayed up means never past 45°.

| Law | Filter | Recovered | Stayed up | Typical lean after 5 s | Average push |
| --- | --- | --- | --- | --- | --- |
| PID on the bend | No | 20 of 20 | 20 of 20 | 0.19° | 0.7 N |
| PID on the bend | Yes | 18 of 20 | 20 of 20 | 0.29° | 0.1 N |
| LQR | No | 0 of 20 | 20 of 20 | 0.60° | 11.2 N |
| LQR | Yes | 20 of 20 | 20 of 20 | 0.13° | 0.3 N |

LQR with other amounts of noise, 3 seeds each:

| Noise | On each angle | No filter: stayed up | Typical lean | Filter: stayed up | Typical lean |
| --- | --- | --- | --- | --- | --- |
| 0.1× | 0.01° | 3 of 3 | 0.01° | 3 of 3 | 0.01° |
| 0.3× | 0.03° | 3 of 3 | 0.03° | 3 of 3 | 0.04° |
| 1× | 0.1° | 3 of 3 | 0.60° | 3 of 3 | 0.12° |
| 3× | 0.3° | 0 of 3 | - | 3 of 3 | 0.37° |
| 10× | 1° | 0 of 3 | - | 3 of 3 | 1.22° |
| 20× | 2° | 0 of 3 | - | 3 of 3 | 2.41° |
| 30× | 3° | 0 of 3 | - | 3 of 3 | 3.58° |

30 s from 0.5° with LQR and the filter: 8 of 20 runs stay within ±1°. The largest lean of each run is ±0.68° to ±1.87°.
