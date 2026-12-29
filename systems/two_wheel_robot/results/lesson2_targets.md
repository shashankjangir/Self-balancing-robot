# PID, in Python and in C++

Simulated. Written by the lesson script.

Start: 5° lean. Real sensors have noise, a 1° accelerometer bias and a 0.5°/s gyro bias.

| Target | Required | PID, perfect sensors | PID, real sensors | C++, real sensors | C++ result |
| --- | --- | --- | --- | --- | --- |
| Upright for 30 s | lean under 30° | 5.0° at most | 6.1° at most | 5.7° at most | Pass |
| Hold position for 30 s | within ±0.10 m | ±0.018 m | ±0.050 m | ±0.042 m | Pass |
| Static pitch error | at most 2° | 0.00° | 1.45° | 1.45° | Pass |

| Knocked over by | Its own estimate at cut-off | True lean then | After truly passing 30° | Motors stay off |
| --- | --- | --- | --- | --- |
| +0.6 N·s | 30.8° | 31.3° | 5 ms | Yes |
| +1.0 N·s | 30.9° | 31.8° | 5 ms | Yes |
| -0.6 N·s | 30.9° | 35.7° | 19 ms | Yes |
| -1.0 N·s | 30.1° | 35.5° | 13 ms | Yes |

IMU unplugged: the motors are off 12 ms after the last sample. Fault: no fresh IMU data for 12 ms.

Asked to go 1 m, with different top speeds for the position loop (perfect sensors).

| Allowed to ask for | Fastest it went | There within 5 cm | Result |
| --- | --- | --- | --- |
| 0.10 m/s | 0.18 m/s | 10.26 s | Stays up |
| 0.15 m/s | 0.24 m/s | 8.11 s | Stays up |
| 0.20 m/s | 0.32 m/s | 7.23 s | Stays up |
| 0.25 m/s | 0.48 m/s | never | Falls |
| 0.30 m/s | 0.47 m/s | never | Falls |

|  | Python | C++ |
| --- | --- | --- |
| Largest lean caught | 13° | 13° |
| Largest push survived | 0.32 N·s | 0.32 N·s |
