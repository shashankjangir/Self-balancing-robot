# Self-balancing-robot

Learning control theory by simulating five balancing systems in MuJoCo, then building a real two-wheel self-balancing robot. See the [project plan](plans/project-plan.md).

## Progress

Phases 0 to 5 of the plan are built: all five systems, each with eight lessons. Everything here is **simulated**. The real robot is phase 6 and has not been started. No learned policy has been trained yet; you train them yourself on the dashboard.

| System | What works | Read |
|---|---|---|
| Cart pendulum | PID, LQR and MPC balance it. With noisy sensors it needs a Kalman filter. Swings up from hanging in 2.4 s | [Lessons 1](notes/cart-pendulum-1-model.md) to [8](notes/cart-pendulum-8-wrap-up.md) |
| Two-wheel robot | All designed controllers meet the simulated targets in the main test, including one in [C++](controller/) meant for the ESP32. The reference motors are only just fast enough | [Lessons 1](notes/two-wheel-robot-1-model.md) to [8](notes/two-wheel-robot-8-wrap-up.md) |
| Ball and plate | Brings the ball to the middle in under 1 s and follows a circle | [Lessons 1](notes/ball-and-plate-1-model.md) to [8](notes/ball-and-plate-8-wrap-up.md) |
| Double pendulum | LQR and MPC balance both rods. Swings both up from hanging in 4.2 s | [Lessons 1](notes/double-pendulum-1-model.md) to [8](notes/double-pendulum-8-wrap-up.md) |
| Ballbot | Balances on one ball, and moves 1 m and stops | [Lessons 1](notes/ballbot-1-model.md) to [8](notes/ballbot-8-wrap-up.md) |

The eight lessons are the same for every system: model, PID, LQR, Kalman filter, trajectory optimisation, MPC, reinforcement learning, and a wrap-up with interview questions.

![Simulated double pendulum swinging up from hanging and balancing](systems/double_pendulum/results/lesson5_swing_up.gif)

## Project Structure

```text
systems/<system>/   One folder per system: model, controllers, lessons, tests, results
common/             LQR, Kalman filter, MPC, motion planner and trainer used by the systems
controller/         C++ controller for the two-wheel robot
dashboard/          Python WebSocket/HTTP server and simulation wrapper
dashboard/web/      React + Vite + Three.js + Astryx frontend
notes/              Lesson write-ups and derivations
plans/              Project roadmap
research/           Hardware and requirements notes
```

## Setup

Requires Python 3.12. In PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
```

The C++ controller is compiled the first time it is used, which needs `g++` on the PATH. Without it, everything else still works and its tests are skipped.

## Dashboard

Build the frontend once (and again after UI changes). Requires [Node.js](https://nodejs.org).

```powershell
npm --prefix dashboard/web install
npm --prefix dashboard/web run build
```

Start the server (opens at <http://localhost:8000>, bound to localhost only):

```powershell
.venv\Scripts\python dashboard\server.py
```

On the dashboard you can:

- **Drag** any moving part with the mouse. While running this pulls on it; while paused it places it.
- **Walk through the lab**: all five systems stand in one room. A tab takes you to its system; **Whole lab** shows them all, and a click on one takes you there. Only the system you are at is simulated.
- **Take apart** a system to see its parts, and change how it is drawn under Look: an ink drawing, the light, the path of the pole, ball or robot.
- **Switch controllers** and change their settings, the sensor noise and the physical values.
- **Train** a policy under Training, then watch it. It runs in the background and can be stopped at any time.

Training also works without the dashboard:

```powershell
.venv\Scripts\python systems\train.py cart-pendulum balance --minutes 10
```
