# MPC compared with LQR

Simulated. Written by the lesson script.

| Target | Required | LQR | Result | MPC | Result |
| --- | --- | --- | --- | --- | --- |
| 100 mm away to within ±10 mm | within 3 s | 0.75 s | Pass | 0.76 s | Pass |
| Follow the circle, RMS error | under 15 mm | 4.8 mm | Pass | 5.0 mm | Pass |

Furthest from the middle in x or y. The plate ends at 150 mm, and MPC was told 130 mm. The filtered runs have the usual noise. The last column has perfect sensors.

| Test | LQR, filter | MPC, filter | MPC, no filter |
| --- | --- | --- | --- |
| Stop at 125 mm, from the other side | 133 mm | 129 mm | 136 mm |
| Stop at 140 mm, from the other side | 149 mm | 131 mm | 139 mm |
| Circle that leaves the plate | falls off | 143 mm | falls off |

The same tests for MPC with the filter, for different prices on passing the limit.

| Price | Stop at 140 mm | Circle that leaves the plate |
| --- | --- | --- |
| 100 | 149 mm | falls off |
| 10 | 133 mm | falls off |
| 1 | 131 mm | 143 mm |
| 0.1 | 137 mm | falls off |

| Tilt limit given to MPC | Arrives from 100 mm | Largest command |
| --- | --- | --- |
| 12° | 0.75 s | 12.0° |
| 6° | 0.77 s | 6.0° |
| 3° | 0.87 s | 3.0° |

Time to plan, on one busy PC: typically 0.18 ms, at most 1.3 ms.
