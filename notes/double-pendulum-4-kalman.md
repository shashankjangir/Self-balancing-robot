# Double pendulum, lesson 4: noisy sensors

There are three sensors: the cart position and the two angles. None of them measures speed.

## The noise

| Sensor | Typical error |
|---|---|
| Cart position | 1 mm |
| Each angle | 0.1° |

This is five times less than the 0.5° we used on the cart pendulum. A faster system needs better sensors, and we wanted to know how much worse they could be.

## What is new

The idea of the filter is in [cart pendulum lesson 4](cart-pendulum-4-kalman.md): predict with the model, then correct with the sensors. Two things differ here.

- **It is an extended Kalman filter.** The old one used a single linear model, right only near upright. This one linearises again at every step, about wherever it believes the rods are. It works at any angle, which lesson 5 needs.
- **It must find three speeds** from three noisy positions. It can, because the rods are linked: a surprise in one angle says something about the speed of the other rod too.

We tell it that the sensors are as noisy as they really are, and that an unknown push of about 1 N may act on the cart.

## Results

Simulated. Every run starts at 3° on both rods. Recovered means within ±1° from 5 s to 10 s. The table counts 20 runs, each with different random noise.

| Controller | Filter | Recovered | Stayed up | Typical lean after 5 s | Average push |
|---|---|---|---|---|---|
| PID on the bend | No | 20 of 20 | 20 of 20 | 0.19° | 0.7 N |
| PID on the bend | Yes | 18 of 20 | 20 of 20 | 0.29° | 0.1 N |
| LQR | No | 0 of 20 | 20 of 20 | 0.60° | 11.2 N |
| LQR | Yes | **20 of 20** | 20 of 20 | 0.13° | 0.3 N |

![LQR with and without the filter](../systems/double_pendulum/results/lesson4_runs.png)

- **LQR without a filter stays up but never settles.** It slams the motor between −20 N and +20 N. A real motor would overheat or strip its gears.
- **With the filter, the average push falls from 11.2 N to 0.3 N**, and the rods are steadier.
- **The PID hardly needs the filter.** Its D gain is only 0.8, against 23 for LQR's upper rod. Noise does its damage through the speeds, and this PID barely uses them. The filter makes its lean slightly worse: the PID was tuned without one.

## How much noise can it take?

LQR, 3 runs at each level:

| Noise | On each angle | No filter: stayed up | Filter: stayed up | Typical lean with the filter |
|---|---|---|---|---|
| 0.1× | 0.01° | 3 of 3 | 3 of 3 | 0.01° |
| 0.3× | 0.03° | 3 of 3 | 3 of 3 | 0.04° |
| 1× | 0.1° | 3 of 3 | 3 of 3 | 0.12° |
| 3× | 0.3° | 0 of 3 | 3 of 3 | 0.37° |
| 10× | 1° | 0 of 3 | 3 of 3 | 1.22° |
| 20× | 2° | 0 of 3 | 3 of 3 | 2.41° |
| 30× | 3° | 0 of 3 | 3 of 3 | 3.58° |

With the filter it stays up even at 3° of noise, although it no longer keeps within ±1°. **Do not read this as a promise about real hardware.** Here the filter's model is exact and the noise is perfectly random. Real sensors have a steady error as well, as lesson 2 showed, and real models are a little wrong.

## A miss

The 30 s target asks for ±1° from the first moment, starting at 0.5°. With noise, LQR and the filter manage that in only **8 of 20** runs. The largest lean in a run is between 0.68° and 1.87°. The filter begins with no idea of the speeds, and needs a moment to find them. Later the typical lean is only 0.13°. The target was set for perfect sensors, where LQR passes, but with noise this is a miss.

## Try it on the dashboard

1. Choose **LQR** and set **Sensor noise** to 1× usual. Switch the **Kalman filter** off and on. Watch the force.
2. With the filter on, raise the noise to 5×.
3. With the filter off, find the noise at which it falls.
4. Choose **PID on the bend** and repeat step 1.

## Run it yourself

```powershell
.venv\Scripts\python systems\double_pendulum\lessons_double_pendulum.py 4
```
