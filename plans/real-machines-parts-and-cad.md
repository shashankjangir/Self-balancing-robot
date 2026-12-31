# Real machines: parts and CAD plan

Planned on 29 December 2026, with driving and other balls added on 30 December. Nothing has been bought, modelled in CAD or built.

All five machines can be built from Indian shops for **roughly ₹70,000**. The two-wheel robot comes first, at about **₹8,500 including the charger**.

## How to read the prices

- Prices and stock come from shop pages read on 29 December 2026. Both change daily, so check again just before ordering.
- "In stock" means that the page said so, or offered the part for sale. A number is the stock count that the page gave.
- **Check** marks what could not be confirmed: the price is old or missing, or the stock is unknown.
- "+ GST" means that 18% tax comes on top. Other prices are as the shop showed them.
- Totals are estimates. They include small items that were not priced one by one, and leave out shipping, tools and a 3D printer.

| Machine | Estimated cost |
| --- | --- |
| Two-wheel robot | ₹6,500, plus ₹1,945 for a charger that serves every battery |
| Cart and double pendulum, on one shared rail | ₹14,500 |
| Ball and plate | ₹13,500 |
| Ballbot | ₹33,500 |
| Radio link from the laptop to both robots | ₹700 |

## What the simulator says each machine needs

| Machine | Peak need in simulation | Motor chosen |
| --- | --- | --- |
| Two-wheel robot | 0.34 N·m per wheel, recovering from a 15° lean | GB37, 330 RPM, 12 V |
| Cart and double pendulum | 7.1 N and 1.25 m/s, about 6.5 W | IG32 planetary, 800 RPM, 12 V |
| Ball and plate | 12° of tilt, 0.05 s response | STS3215 bus servo |
| Ballbot | 1.5 N·m per wheel | IG45 planetary, 300 RPM, 12 V |

### Would the robot's motor work?

The largest lean that LQR caught in the simulator, with perfect sensors and tried in steps of 3°:

| Motor | Battery | Body | Largest lean caught |
| --- | --- | --- | --- |
| Reference motor, Pololu 25D 47:1 | 7.4 V | 0.9 kg | 15° |
| GB37 330 RPM | 11.1 V | 1.2 kg | 33° to 36° |
| GB37 330 RPM | 9.9 V, nearly empty | 1.2 kg | 27° to 33° |

The shop gives only a rated torque of 2.2 kg·cm. The stall torque was **assumed** to be three times that, and the lower figure in each range uses 70% of it. Measure the real motor before trusting this.

## 1. Two-wheel robot

| Part | Price | Stock |
| --- | --- | --- |
| 2 × [GB37 330 RPM motor with encoder](https://robokits.co.in/motors/rhino-jgb37-12v-dc-geared-motor/dc-12v-encoder-servo-motors), 975 counts per turn | ₹680 each | In stock |
| [ESP32 DevKitC, WROOM](https://evelta.com/7semi-esp32-devkitc-esp32-wroom-wi-fi-bt-bluetooth-le-development-board/) | ₹582 + GST | 481 |
| [BMI270 motion sensor board](https://evelta.com/7semi-bmi270-nano-6-axis-imu-sensor-board-qwiic/) | ₹502 | 41 |
| [DRV8871 dual motor driver, 3.6 A](https://evelta.com/search.php?search_query=DRV8871) | ₹399 + GST | 60 |
| [70 mm wheels for a 6 mm shaft, set of 4](https://robocraze.com/products/7-x-4-cm-gear-motor-robot-wheel-tyres-for-6-mm-shaft-geared-dc-motor-4-pieces-robotics-science-project) | ₹180 | In stock |
| [3S 2200 mAh LiPo battery](https://robocraze.com/products/neurofly-2200mah-3s-11-1v-35c-lipo-rechargeable-battery) | ₹1,910 | In stock |
| [iMax B6 charger](https://robocraze.com/products/imax-b6-digital-lipo-battery-charger) | ₹1,945 | In stock |
| [5 V 3 A converter](https://robocraze.com/products/7semi-dc-dc-buck-converter-5v-3a-out-mp2338) | ₹233 | In stock |
| INA219 battery monitor (Robocraze) | ₹240 | In stock |
| 8-channel level shifter, TXS0108E (Robocraze) | ₹104 | In stock |
| [Emergency stop button](https://quartzcomponents.com/products/emergency-off-22-5-mm-new) | ₹67 | In stock |
| Motor brackets (Robokits) | ₹77 each | Check the fit |
| Fuse, switch, wire, connectors, screws | about ₹600 | Not priced |

- The reference parts in `research/self-balancing-robot-requirements.md` (Pololu motors and drivers, and an ICM-42688-P board) did not turn up in the shops that could be searched. These parts replace them.
- The encoders run on 5 V, so their signals need the level shifter before they reach the ESP32.

**CAD:** three plates on standoffs, motor brackets, a battery tray that slides to tune the balance point, a rigid sensor mount near the axle, and bumpers for falls.

## 2 and 3. Cart and double pendulum, on one rail

Both pendulums use the same cart, rail and motor. Only the rods are swapped.

| Part | Price | Stock |
| --- | --- | --- |
| 2 × [MGN12H linear rail, 1 m, with a block](https://www.electronicscomp.com/mgn12h-linear-guide-rail-1m-with-sliding-block) | about ₹2,700 each | **2 left** |
| [IG32 800 RPM motor with encoder](https://robokits.co.in/rhino-planetary-encoder-dc-servo), 3 kg·cm rated, 300 g | ₹1,850 | In stock |
| [Cytron MD13S driver, 13 A](https://robocraze.com/products/cytron-13a-6v-30v-dc-motor-driver-board-md13s) | ₹1,345 | In stock |
| 2 × [AS5600 angle sensor with magnet](https://robokits.co.in/sensors/encoders) | ₹157 each | In stock |
| [Slip ring, 8 wires](https://evelta.com/capsule-slip-ring-od6-5mm-8circuits-1a-wire-length-150mm/), for the upper joint | ₹1,062 | 12 |
| [GT2 belt, open, 5 m](https://www.electronicscomp.com/index.php?route=product/search&search=timing%20belt%20GT2%20open) | ₹557 | Listed |
| ESP32 DevKitC, as above | ₹582 + GST | 481 |
| 60-tooth GT2 pulley | – | **Check** |
| 12 V 10 A power supply | – | **Check** |
| Aluminium profile for the base, bearings, rods, limit switches | – | Not priced in full |

- **A common 20-tooth pulley is too slow.** At 800 RPM it moves the cart at about 0.5 m/s, and the swing-up needs 1.25 m/s. With 60 teeth, that speed is about 625 RPM and the motor's rated torque gives about 15 N.
- **The travel is shorter than in the simulator.** Two joined rails give about ±0.9 m. Both swing-up plans fit: ±0.50 m and ±0.55 m. A single rail gives about ±0.4 m, so the swing-ups would have to be planned again.
- The two AS5600 sensors have the same address, so each needs its own I2C bus. The ESP32 has two.
- The simulator pushes the cart with a force. The real motor is driven by a voltage, so the model needs a motor added.

**CAD:** base of aluminium profile, joint between the rails, cart plate, low-friction bearing hinge that holds the magnet and sensor, belt tensioner, end stops with limit switches, and a clear guard.

## 4. Ball and plate

| Part | Price | Stock |
| --- | --- | --- |
| 2 × [Feetech STS3215-C046 servo](https://evelta.com/sts3215-c046-7-4v-14-4kg-cm-1-147-360deg-magnetic-encoding-metal-gear-dual-axis-ttl-serial-bus-servo-motor/), which reports its angle | ₹2,224 each | In stock |
| [FE-URT-2 USB adapter for the servos](https://evelta.com/search.php?search_query=Feetech+STS3215) | ₹1,090 + GST | 34 |
| [Arducam OV9281 USB camera, 100 to 120 frames per second](https://robu.in/product/arducam-120fps-global-shutter-usb-camera-board-1mp-ov9281-uvc-webcam-module-with-low-distortion-m12-lens-without-microphones/) | about ₹5,900 | **Check** |
| 40 mm steel ball | – | **Check**, bearing shop |
| 300 × 300 mm plate, acrylic or aluminium | – | **Check**, local shop |
| 7.4 V supply for the servos | – | Not priced |

- These servos give 14.4 kg·cm, or 1.4 N·m. The simulator allows 2.0 N·m. That should be enough, but run it again with 1.4 N·m.
- The PC reads the camera and runs the controller, so the Python code can be reused.
- Evelta sells a cheaper OV9281 camera (₹2,891, 2 in stock), but it is made for a Raspberry Pi, not for USB.

**CAD:** base, centre joint, servo mounts, arms with ball joints, plate frame and an adjustable camera mast.

## 5. Ballbot

| Part | Price | Stock |
| --- | --- | --- |
| 3 × [IG45 300 RPM 50 W motor with encoder](https://robokits.co.in/motors/mega-torque-24v-50w-dc-motor/mega-torque-encoder-servo-motor), 11 kg·cm rated | ₹3,650 each | In stock |
| 3 × [Omni wheel, 100 mm, two rows of rollers](https://robokits.co.in/robot-wheels/omni-wheels/premium-quality-brass-roller-bearing-omni-wheel-dual-row-100mm-dia) | ₹1,435 each | In stock |
| 3 × [Cytron MD13S driver, 13 A](https://robocraze.com/products/cytron-13a-6v-30v-dc-motor-driver-board-md13s) | ₹1,345 each | In stock |
| [Rubber medicine ball, 2 kg, 22 cm](https://www.decathlon.in/p/8290418/gym-pilate-india/gym-medicine-ball-2-kg-22-cm?id=8290418&type=p) | ₹1,599 | **Check** |
| [3S 5200 mAh LiPo battery](https://robocraze.com/products/bonka-5200mah-35c-3s1p-11-1v-lipo-battery) | ₹5,292 | In stock |
| [ESP32-S3 board](https://robocraze.com/products/7semi-esp32-s3-devkitc-1-n8r8-wifi-bluetooth-dual-usb-c-rgb-led) | ₹949 | In stock |
| BMI270 motion sensor board, as above | ₹502 | 41 |
| [5 V 5 A converter](https://robocraze.com/products/7semi-dc-dc-buck-converter-7v-40v-input-to-5v-5a-output-ap64500) | ₹707 | In stock |
| 3 × hub for an 8 mm shaft, plates, posts, fuse, emergency stop | – | Not priced in full |

- The wheels and the ball are the sizes used in the simulator: 100 mm and 220 mm.
- The motor's rated point (11 kg·cm at 219 RPM, 300 RPM without load) suggests a stall torque near 4 N·m. That leaves room above the 1.5 N·m needed.
- The motor can draw 15 A when stalled, and the driver is rated for 13 A continuous. Limit the current in software and with a fuse.
- The medicine ball may be too soft, or not round enough. **Buy it first and test it before the motors.** Bowling balls are the right size too, but cost ₹5,500 to ₹20,000.

**CAD:** three motor brackets that tilt for each size of ball (45° for the planned one), wheel hubs, three decks on posts, a low battery tray and a ring that catches the ball.

### Riding on different balls

The ballbot should balance on whichever ball it is put on, and drive on it.

**The controller can already do it in the simulator.** LQR with its Kalman filter was designed for the planned ball and told nothing about the others. The body weighed 9 kg and the sensors had their usual noise. It stayed up and followed a stick at 0.5 m/s on all ten balls tried:

| Ball | Size | Mass | Largest lean caught |
| --- | --- | --- | --- |
| Small football | 15 cm | 0.3 kg | 16° |
| Handball | 19 cm | 0.45 kg | 16° |
| Volleyball | 21 cm | 0.27 kg | 18° |
| Football, size 5 | 22 cm | 0.43 kg | 18° |
| Medicine ball | 22 cm | 2 kg | 14° |
| The planned ball | 22 cm | 2.5 kg | 12° |
| Basketball | 24 cm | 0.62 kg | 18° |
| Medicine ball | 26 cm | 5 kg | 10° |
| Playground ball | 30 cm | 0.9 kg | 18° |
| Big ball | 40 cm | 1.2 kg | 18° |

The simulator's balls are hard, perfectly round and never slip. Real ones are not, so this shows only that the control can cope.

**The wheels are the real limit.** Each wheel has to point at the middle of the ball. With brackets fixed for a 22 cm ball:

| Ball | Where the wheel should touch, from the top | How far it misses the middle with fixed brackets |
| --- | --- | --- |
| 19 cm | 51° | 16 mm |
| 20 cm | 49° | 10 mm |
| 22 cm | 45° | 0 mm |
| 24 cm | 42° | 10 mm |
| 26 cm | 39° | 19 mm |
| 30 cm | 34° | 37 mm |

- **CAD:** brackets that tilt, with a marked hole for each size from 19 to 26 cm. That covers handballs, volleyballs, footballs, basketballs and medicine balls. Change all three together.
- Smaller and bigger balls would need other brackets or a deck at another height.
- The ball must be **firm, round and dry**. A football has to carry the whole robot on one small spot, so pump it hard and test how far it sinks. A lighter body helps.
- The catch ring needs to adjust as well, or be big enough for a 26 cm ball.

**Starting:** hold the robot upright on the ball. Once it has been within 3° for a second, it brings the motors in gently and takes over. It switches them off past 30°, or when it is lifted off the ball.

## Driving the robots

The gamepad belongs to the laptop, so none has to be bought for the robots. The same sticks drive the simulated and the real robots.

```
gamepad --(Bluetooth or cable)--> laptop, dashboard page --> server.py
        --(USB)--> ESP32 transmitter --(ESP-NOW)--> ESP32 in the robot
                                     <--(ESP-NOW)-- lean, position, battery, faults
```

| Part | Price | Stock |
| --- | --- | --- |
| [ESP32 DevKitC](https://evelta.com/7semi-esp32-devkitc-esp32-wroom-wi-fi-bt-bluetooth-le-development-board/) as the transmitter, one for both robots | ₹582 + GST | 481 |

**Working now, in the simulator:** the dashboard reads the gamepad, an on-screen stick or the keys W, A, S and D, and drives the ballbot and the two-wheel robot.

**Written, but not tried on boards yet:** the transmitter, and the receiver for both robots, in `firmware/`. Its README has the test for two boards.

**Still to write:** the switch on the dashboard between the simulated and the real robot, and the balance controller in the receiver.

Rules for the link:

1. **Balancing never depends on the radio.** It runs on the robot at 250 Hz. Only the wanted speeds are sent, about 50 times a second.
2. **A lost signal stops the robot.** After 0.3 s without a message it slows down and balances on the spot. The simulator already does this after 0.5 s.
3. Each message carries a counter and a check value, so that old or damaged ones are ignored.
4. The robot listens only to its own transmitter, by its address.
5. **Pause and motors off are different.** Pause makes it stand still. Motors off makes it fall, so it has its own button and works from any state.
6. The emergency stop on the robot cuts the motors without any software.

ESP-NOW needs no router and usually answers faster than Wi-Fi through one. It shares its frequencies with Wi-Fi and Bluetooth, so measure the delay and the lost messages in the room where the robots will drive.

## How the CAD will work

1. **One file of dimensions per machine**, shared by the CAD and the simulator, so that they cannot disagree.
2. **Bought parts first**, modelled from real measurements. No bracket is finished until its part is in hand.
3. **Weight and balance go back to the simulator**, to check each controller again before anything is cut.
4. **A small test print** for shaft, bearing and screw fits comes before the big parts.
5. **Results:** STEP files, print files, flat patterns for plates, and a drawing for each metal part.

The installed `text-to-cad` skills cover CAD, print files, drawings and circuit boards. Two skills found in the catalogue may help later. Neither has been reviewed or installed:

- [ESP32 firmware](https://skills.sh/adamlipecz/esp32-firmware-engineer-skill/esp32-firmware-engineer), 1.7K installs
- [KiCad parts list](https://skills.sh/aklofas/kicad-happy/bom), 1.2K installs

## Order of building

Two-wheel robot, ball and plate, cart pendulum, double pendulum, ballbot.

The robot teaches wiring and firmware cheaply. The ballbot comes last because it is heavy, costly and the hardest to make safe.

## Main risks

| Risk | What to do about it |
| --- | --- |
| A part sells out | Check every part again just before ordering. The rails matter most: 2 were left |
| Play in the gearboxes, which the simulator leaves out | Measure it on the first motor, add it to the simulator, and tune with it |
| The motors are weaker than assumed | Measure speed and torque before finishing the chassis |
| A machine falls, runs off its rail or throws the ball | A fuse and an emergency stop on every machine, end stops and a guard on the rail, and a catch frame for first tests |

## Still to check

- [ ] Stock and price of the USB camera, medicine ball, 60-tooth pulley and 12 V supply. Robu.in blocks automated checks, so look there by hand.
- [ ] A local source for the 40 mm steel ball, the plate and the cut metal parts.
- [ ] Whether the 70 mm wheels grip well and fit the GB37 shaft without wobble.
- [ ] How far a pumped football and basketball sink under the ballbot's weight, and whether the wheels grip them.
- [ ] The delay and the lost messages of the ESP-NOW link, before a robot depends on it.
- [ ] Ball and plate in the simulator with 1.4 N·m servos.
- [ ] Both swing-ups in the simulator with the real motor and ±0.9 m of rail.
- [ ] The ballbot's real weight once its parts are chosen. The simulator uses 9 kg.
- [ ] Which 3D printer, and its largest print size.
- [ ] The budget, and which machine to buy for first.
