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
firmware/           ESP32 radio link between the laptop and the robots, not tried on boards yet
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
- **Walk through the lab**: all five systems and SILy stand in one room. A tab takes you to its system; **Whole lab** shows them all, and a click on one takes you there. Only the system you are at is simulated.
- **Drive** the two-wheel robot and the ballbot with a gamepad connected to the computer, the stick on the screen or the keys W, A, S and D. Press **Balance it and start** first.
- **Put the ballbot on another ball** under Setup, from a small football to a 5 kg medicine ball.
- **Try SILy**, the planned big robot, as a rough model. Every weight, size and motor figure in it is a guess; the SILy tab lists them. Under Setup, choose the light, middle or heavy guess.
- **Take apart** a system to see its parts, and change how it is drawn under Look: an ink drawing, the light, the path of the pole, ball or robot.
- **Switch controllers** and change their settings, the sensor noise and the physical values.
- **Navigate** on either floor robot. In Control, tap the map to set a goal or use Edit obstacles to place and remove posts, including during a run. The Obstacle setup menu also offers a moving crossing or a sudden post ahead. Both temporarily hide your fixed posts. Choose a target at least 1.2 m away and press Start navigation to try one. Start navigation uses the saved policy if available, otherwise built-in steering. This button never starts training.
- **Training → Navigate** searches cruise speed, clearance, braking and motion prediction parameters on randomly generated MuJoCo courses with LQR balance. Each attempt draws a new target 1.15–1.7 m from the start in any direction and places 1–7 posts. Each set shuffles three densities and three scenarios independently. Static courses reserve a clear two-leg path. The other two reserve space for a purple post that either crosses the route or appears ahead and stays there. The event waits for forward motion and enough clearance from the robot, goal and fixed posts. The controller estimates velocity from successive range scans every 40 ms and can yield, brake or steer around the obstacle. It receives no advance warning. The generator does not guarantee the robot can avoid every collision. The first set evaluates the starting policy, then the search alternates candidate sets and fresh baseline sets. It saves the initial policy if none exists and replaces it when a candidate beats the latest baseline. The manual map stays independent. Live Training shows the actual course at 40 ms decisions. Fast Training and Live Preview work as below, and you can switch among all three mid-run. Success requires staying within 7.5 cm of the goal for 12 decisions. The reported success rate covers one three-attempt set. It does not establish performance in arbitrary environments.
- The ballbot uses simulated 360° LiDAR (2.5 m). The two-wheel robot uses a simulated scanning infrared range sensor (120° forward, 0.8 m). The planner uses ideal position, heading and range returns from circular map posts. It can get stuck in tight layouts or miss a sudden hazard. Contact counts as failure without simulating impact forces. Lab furniture is scenery.
- **Train** a policy under Training, then watch it. Choose a mode before starting or switch modes during a run. The change takes effect at the next training decision, after any current update or test. The same trainer, optimizer, time limit and reward history continue. Live attempt counts advance even in the background. Preview has separate counters and pauses while hidden. Stop anytime to keep the best saved policy.
  - **Live Training** (default) for balance and swing-up shows copy 1 of 256 directly from practice, including exploratory actions, failures and resets. Decisions run at 20 ms intervals, with pauses for updates and evaluation. Slower displays skip stale frames. The trainer resets at the failure threshold, so the robot may reset before hitting the ground.
  - **Fast Training** keeps the simulator independent and trains without pacing or streaming poses.
  - **Live Preview** runs a separate trial without exploration while training continues at unrestricted speed. It picks up the current network about every three seconds, even if it is worse than the saved best.

The two viewing modes temporarily replace the selected system’s simulator in all tabs. The clock, attempts, failures and best completed duration refer to the displayed copy only. The score graph covers the training batch. Training uses default physical parameters. Stopping before the first completed update may leave no new policy.

The original balance and swing-up tasks also work without the dashboard. Navigation training is available in the dashboard.

```powershell
.venv\Scripts\python systems\train.py cart-pendulum balance --minutes 10
```
