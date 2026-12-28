# Self-balancing-robot

Learning control theory by simulating five balancing systems in MuJoCo, then building a real two-wheel self-balancing robot. See the [project plan](plans/project-plan.md).

## Progress

- **Cart pendulum (Lesson 1):** MuJoCo model built and verified against the hand-derived equations of motion. With no controller, the pole falls. [Lesson notes](notes/cart-pendulum-1-model.md)
- **Cart pendulum (Lesson 2):** PID balances the pole and holds the cart in place, meeting both of its simulated targets. [Lesson notes](notes/cart-pendulum-2-pid.md)
- **Dashboard:** Interactive browser UI to run, step, and push the cart pendulum, by hand or with PID balancing it, with a live 3D view and traces. The other four systems are placeholders until built.

![Simulated PID controller catching a 10 degree lean](systems/cart_pendulum/results/lesson2_pid.gif)

## Project Structure

```text
systems/cart_pendulum/  MuJoCo model, lesson scripts, tests, and results
dashboard/              Python WebSocket/HTTP server and simulation wrapper
dashboard/web/          React + Vite + Three.js + Astryx frontend
notes/                  Lesson write-ups and derivations
plans/                  Project roadmap
research/               Hardware and requirements notes
```

## Setup

Requires Python 3.12. In PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
```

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
