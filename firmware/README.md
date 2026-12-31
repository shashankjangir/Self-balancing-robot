# Radio link firmware

An ESP32 on the laptop's USB cable sends stick commands to the robots by ESP-NOW, and the robots answer.

**Not tried on real boards yet.** All three programs compile, and the messages and safety rules are tested on a PC. **No motor turns yet:** the receiver holds four provisional motor pins low and does not balance.

| Program | Runs on |
| --- | --- |
| `transmitter` | The board on the laptop |
| `two_wheel` | The two-wheel robot, robot 1 |
| `ballbot` | The ballbot, robot 2 |

They are written for the original ESP32 (ESP32 DevKitC). They need PlatformIO, which is already on this computer. The robot's own firmware is planned in ESP-IDF. The radio code uses only ESP-IDF calls, but it has only been compiled here, with Arduino core 2.0.17.

## First time

Run everything from the `firmware` folder. `pio device list` shows the port of each board. With two boards connected, add `--upload-port COM5` (or `--port COM5` for the monitor), with your own number.

1. Load each board, and mark it with a sticker:

   ```powershell
   pio run -e transmitter -t upload
   ```

   ```powershell
   pio run -e ballbot -t upload
   ```

2. Open the monitor for each one. Press its EN button and note the address it prints, such as `transmitter 24:6F:28:AA:BB:CC`:

   ```powershell
   pio device monitor
   ```

3. Copy `include/boards.example.hpp` to `include/boards.hpp`. Write each address as `{0x24, 0x6F, 0x28, 0xAA, 0xBB, 0xCC}`.

4. Make a key and paste it into `KEY`. Git ignores `boards.hpp`, so the key stays on your computer:

   ```powershell
   python -c "import secrets; print(', '.join(map(str, secrets.token_bytes(16))))"
   ```

5. Load all the boards again. They only understand each other with the same key, channel and version.

## Test with two boards

No motors, drivers or battery connected. Watch the robot's lines in one monitor, and type in the transmitter's monitor. The robot here is the ballbot, number 2.

| Do this | The robot should print |
| --- | --- |
| Start both boards | `alone   waiting for off` |
| Type `stand 2` | `linked  waiting for off`: it must hear `off` first |
| Type `off 2` | `linked  off` |
| Type `stand 2` | `linked  standing` |
| Type `drive 2 0 0.5` | `linked  driving ... forward +0.50` for 0.3 s, then `standing` |
| Unplug the transmitter | `alone   standing` after 0.3 s |
| Plug it in again and type `stand 2` | `linked  standing` |
| Type `off` | `linked  off` |
| Restart the robot, then type `stand 2` | `linked  waiting for off` |

Then walk through the room with the robot's board on a power bank. In the transmitter's monitor, watch the last two numbers of each `status` line: the round trip in milliseconds and the count of missed commands. Write them down for the plan.

## What the laptop sends

One line of text for each command, at 115200 baud. Numbers go from -1 to 1.

| Line | Meaning |
| --- | --- |
| `drive 2 0.3 1` | Ballbot: right 0.3, forward 1. Repeat it at least every 0.3 s |
| `stand 2` | Balance on the spot |
| `off 2` | Motors off. The robot falls |
| `off` | The same for every robot |
| `who` | Print the transmitter's address |

## What comes back

| Line | Meaning |
| --- | --- |
| `link 2 up`, `link 2 down` | The robot answers, or has been silent for 0.3 s |
| `status 2 standing 0.12 -0.30 1.204 0.051 11.40 4 0` | Robot, state, lean x and y in degrees, x and y in metres, battery in volts, round trip in ms, missed commands |
| `error ...` | The line was not understood, or a robot has no address |

A dash stands for a number that is not known. The first five are dashes until the robots have sensors.

## The rules

1. **A lost signal makes a robot stand.** It does not switch off, because then it would fall.
2. **The laptop going quiet lets go of the stick.** The robot stands.
3. **A robot that was just switched on stays off** until it has heard `off` once, so it cannot jump up by itself.
4. **A transmitter that restarts says nothing** until the laptop does, so a restart does not drop a robot.
5. **One transmitter at a time.** Another one is only heard after 0.3 s of silence.
6. Damaged, repeated and old messages are ignored.

`off` is a radio message, so it can get lost. It does not replace the emergency stop, which must cut the motors by wire.

## Test on this computer

```powershell
..\.venv\Scripts\python -m pytest test_link.py
```

## Files

| File | What it does |
| --- | --- |
| `lib/link/link.hpp` | The messages, and how a robot obeys them |
| `lib/link/desk.hpp` | Turns the laptop's lines into commands |
| `lib/radio/` | ESP-NOW |
| `src/transmitter/`, `src/robot/` | The programs |
| `test_link.cpp`, `test_link.py` | The tests |
