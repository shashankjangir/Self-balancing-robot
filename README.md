# Self-balancing-robot

Learning control by simulating five balancing systems, then building a real two-wheel self-balancing robot. See the [project plan](plans/project-plan.md).

## Progress

**Cart pendulum, lesson 1:** the model is built and matches its equations of motion. There is no controller yet, so the pole falls. [Lesson notes](notes/cart-pendulum-1-model.md)

![Simulated pole falling with no controller](systems/cart_pendulum/results/lesson1_fall.gif)

## Setup

Needs Python 3.12. In PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
```
