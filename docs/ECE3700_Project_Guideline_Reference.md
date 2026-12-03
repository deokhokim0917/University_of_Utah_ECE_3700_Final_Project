# ECE 3700 Final Project — Full Development Guideline

**Project:** FPGA-Based Mini Arcade Gaming System  
**Course:** ECE 3700-301 Digital System Design  
**Team:** Deokho Kim & Junho Yun  
**Core board:** Terasic DE10-Lite (Intel MAX 10)  
**Planning version:** 1.0 | **Date:** 2026-11-12

> **Recommended delivery:** First finish a **PC-connected arcade machine** where DE10-Lite owns meaningful digital game control and Pygame draws the graphics. Treat a genuinely computer-free standalone machine as a separate stretch goal. This avoids turning a digital-design final into an unbounded game-engine project.

---

## 1. Project goals and scope

### 1.1 Must-have (MVP: minimum viable product)

1. Use a real arcade joystick and at least two physical action buttons.
2. Read, synchronize, and debounce the controls in Verilog on the DE10-Lite.
3. Implement a hardware-controlled round timer using a 50 MHz board clock.
4. Implement a game finite-state machine (FSM): `READY → COUNTDOWN → FIGHT → ROUND_OVER → READY`; add `GAME_OVER` when required.
5. Display timer/score information on on-board seven-segment displays and status LEDs.
6. Communicate between FPGA and a computer through a tested, **electrically safe** interface (Arduino Uno as a USB serial bridge or a suitable 3.3 V USB–UART adapter).
7. Modify a Pygame fighting game to accept physical inputs and obey FPGA game states.
8. Demonstrate one complete playable round, predictable reset, reliable input, and a documented testbench.

### 1.2 Target after MVP

- Maintain round wins and scores in FPGA.
- Have Pygame detect collisions/hits and return a `HIT_P1/HIT_P2` event to the FPGA; FPGA owns health, damage and win/loss rules and sends authoritative results back to Pygame.
- Add a menu that can be used entirely with joystick/buttons (the reference game's menu is mouse-driven).
- Move verified connections from breadboard to soldered perfboard; mount in a 3D-printed tabletop cabinet.

### 1.3 Stretch goals

- Two local players and two sets of controls.
- Reactive LEDs, audio effects, extra score displays.
- Power-on startup **without a development PC** via either (A) a simplified all-Verilog VGA game, or (B) an external self-booting single-board computer executing the Pygame game. **Saving the FPGA bitstream alone does not execute Python.**

**Definition of success for ECE 3700:** Explain and demonstrate the FPGA's own timer, FSM, debouncing/input conditioning, register-based scoring, counters and simulation—not merely a USB joystick that happens to sit beside an FPGA.

---

## 2. Components: what the order screenshot shows and what must be confirmed

The low-resolution AliExpress screenshot appears to show the following **categories**, not sufficiently clear exact models or specifications:

| Category seen in screenshot | Intended function | Inspection required on arrival |
|---|---|---|
| Joystick + multiple arcade pushbuttons kit | Real physical game inputs | COM/NO switch terminals or a five-pin joystick harness; button microswitch leads; optional lamp wires |
| Arduino Uno-compatible blue board | FPGA ↔ PC bridge | Confirm actually Uno R3-compatible, USB port style, and pin labels |
| USB cable(s) | Board programming/power and Arduino–PC | Verify plug types (USB-A–B, micro-USB, etc.); do not assume all cables fit |
| GPIO/header/connector items | Prototyping and robust wiring | Connector pitch, gender and physical fit |
| Small display/display kit | Video output candidate | **Critical:** exact input interface: HDMI? VGA? composite AV? SPI? Power requirements? |
| Additional game/control wiring or adapters | Assembly | Match package labels to listing; the screenshot is too small for exact identification |

**Important:** The purchase screenshot is evidence of orders, not evidence that the correct electrical parts or display adapters are present. Record the exact model numbers from product labels before connecting anything.

### Essential equipment to check or prepare

- DE10-Lite board and the right 5 V input supply, following Terasic specifications; USB Blaster cable for Quartus.
- Breadboard, insulated jumper wires, multimeter, cable labels, and 10 kΩ resistors (one per external switch input unless confirmed FPGA pull-ups are explicitly enabled and tested).
- **Voltage-level protection** for any Arduino 5 V TX → FPGA 3.3 V RX connection. Use a suitable 5 V ↔ 3.3 V logic-level converter or a correctly designed divider on the *Arduino-TX-to-FPGA-RX* line; confirm using a meter.
- Soldering iron, perfboard, connectors/terminal blocks, heat-shrink, standoffs, screws, and strain relief (for final enclosure).
- Display and any input adapters proven compatible with the device that actually generates the video. A generic LCD module may not accept DE10-Lite VGA directly.

**Avoid extra purchases until you verify exact ordered model/interface and test the game on a computer.**

---

## 3. Recommended architecture and system boundaries

### 3.1 ECE 3700 MVP: PC-connected architecture

```text
Arcade joystick + buttons (dry switch contacts)
          │ 3.3 V FPGA-side input, GND, pull-ups
          ▼
┌──────────────────────────────────────┐
│ DE10-Lite MAX 10 FPGA                │
│ • 2-flop input synchronizers         │
│ • switch debouncers / edge detectors │
│ • 50 MHz -> 1 Hz / game ticks        │
│ • round FSM and timer                │
│ • score registers and HEX decoder    │
│ • input/event packet UART            │
└──────────────────────────────────────┘
          ⇅ 3.3 V UART; level-shift where needed
┌──────────────────────────────────────┐
│ Arduino Uno R3 (bridge only)         │
│ • FPGA serial via designated I/O     │
│ • USB serial to PC                   │
└──────────────────────────────────────┘
          ⇅ USB
┌──────────────────────────────────────┐
│ PC: Python + Pygame                  │
│ • render characters, animation, UI   │
│ • handle collision events            │
│ • accept FPGA control/state          │
│ • send optional HIT or MENU events   │
└──────────────────────────────────────┘
          │ HDMI / computer video output
          ▼
Compatible monitor/display
```

**Clarification:** DE10-Lite's on-board USB-Blaster is a programming/JTAG connection, **not automatically a generic USB serial-port bridge**. Use Arduino or a dedicated serial adapter for this plan.

### 3.2 Advanced: FPGA-only VGA game

```text
Joystick/buttons → FPGA (FSM, player positions, collision, score,
                              VGA timing, sprite/color generation)
                         → DE10-Lite VGA → VGA-compatible monitor
```

This requires writing all game graphics and video timing in Verilog, not running the Python game. DE10-Lite provides analog VGA output via resistor DAC, not a native HDMI graphics port. A compatible screen/converter is required. Keep graphics simple if pursuing this option (rectangles or tiny sprite ROMs).

### 3.3 Alternative power-on Python machine

A Raspberry Pi or other single-board computer can boot Linux and launch the Python game; the DE10-Lite still owns the hardware game controls. This adds hardware, power, OS configuration, and costs. It is not required for the course MVP.

---

## 4. Electrical safety and controller wiring

### 4.1 The voltage rule

- Terasic specifies the DE10-Lite JP1 2×20 GPIO expansion I/O as **3.3-V LVTTL**.
- Arduino Uno Rev3 digital I/O operates at **5 V**.
- **Never apply 5 V directly to a DE10-Lite FPGA GPIO input.** Damage may be permanent.
- Join FPGA GND and Arduino GND for UART signal reference. Do not casually tie separately supplied 5 V power rails together.
- Arcade button/joystick **dry contacts** can be connected directly to 3.3 V FPGA inputs with appropriate pull-ups. The USB encoder in a kit is not needed for direct GPIO use.
- LED-illuminated buttons often have **separate LED power pins**; do not confuse LED power with switch COM/NO contacts.

### 4.2 Wiring each microswitch to the FPGA (recommended)

```text
DE10-Lite 3.3 V --[10 kΩ pull-up]--+-- FPGA input pin
                                  |
                            NO switch contact
                                  |
                            COM switch contact
                                  |
                                 GND
```

Open switch = logic `1`; pressed switch = logic `0` (**active-low**). A joystick with a shared common conductor may use the common on GND and one separate signal for each direction. Confirm with continuity mode before power-on. Use FPGA-side 3.3 V and GND; never route arcade-kit 5 V into the FPGA input line.

### 4.3 Proposed JP1 physical pin map (verify board orientation)

From the Terasic DE10-Lite user manual, Figure 3-18 and Table 3-7. **JP1 header numbers below are physical header numbers, not numbered ports on Arduino.**

| Function | JP1 physical pin | FPGA location | Verilog signal |
|---|---:|---|---|
| Joystick UP | 1 | `PIN_V10` | `joy_up_n` |
| Joystick DOWN | 2 | `PIN_W10` | `joy_down_n` |
| Joystick LEFT | 3 | `PIN_V9` | `joy_left_n` |
| Joystick RIGHT | 4 | `PIN_W9` | `joy_right_n` |
| Button ATTACK_1 | 5 | `PIN_V8` | `attack1_n` |
| Button ATTACK_2 | 6 | `PIN_W8` | `attack2_n` |
| Button START | 7 | `PIN_V7` | `start_n` |
| Button MENU/BACK (optional) | 8 | `PIN_W7` | `menu_n` |
| FPGA UART TX | 9 | `PIN_W6` | `uart_tx` |
| FPGA UART RX | 10 | `PIN_V5` | `uart_rx` |
| Ground | 12 | GND | `GND` |
| Optional 3.3 V source for pull-ups | 29 | 3.3 V | `3V3` |

**Do not use JP1 pin 11: it is 5 V, not a regular signal pin.** Pin 29 is the 3.3 V supply. Header pin 30 is an alternative GND. Assign I/O standard `3.3-V LVTTL` in Quartus and verify the signal-to-physical-pin mapping with the board manual before powering the breadboard.

Illustrative `.qsf` snippets:

```tcl
set_location_assignment PIN_P11 -to MAX10_CLK1_50
set_instance_assignment -name IO_STANDARD "3.3-V LVTTL" -to MAX10_CLK1_50

set_location_assignment PIN_V10 -to joy_up_n
set_location_assignment PIN_W10 -to joy_down_n
set_location_assignment PIN_V9  -to joy_left_n
set_location_assignment PIN_W9  -to joy_right_n
set_location_assignment PIN_V8  -to attack1_n
set_location_assignment PIN_W8  -to attack2_n
set_location_assignment PIN_V7  -to start_n
set_location_assignment PIN_W7  -to menu_n
set_location_assignment PIN_W6  -to uart_tx
set_location_assignment PIN_V5  -to uart_rx

set_instance_assignment -name IO_STANDARD "3.3-V LVTTL" -to joy_up_n
set_instance_assignment -name IO_STANDARD "3.3-V LVTTL" -to joy_down_n
# Repeat the I/O standard assignment for each remaining external signal.
```

For built-in HEX, LED and KEY outputs/inputs, use **Terasic-provided project pin assignments** instead of guessing pins. Seven-segment outputs are **active-low** (`0` turns a segment ON).

### 4.4 Suggested serial bridge wiring (one feasible example)

Use Arduino's **hardware USB serial (`Serial`) for communication with PC**. Avoid using Uno D0/D1 as an independent FPGA serial channel at the same time, because they share the USB serial connection. A practical bridge prototype can use `SoftwareSerial` at a modest **9,600 baud** on other pins:

| Connection | Direction | Caution |
|---|---|---|
| FPGA `uart_tx` → Arduino D10 (SoftwareSerial RX) | 3.3 V → 5 V MCU input | Verify Uno input-high compatibility; logic-level shifting is acceptable/preferred |
| Arduino D11 (SoftwareSerial TX) → FPGA `uart_rx` | **5 V → 3.3 V FPGA input** | **Requires 5 V-to-3.3 V level conversion** |
| FPGA GND ↔ Arduino GND | Common reference | Required; don't tie power rails together |
| Arduino USB → PC | USB | Serial port, e.g. 115,200 baud |

Because `SoftwareSerial` has timing/receive limitations, start with **short event packets**, low update rate, and end-to-end loopback tests. Use a better UART bridge or 3.3 V USB-UART adapter if traffic becomes complicated. A 3.3 V USB-UART adapter could eliminate Arduino entirely, if course requirements allow it.

---

## 5. Detailed FPGA module plan

Structure the design into independent modules so every digital-design concept can be demonstrated and simulated separately.

| Proposed module | Inputs | Outputs | Key digital-design concept | First standalone test |
|---|---|---|---|---|
| `sync_2ff.v` | Raw external switch input, clock | Synchronized signal | Metastability reduction | Single toggle remains stable in clock domain |
| `debounce.v` | Synchronized active-low input, clock | Stable level / pulse | Counter, edge detection | Bounce pulse ignored, held press registered |
| `input_controller.v` | Joystick, attacks, START | Debounced action levels & one-shot events | Combinational decoding + sequential capture | LEDs reflect buttons and direction |
| `tick_generator.v` | 50 MHz clock, reset | `tick_1hz`, optional smaller tick | Clock divider via counter-enable | One pulse per 50,000,000 cycles |
| `game_fsm.v` | START, 1 Hz tick, winner/timeout | READY, COUNTDOWN, FIGHT, ROUND_OVER, GAME_OVER | Finite-state machine | Predictable state transitions in Questa |
| `round_timer.v` | Reset/load, enable, 1 Hz tick | Seconds left, timeout | Register/counter | `60,59,…,0` exactly once per second |
| `scoreboard.v` | Win events, reset | P1/P2 round wins | Sequential state registers | One point per win; no duplicate increments |
| `health_controller.v` (target) | Hit events, new-round | P1/P2 health, KO flags | Saturating subtraction, comparators | 100→90→…→0, never negative |
| `sevenseg_decoder.v` | Decimal digit 0–9 | 7-seg outputs | Combinational logic / `case` | Correct active-low digits |
| `uart_tx.v` / `uart_rx.v` | Packet bytes / serial pin | Serialized packet / parsed bytes | FSM, counters, data framing | End-to-end loopback at chosen baud |
| `arcade_top.v` | Pins + clock | FPGA GPIO/LED/HEX/UART | Integration / structural design | Full board demo |

### 5.1 Recommended FSM transitions

```text
  RESET
    │
    ▼
  READY  -- START -->  COUNTDOWN -- after 3 ticks --> FIGHT
    ▲                                           │
    │                                           ├── KO event
    │                                           └── timer reaches zero
    │                                                ▼
    └────────── new round / restart ◀── ROUND_OVER
                                               │
                                         match finished
                                               ▼
                                            GAME_OVER
```

Suggested configurable defaults: 60-second fight clock, 3-second countdown, first-to-two round wins, 100 HP per player, 10 HP damage per accepted hit. The existing Pygame reference already uses 100 HP and 10 damage per hit. **These are proposal values, not requirements.** Decide match rules before writing state logic.

**Reset design:** On reset, state=READY, timer set to 60, P1/P2 scores 0, both health registers 100, pending events cleared. Clarify whether START begins a new round or only transitions to COUNTDOWN.

**Timer design:** Keep the 50 MHz input as a single real clock and generate an enable pulse for slower timing. Avoid generating a new uncontrolled logic clock using a fabric counter output. In `always @(posedge clk)` update seconds only when `tick_1hz && state==FIGHT`.

**Button semantics:** Directions are levels (held while pressed). Attack and START should usually generate **one-shot pulses** on a debounced press edge. Provide a policy for simultaneous left+right inputs (neutral recommended).

### 5.2 System-of-record decision (avoid duplicate rules)

- **MVP:** FPGA is authoritative for state, timer, and score; Pygame is authoritative for animation and collision. Pygame cannot silently maintain a separate timer that contradicts FPGA.
- **Target with health controller:** Pygame determines a successful hit, sends a verified event to FPGA; FPGA reduces HP, selects KO/winner, and returns the new health/state. Pygame only *displays* this result.
- Ensure a hit gets counted once: an attack key press is not equivalent to a successful hit. Send a hit event only after Pygame collision + cooldown logic validates it.

---

## 6. PC–FPGA communication design

Start with human-readable, newline-delimited ASCII messages, so Arduino Serial Monitor and Python can inspect them. Later convert to framed binary packets if needed.

**Illustrative MVP messages (design proposal, not existing protocol):**

| Sender | Packet example | Meaning |
|---|---|---|
| FPGA → PC | `BTN,LEFT,1\n` | LEFT is now held |
| FPGA → PC | `BTN,LEFT,0\n` | LEFT was released |
| FPGA → PC | `EVT,ATTACK1\n` | Attack #1 press edge |
| FPGA → PC | `STATE,FIGHT\n` | FSM entered FIGHT |
| FPGA → PC | `TIME,42\n` | 42 seconds remaining |
| PC → FPGA | `HIT,P2,1\n` | One validated hit against P2 (advanced) |
| FPGA → PC | `HP,100,90\n` | FPGA-authoritative P1/P2 HP (advanced) |

**Recommended protocol rules:** Every message ends in `\n`; every command has a documented direction; no periodic button spam if events suffice; send held-state updates only when changed and send periodic low-rate state snapshots for recovery; add sequence number/ACK for hit commands before using FPGA HP control; define response to malformed or stale messages; ensure loss of USB does not lock controls permanently. A direct event format such as `E,0017,HIT,P2\n` allows repeated packets to be detected.

### 6.1 Suggested first integration test

1. Compile UART TX on DE10-Lite and send `READY\n` once per second (or transmit from a testbench first).
2. Use Arduino to relay FPGA serial data to computer USB serial.
3. Observe `READY` in Serial Monitor or a minimal Python reader.
4. Reverse direction: send `START\n` from PC to FPGA; toggle an FPGA LED on receipt.
5. Only after bidirectional messages work, connect the full FSM and Python game.

---

## 7. Python game integration: reference repository

**Reference:** https://github.com/AadityaPanda/Street_Fighter

The repository is a current **single-player, Warrior-vs-AI Wizard** game written in Python/Pygame. It documents `pygame`, `numpy`, `opencv-python` requirements, run command `python src/main.py`, gameplay keys `A`/`D`/`W`/`R`/`T`, and a mouse-driven menu. The repository notes that an older prebuilt release was two-player, but **the source branch described in README is single-player**.

### Recommended software plan

1. Clone the project; create a project-specific branch and confirm it runs unchanged.
2. Locate the game update loop, keyboard input paths, state transitions, collision checks and score updates.
3. Add one input abstraction: `GameInput(left, right, jump, attack1, attack2, start)`.
4. Implement a `keyboard_adapter` and a `serial_fpga_adapter` that both produce the same `GameInput` structure. Keep keyboard control as a fallback.
5. Read serial data **non-blockingly** (Pygame frame rendering must not block on serial reads).
6. Use FPGA FSM and timer updates to gate game start, pause attack inputs outside FIGHT, and show TIME/score.
7. If health moves to FPGA, send successful hit events and display the FPGA-returned HP instead of Pygame's independent calculation.
8. Replace or supplement the mouse-only menu with joystick-based selection and START/ATTACK to confirm.
9. Show attribution and check the repository/assets licenses before redistributing publicly.

**First software acceptance test:** Game playable entirely by keyboard before connecting any external controls. Next: same actions triggered by serial messages produced from a mock Python sender. Only then link the FPGA.

---

## 8. Development stages with pass/fail checkpoints

### Stage 0: Freeze decisions and inspect purchases

**Tasks:** Verify instructor requirements, final deadline, team responsibilities, exact item models, screen video interface, available power supplies; photograph switch terminals and labels; measure continuity.

**Pass:** One signed-off architecture sheet, one inventory table, one pin-map sheet, MVP/stretches separated.

### Stage 1: Board-only DE10-Lite bring-up

**Tasks:** Create a fresh Quartus project for `10M50DAF484C7G`; import Terasic pin assignments; program via USB-Blaster; prove LED blink from 50 MHz; read on-board switches; display digits on HEX; simulate in Questa.

**Pass:** `LED` blinks at one second; switches change outputs; HEX digits 0-9 display as designed. Save screenshots, waveform and `.sof`.

### Stage 2: External controller input

**Tasks:** Wire only UP first with 3.3 V pull-up and switch to GND; test on LED; add debounce; then wire other controls; document active-low and joystick diagonal behavior.

**Pass:** No ghost presses in 100 taps, correct hold behavior, safe idle state; no unknown floating inputs.

### Stage 3: Timer, FSM and scoreboard

**Tasks:** Implement 1 Hz tick, START handling, COUNTDOWN/FIGHT/ROUND_OVER logic, timer rollover/timeout, win scores. Use switches or temporary on-board KEY to simulate events before adding serial.

**Pass:** Testbench covers start, countdown, fight, timeout, knockout, restart, reset; visible scoreboard behaves exactly like simulation.

### Stage 4: Arduino serial bridge

**Tasks:** Verify Arduino on PC alone; verify level-shifted FPGA ↔ Arduino line; test UART echo, packet parsing and disconnect recovery.

**Pass:** 100+ consecutive valid messages without corruption; both directions verified; meter confirms no FPGA input receives 5 V.

### Stage 5: Game integration

**Tasks:** Modify Pygame input adapter; map joystick to movement, attacks to R/T; gate actions by FPGA FSM; synchronize remaining time and round score; optional bidirectional hit events.

**Pass:** Full round played with physical controller, authoritative FPGA timer, correct win/timeout event, keyboard backup works.

### Stage 6: Packaging and reliability

**Tasks:** Measure actual components; CAD the cabinet; first print control panel/mounts; provide ventilation and port access; route wires with strain relief; transfer proven wiring to perfboard; label connectors and use removable board mounts.

**Pass:** 30-minute demonstration without intermittent control failure or unexpected reset; cables not pulled loose by controller use.

### Stage 7: Final verification and submission

**Tasks:** Run acceptance matrix; archive source, Quartus project, QSF, Questa testbenches/waves, Arduino sketch, Python requirements, schematics, photos, license/attribution, demo video and presentation.

**Pass:** A teammate can follow README and reproduce the demonstration without relying on one person's memory.

---

## 9. Time plan (relative sprints; adjust to the actual deadline)

| Sprint | FPGA / digital-design track | Software & physical track | Demonstrable checkpoint |
|---|---|---|---|
| **W1** | Board bring-up, 7-seg, clock, input sketch | Game runs from source; inventory + screen check | LEDs/HEX demo + standalone Pygame |
| **W2** | Input synchronizers, debounce, joystick pin map | Keyboard/serial abstraction | Joystick controls DE10-Lite LEDs |
| **W3** | 1 Hz tick, FSM, round timer and testbenches | Serial bridge proof of concept | Entire round cycles on LEDs/HEX |
| **W4** | UART parser/TX, score, integrated top | Pygame receives FPGA events | Physical arcade playable on PC |
| **W5** | Optional HP/damage logic + robust sync | Better UX, cabinet CAD, first test print | Full demo, win/lose and timer aligned |
| **W6** | Regression, testbench coverage, freeze design | Perfboard, final print, report/video | 30-minute reliable public demo |

If fewer than four weeks are available, **remove two-player support, custom PCB, all-FPGA graphics and standalone startup from scope**. Submit the tested PC-connected version.

---

## 10. Suggested responsibilities (team to approve)

| Workstream | Lead (suggestion) | Reviewer/integration partner |
|---|---|---|
| FPGA project, clock, input, UART pin mapping | Junho | Deokho |
| FSM, timers, score/health logic | Junho + Deokho pair design | Both independently review testbenches |
| Game setup, Pygame adapters, collision events | Deokho | Junho |
| Arduino bridge / voltage-level safety | Both at bench | Both verify before powering up |
| Cabinet CAD, printing, assembly | Deokho + Junho | Both |
| End-to-end test, report/presentation | Both | Both |

This is a **proposed split**, not an established assignment. Both students should be able to explain the FSM, timing design, hardware/software interface and how to recover from a failure.

---

## 11. Test & evaluation plan

| Test ID | Test | Expected result | Evidence |
|---|---|---|---|
| T01 | Power/reset | FSM=READY; scores zero; timer preset | Board photo + waveform |
| T02 | Single START press with bounce | Enters countdown only once | Debounce waveform |
| T03 | Joystick held LEFT | Continuous left state; no phantom attack | LEDs + game video |
| T04 | Simultaneous LEFT/RIGHT | Neutral or documented priority | Simulation waveform |
| T05 | Round timer | Decrements exactly once per second during FIGHT only | Stopwatch comparison + HEX video |
| T06 | Timeout | No negative seconds; round concludes | Questa waveform |
| T07 | KO/damage | HP saturates at zero; winner correct | Simulation scoreboard |
| T08 | Serial link with repeated commands | Duplicate hit event not double counted | Serial log / sequence IDs |
| T09 | Serial unplug mid-game | Documented pause/recovery or safe failure | Reconnect test |
| T10 | Arcade durability | 30-minute session; 100 presses per input with no loose wires | Test log |
| T11 | Fresh power after flashing | FPGA configuration load works as expected | Cold boot video (if configured in CFM) |

**Final quantitative report:** number of FPGA modules, simulated test cases, integration test results, latency measurement (if tested), any input mistakes per 100+ taps, resource utilization from Quartus (`logic elements/registers`, memory bits) and known limitations.

---

## 12. Physical cabinet design checklist

- **Measure first, CAD second.** Measure actual board, connectors, joystick shaft, pushbutton panel cutout, purchased screen outer dimensions, power adapter and USB cable bend radius.
- Provide removable base, screw holes/standoffs, access to DE10-Lite USB-Blaster/5 V inputs, Arduino USB, and the programmer (no need to open case for every update).
- Keep board insulated from metal and from loose solder joints; no exposed underside resting directly on plastic screw heads or conductive material.
- Mount the joystick with a rigid top panel so repeated use does not bend it.
- Label control wires and use screw terminals / locking headers or strain relief near the control panel.
- Add ventilation for enclosed electronics, and a clear accessible power-disconnect method.
- Prototype a **control-panel-only print** first. Finish cabinet cosmetics only after game electronics are stable.
- The reference game is drawn by a **computer**: the display should accept the computer's video output for MVP. For the FPGA-only VGA stretch version, display must accept VGA or have a verified active converter.

---

## 13. Repository structure and reproducibility

```text
ECE3700_MiniArcade/
├── README.md
├── docs/
│   ├── project_guideline.md
│   ├── inventory_and_photos.md
│   ├── pin_map.md
│   ├── serial_protocol.md
│   ├── test_results.md
│   └── final_report.md
├── fpga/
│   ├── rtl/
│   │   ├── arcade_top.v
│   │   ├── sync_2ff.v
│   │   ├── debounce.v
│   │   ├── input_controller.v
│   │   ├── tick_generator.v
│   │   ├── game_fsm.v
│   │   ├── round_timer.v
│   │   ├── scoreboard.v
│   │   ├── sevenseg_decoder.v
│   │   ├── uart_tx.v
│   │   └── uart_rx.v
│   ├── tb/
│   │   ├── tb_game_fsm.v
│   │   ├── tb_round_timer.v
│   │   └── tb_uart.v
│   └── quartus/
├── arduino/
│   └── uart_bridge/
├── game/
│   ├── original_reference_notes.md
│   └── adapters/
├── mechanical/
│   ├── cad/
│   └── prints/
└── demonstrations/
    ├── photos/
    └── videos/
```

Keep **original reference project code separate from modified files** and follow its MIT license and attribution instructions; check third-party asset licenses independently. Commit after each working milestone. Exclude build caches and irrelevant binary artifacts but preserve a reproducible Quartus project and release `.sof` / flash programming artifact with instructions.

---

## 14. Risks, fallbacks and decision gates

| Risk | Early warning | Mitigation / fallback |
|---|---|---|
| **5 V damages 3.3 V GPIO** | Uncertain wiring/Arduino pins | Multimeter and level shifter before connection; test each signal alone |
| Purchased display incompatible with source | HDMI/VGA/SPI inputs unclear | Test actual screen input independently; use conventional computer monitor for MVP |
| Pygame source has single-player assumptions | P2 requires widespread code changes | Keep 1-player versus AI for final; P2 as stretch |
| Full standalone goal grows too large | VGA/sprites replace Digital Design work | Freeze PC-connected design; optional very simple VGA game later |
| Duplicate timer/health maintained in both systems | Numbers disagree on HEX and screen | One authoritative owner per state value; explicit protocol |
| UART errors/SoftwareSerial limitations | Dropped packets under load | 9600 FPGA link, low traffic, ACK/sequence IDs; upgrade to better adapter |
| Controls bounce or float | Random repeated attacks | 3.3 V pull-ups, synchronization, debounce, consistent grounding |
| Fragile breadboard in public demo | Intermittent play | Soldered perfboard and restrained cable harness |
| Team integration delayed | Modules independently work but cannot exchange data | Freeze naming, bit polarity and packet format by W2; integrate once per week |

**Go/no-go decisions:** By end of W1, prove game runs and the screen interface is understood. By end of W3, prove FPGA FSM+timer+real controls. By end of W4, prove one end-to-end playable round. If a gate fails, reduce optional features rather than introducing additional boards.

---

## 15. Specific actions to start now (before parts arrive)

1. **Confirm the game runs** on a laptop: `git clone https://github.com/AadityaPanda/Street_Fighter.git`, install `docs/requirements.txt`, then `python src/main.py` as documented in the repository.
2. **Create the Quartus project** for `10M50DAF484C7G` and import DE10-Lite manufacturer's pin file if provided. Test LED blink and active-low HEX 0–9.
3. **Implement `tick_generator.v`** and `round_timer.v`; simulate a short counter with a parameterized clock divider for fast Questa testing (do not simulate 50 million clock cycles per simulated second unnecessarily).
4. **Sketch state transition table** for READY/COUNTDOWN/FIGHT/ROUND_OVER/GAME_OVER and specify which module owns timer, scores and health.
5. **Prepare an inventory sheet** including each order link, exact product title, expected interface, quantity, delivered/photo status, and missing supporting parts.
6. **Agree on MVP milestone:** one playable single-player-vs-AI round with FPGA FSM, timer, and external buttons; place two-player/standalone in optional scope.

### First integrated demonstration target

> Press arcade START → FPGA changes READY to COUNTDOWN → FPGA updates HEX to show countdown → FIGHT begins → moving joystick makes the Warrior move in Python → ATTACK causes game action → FPGA controls 60-second round timer → KO or timeout ends the round → score advances on FPGA display.

This is a concrete, testable digital-design demonstration with physical interaction.

---

## 16. Official sources and references

1. **Terasic — DE10-Lite Board Specifications:** https://www.terasic.com.tw/cgi-bin/page/archive.pl?CategoryNo=205&Language=English&No=1021&PartNo=2  
   Confirms 10M50DAF484C7G FPGA, 50 MHz clock resources, 64MB SDRAM, 3.3 V GPIO, Uno R3 expansion header, VGA, LEDs and six HEX displays.
2. **Terasic — DE10-Lite User Manual (PDF):** https://www.siccaad.unam.mx/media/materials/FOOV720515/DE10-Lite_User_Manual.pdf  
   Chapter 3.3–3.8 (switches/HEX/JP1/VGA); Figure 3-18, Table 3-7 (physical GPIO pinout); Chapter 6 (nonvolatile FPGA configuration flash).
3. **Arduino — Uno Rev3 Specifications:** https://store.arduino.cc/products/arduino-uno-rev3/  
   Confirms Uno operates at 5 V; check actual purchased clone's hardware before use.
4. **Street Fighter Python/Pygame reference:** https://github.com/AadityaPanda/Street_Fighter  
   Current source README documents 1-player Warrior vs AI, install instructions, controls, and MIT source license.

