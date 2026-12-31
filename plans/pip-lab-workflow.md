# SILy on the laptop and lab PC

Planning only. Launchers, offline bundles and hardware checks remain to be built. No lab benchmarks have run.

Target the Windows 11 lab PC with administrator access and a reported RTX 5060. Both online setup from GitHub and fully offline setup from an SSD are required. Verify the exact GPU and driver on site.

## Workload split

| Machine | Planned work | First verification |
|---|---|---|
| Laptop | Design, dashboard, reference simulation and review | Replay a saved lab run |
| Windows lab PC | Parallel simulation, policy training, design optimisation and optional GPU perception training | Compare throughput on the same course and seed |
| Raspberry Pi 5, 4 GB | Local navigation, perception, command recognition and personality | Replay simultaneous sensor streams while mapping and listening. Record peak memory, latency, dropped frames and temperature |
| Balance MCU | Stabilisation and wheel commands | Check behaviour during Pi restart and command loss in simulation |

Keep Windows packages separate from Pi deployment files. Transfer validated models, preprocessing settings and test inputs to the Pi. Compare output on the same inputs and repeat under concurrent load. If memory is tight, try smaller models and schedule nonessential recognition less often. Keep the selected 4 GB board as the baseline.

## One source tree, two transfer routes

1. GitHub route. Start from the configured [origin](https://github.com/shashankjangir/Self-balancing-robot). Review local changes and include required source in a tested revision before relying on a clone. At planning time dashboard/navigation.py, firmware and concept assets were untracked. Check the target revision in a clean directory before publishing.
2. SSD route. Export the same source, lockfiles, simulation assets, selected models and a manifest with revision and checksums. Exclude machine-specific builds, board keys, credentials, personal data and caches. An offline kit also needs matching installers, Python wheels, npm packages or prebuilt web assets and model files for the target OS and architecture.
3. Both routes should support changing drive letters and spaces in paths. Resolve paths from the launcher. Create an environment per machine outside the shared copy. [Python environments are not portable](https://docs.python.org/3/library/venv.html). Start with Python 3.12, requirements.txt and dashboard/web/package-lock.json. Use npm ci and build the web app. Rebuild the optional C++ controller locally and report skipped checks.
4. Return new runs in separate folders containing configuration, seed, revision, hardware, metrics and checkpoints. Verify copies before importing. Never overwrite baseline policies automatically. Keep runs separate from Git source and avoid concurrent writes from two machines.

## Simulator decision

| Candidate | Trial | Decision criterion |
|---|---|---|
| Existing MuJoCo and dashboard | Reference balance, navigation and seeded training on both machines | Required baseline. Current NumPy and multiprocessing code has no explicit CUDA training path. Measure CPU throughput first. |
| ROS 2 and Gazebo | Replay a mapped route with depth, LiDAR and docking targets | Optional if the [OS and supported package pairing](https://gazebosim.org/docs/latest/ros_installation/) fit the lab and sensor tests add value. |
| Isaac Sim | Check compatibility before attempting a small perception scene | Optional. [Standard desktop RTX 5060](https://www.nvidia.com/en-us/geforce/graphics-cards/50-series/rtx-5060-family/) has 8 GB VRAM. [Current Isaac Sim minimum](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/requirements.html) lists RTX 4080 and 16 GB VRAM. Exclude from required setup. |

Use the lab GPU first for optional perception experiments. Measure latency and memory again on the Raspberry Pi before accepting an onboard model.

## Acceptance checks for implementation

- Report OS, architecture, CPU, RAM, free space, GPU model, VRAM, driver, tools and write access. Missing GPU support must leave basic simulation usable.
- Test a fresh online clone and an SSD copy at a different root path on a clean Windows 11 setup with networking disabled for the SSD trial. Run pytest, start the local dashboard, balance and steer the reference robot, then save and reload a short training run on the other machine.
- Compare identical seeded scenarios using falls, tracking error, stopping distance and elapsed time. Record versions and skipped tests. Keep hardware actuation disabled during lab checks.
