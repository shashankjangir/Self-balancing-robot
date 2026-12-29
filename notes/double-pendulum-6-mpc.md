# Double pendulum, lesson 6: MPC and the largest lean

How far can the rods lean and still be caught? And does planning ahead help?

## What is new

MPC works as in [cart pendulum lesson 6](cart-pendulum-6-mpc.md): plan half a second ahead, use the first force, and plan again 4 ms later. The limits it is told about:

| Limit | Value | Kind |
|---|---|---|
| Force | ±20 N | Hard |
| Cart position | ±1.35 m (the rail ends at 1.5 m) | Soft |
| Lean of each rod | ±30° | Soft |

With two rods there is no single "largest lean". It depends on both angles, so we need a **map**.

## The map

Each point is a start: the lower rod's lean across, the upper rod's lean up. The rods start still, with the cart at the centre.

![Which leans are caught](../systems/double_pendulum/results/lesson6_catch_map.png)

The dots are measured in MuJoCo along 24 directions. We raise the lean until one is not caught. The blue area is LQR on the equations alone, 14,641 starts at once, as a check. It agrees with the dots.

The set of states from which a controller can recover is called its **region of attraction**. Its shape teaches three things:

- **It is long and thin.** Leaning the same way is easier than folding.
- **It leans.** The easiest starts have the lower rod leaning about twice as far as the upper one.
- **LQR and MPC are almost the same.** MPC reaches slightly further in a few directions.

| Largest lean caught | LQR | MPC |
|---|---|---|
| Both the same way | 16.2° | 17.2° |
| Opposite ways | 8.5° | 8.5° |
| Lower rod only | 18.2° | 18.2° |
| Upper rod only | 13.5° | 13.8° |

Why so little gain? MPC knows about the force limit, and that helps a little. But when the rods fold, the fall doubles every 63 ms and 20 N is simply not enough. No amount of planning makes the motor stronger.

## The targets

Simulated, with perfect measurements.

| Target | Required | LQR | MPC |
|---|---|---|---|
| Recover from 3°, same way | within 5 s | 0.87 s, pass | 0.88 s, pass |
| Recover from 3°, opposite ways | within 5 s | 0.93 s, pass | 0.99 s, pass |
| Upright for 30 s from 0.5° | within ±1° | ±0.74°, pass | ±0.72°, pass |

With the usual noise and the filter, both recovered in 20 of 20 runs.

## Near the end of the rail

Here MPC does earn its place. The rods lean outwards, so the cart must first move closer to the end.

![Near the end of the rail](../systems/double_pendulum/results/lesson6_rail_end.png)

| Start: cart, outward lean | LQR's furthest | MPC's furthest |
|---|---|---|
| 0.9 m, 4° | 1.056 m | 1.063 m |
| 1.1 m, 4° | 1.267 m | 1.274 m |
| 1.2 m, 4° | 1.372 m | 1.351 m |
| 1.3 m, 3° | 1.451 m | 1.379 m |

Far from the limit the two behave alike. Near it, MPC stops at 1.35 m, or passes it by as little as it can.

**A soft limit can be too hard.** We first made passing a limit 10 times as expensive. In the last row, MPC then clung to 1.35 m while the rods slowly leaned further out, and at last it had to run and hit the end of the rail. The price was lowered after seeing that. A limit that cannot be kept should be given up early.

## How far ahead to look

The cart column starts at 1.2 m, leaning 4° outwards.

| Look-ahead | Caught, same way | Caught, opposite | Furthest cart | Typical plan | Slowest plan |
|---|---|---|---|---|---|
| 0.02 s | 17.2° | 8.5° | 1.378 m | 0.04 ms | 0.3 ms |
| 0.1 s | 17.2° | 8.5° | 1.377 m | 0.06 ms | 0.5 ms |
| 0.2 s | 17.2° | 8.5° | 1.356 m | 0.08 ms | 0.3 ms |
| 0.5 s | 17.2° | 8.5° | 1.351 m | 0.16 ms | 1.1 ms |
| 1.0 s | 17.2° | 8.5° | 1.351 m | 0.29 ms | 3.2 ms |

Looking further helps only with the rail. The times are from one PC and change from run to run. At 1 s ahead the slowest plan took 3.2 ms, close to the 4 ms between steps.

## A bug worth knowing about

MPC starts each solve from its last answer, which is nearly right already. After a fall, the last answer was nonsense. The next run started from that nonsense, and MPC failed at leans that it normally catches with ease. The fix was to start fresh after a reset, and after any solve that did not finish. **Anything a controller remembers can be wrong.**

## Try it on the dashboard

1. Start at 15° on both rods with **LQR**, then **MPC**. Then try 17°.
2. Set the lower rod to 24° and the upper to 12°. Then swap them.
3. Set the cart to 1.2 m and both rods to 4°. Compare how close LQR and MPC get to the end.
4. Lower MPC's **Force limit** until 3° and −3° cannot be caught.

## Run it yourself

```powershell
.venv\Scripts\python systems\double_pendulum\lessons_double_pendulum.py 6
```
