<div align="center">

# 🕹️ Utah Arcade

**An FPGA-controlled mini arcade cabinet: one DE10-Lite board, one shared UART protocol, and two Pygame games.**

*Final project for ECE 3700 (Digital System Design) at the University of Utah, Fall 2026*

![Verilog](https://img.shields.io/badge/HDL-Verilog-8A2BE2)
![FPGA](https://img.shields.io/badge/FPGA-Intel%20MAX%2010%20(DE10--Lite)-0071C5)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Pygame](https://img.shields.io/badge/Pygame-2.6-2E8B57)
![Code: MIT](https://img.shields.io/badge/Code-MIT-green)
![Art: All rights reserved](https://img.shields.io/badge/Art-All%20rights%20reserved-red)

<img src="arcade_assets/fighter_card.png" width="49%" alt="ECE Showdown fighting game"> <img src="arcade_assets/tetris_card.png" width="49%" alt="UAC Tetris">

</div>

---

## Videos

| Trailer | Hardware demo | Full walkthrough |
|:---:|:---:|:---:|
| [![UAC Arcade trailer](https://img.youtube.com/vi/iGA3e3ygQMo/hqdefault.jpg)](https://youtu.be/iGA3e3ygQMo) | [![Hardware demo](https://img.youtube.com/vi/u3syPbmVcCQ/hqdefault.jpg)](https://youtu.be/u3syPbmVcCQ) | [![Full walkthrough](https://img.youtube.com/vi/SckRraraeXc/hqdefault.jpg)](https://youtu.be/SckRraraeXc) |
| A short look at the games | Two players on the real FPGA hardware | Every feature explained in detail |

---

## Overview

Utah Arcade turns a Terasic **DE10-Lite** board into the "brain" of a two-game arcade machine.
The FPGA reads and debounces a real arcade joystick and buttons. It owns the game timers, health,
rounds and scoreboard and drives the seven-segment displays. It talks to a PC over a CRC-checked
UART link. The PC renders the graphics in Pygame and obeys the state the hardware reports.

| Game | What it is |
|---|---|
| **ECE Showdown** (`game1/`) | A Street-Fighter-style fighting game starring ECE professors and the two of us. Each fighter has a full-screen ultimate cinematic, and there are school-themed stages, training mode and 1P vs CPU or 2-player play. The FPGA runs the 99-second round timer, health and win counter. |
| **UAC Tetris** (`tetris_premium/`) | A Christmas-themed Tetris with a 20-second Santa's Forge opening, professor/student campus events, a graduation ending, block-skin crafting, achievements and 2-player versus. The FPGA runs a MM:SS stopwatch on the HEX displays. |
| Utah Pocket Fighter (`game2/`) | A lightweight fighting-game variant on the shared engine. |
| NEON STACK (`tetris/`) | The original classic Tetris build (`launch.py tetris-classic`). |

A full-screen **arcade menu** (`arcade_menu.py`) lets players pick a game with the joystick. Holding
**KEY0** for one second (or pressing **TAB**) returns to the menu from inside any game.

### Fighters

| Fighter | Ultimate |
|---|---|
| Professor Bellows | Giant Speaker Construction |
| Professor Benoit | Triple Orbital Strike |
| Professor Bhutta | Shadow Clones |
| Professor Fatemeh | Circuit Domination |
| Professor Habtamu | Muscle Transformation |
| Deokho Kim | Wrong Answer! |
| Junho | Hydro Prison |

---

## System architecture

```mermaid
flowchart LR
    subgraph Cabinet
        JS[Arcade joystick + buttons<br/>3.3 V active-low]
        P2[Arduino Uno + joystick shield<br/>Player 2]
    end
    subgraph DE10-Lite["DE10-Lite (MAX 10 10M50DAF484C7G)"]
        IN[arcade_input + debounce]
        SYS[arcade_system<br/>match_engine · health_system<br/>game_timer · tetris_stopwatch · scoreboard]
        LINK[link_control<br/>status_tx · command_rx]
        UART[uart_tx / uart_rx<br/>115200 baud]
        HEX[seven_segment<br/>HEX0-5 + LEDs]
    end
    PC[PC: Pygame<br/>arcade menu · ECE Showdown · UAC Tetris]

    JS --> IN --> SYS --> HEX
    SYS <--> LINK <--> UART
    UART -- "28-byte status frame + CRC-8" --> PC
    PC -- "13-byte command frame + CRC-8" --> UART
    P2 -- "USB serial" --> PC
```

* **Hardware is authoritative.** Pygame detects hits and sends `HIT` events. The FPGA applies the
  damage, decides round/match results and reports the authoritative state back.
* **One bitstream for every game.** The game's UART `HELLO` selects fighting or Tetris mode
  automatically, so there is no separate `.sof` per game.
* The full frame format is in [`docs/PROTOCOL_UNIFIED.md`](docs/PROTOCOL_UNIFIED.md).

### FPGA build results (Quartus Prime Lite 25.1)

| Resource | Used |
|---|---|
| Logic elements | 2,175 / 49,760 (4 %) |
| Registers | 1,395 |
| Pins | 86 / 360 (24 %) |
| Setup slack @ 50 MHz | +7.378 ns (timing met) |

---

## Getting started

### Requirements

* Windows 10/11 with **Python 3.12**
* `pygame` and `pyserial` (see `requirements.txt`)
* For hardware: a DE10-Lite, Quartus Prime Lite, and a **3.3 V** USB-UART adapter. The USB-Blaster is
  not a serial port, and a 5 V Arduino TX line must never go straight into the FPGA.

### Install and play (keyboard only, no FPGA needed)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

.\.venv\Scripts\python.exe launch.py menu       # arcade menu (or double-click PLAY_ARCADE.bat)
.\.venv\Scripts\python.exe launch.py fighter    # ECE Showdown directly
.\.venv\Scripts\python.exe launch.py tetris     # UAC Tetris directly
```

> 🎵 Music for UAC Tetris is not included in the repo. Drop your own MP3/OGG files into
> `tetris_premium/music/` and they will loop or shuffle automatically.

### Run with the FPGA

1. Open `fpga/quartus/utah_arcade.qpf` in Quartus and compile it, or program the prebuilt
   `fpga/quartus/output_files/utah_arcade.sof` directly.
2. Wire the controller and UART as shown in [`docs/WIRING.md`](docs/WIRING.md).
3. Launch with the adapter's COM port:

```powershell
.\.venv\Scripts\python.exe launch.py menu --port COM5
.\.venv\Scripts\python.exe launch.py fighter --port COM5 --p2-port COM7   # 2P with the Arduino shield
```

**Bench mode (no harness):** set **SW9 ON** to drive the inputs from the board's switches (SW0-SW6 = actions,
SW7/KEY1 = start/pause, KEY0 = back).

---

## Controls

**ECE Showdown (keyboard)**

| Action | Player 1 | Player 2 |
|---|---|---|
| Move / jump / crouch | `A` `D` / `W` / `S` | Arrow keys |
| Punch / Kick | `1` / `2` | `U` / `I` |
| Skill / Special | `3` / `4` | `O` / `P` |
| Confirm / Back | `1`, `Enter` / `2`, `Esc` | `U` / `I` |

**UAC Tetris:** ←/→ move · ↑ or `X` rotate · ↓ soft drop · `Space` hard drop · `Shift` hold · `P` pause · `M` mute

**FPGA input map (shared by every game)**

| Bit | Tetris | Fighter |
|---|---|---|
| 0 UP | Rotate | Jump |
| 1 DOWN | Soft drop | Block |
| 2 / 3 LEFT / RIGHT | Move | Move |
| 4 Action 1 | Rotate | Punch |
| 5 Action 2 | Hard drop | Kick |
| 6 Action 3 | Hold | Skill |
| 7 START | Pause | Start round |

---

## Repository layout

```text
├── launch.py · arcade_menu.py · arcade_return.py    Launcher, arcade menu, back-to-menu hook
├── run_tetris_premium.py                            Adds FPGA input + menu return to UAC Tetris
├── common/          Shared fighting engine, UART protocol, serial managers
├── game1/           ECE Showdown (fighters, cinematics, stages, HUD, assets, tests)
├── game2/           Utah Pocket Fighter
├── tetris_premium/  UAC Tetris
├── tetris/          NEON STACK classic Tetris
├── fpga/
│   ├── rtl/         Verilog design (arcade_top and its submodules)
│   ├── tb/          Testbenches + Questa script
│   └── quartus/     Quartus project, pin assignments, timing constraints, prebuilt .sof
├── arduino/         Player-2 joystick sketch
├── tests/           Python test suite
├── tools/           HDL test runner, diagram and showcase generators, serial probe
├── docs/            Protocol, wiring, verification and design notes
└── licenses/        Source provenance
```

---

## Testing

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v          # integration tests
.\.venv\Scripts\python.exe -m unittest discover -s game1/tests -v    # fighting-game tests
.\.venv\Scripts\python.exe -m unittest discover -s tetris_premium/tests -v
.\.venv\Scripts\python.exe tools/run_hdl_tests.py                    # Verilog testbenches (needs iverilog + vvp)
```

Verilog testbenches cover the UART link, match engine, display, I/O debouncing, the Player-2 input
path, the Tetris stopwatch and a full-system test. They can also run in Questa with
`fpga/tb/run_questa.do`. See [`docs/VERIFICATION.md`](docs/VERIFICATION.md) for details.

---

## Documentation

| Doc | Contents |
|---|---|
| [`docs/PROTOCOL_UNIFIED.md`](docs/PROTOCOL_UNIFIED.md) | UART frame format, CRC-8, game modes |
| [`docs/WIRING.md`](docs/WIRING.md) | Controller, JP1 header and UART wiring (+ SVG diagrams) |
| [`docs/VERIFICATION.md`](docs/VERIFICATION.md) | What was tested and how |
| [`docs/game1/CORE_ARCHITECTURE.md`](docs/game1/CORE_ARCHITECTURE.md) | Fighting-game code structure |
| [`docs/game1/BALANCE.md`](docs/game1/BALANCE.md) | Fighter stats and damage values |
| [`docs/How_To_Play_ECE_Showdown.pdf`](docs/How_To_Play_ECE_Showdown.pdf) | Printable controls guide |
| [`tetris_premium/README.md`](tetris_premium/README.md) | UAC Tetris features and controls |

---

## Team

| | |
|---|---|
| **Deokho Kim** | [@deokhokim0917](https://github.com/deokhokim0917) |
| **Junho Yun** | [@JUNO0304](https://github.com/JUNO0304) |

ECE 3700-301 Digital System Design, University of Utah.

## Credits and license

* **Code:** [MIT License](LICENSE).
* **Artwork** (all original images: fighters, stages, UI, Tetris art, menu cards, diagrams):
  **All rights reserved.** See [`licenses/ASSETS_LICENSE.md`](licenses/ASSETS_LICENSE.md).
  The characters depict real people, so please do not copy, repost or reuse the images.
* Third-party fonts, sound effects and reference documents are listed in
  [`licenses/PROVENANCE.md`](licenses/PROVENANCE.md).
* The fighting game was inspired by
  [AadityaPanda/Street_Fighter](https://github.com/AadityaPanda/Street_Fighter) (MIT, © 2024 Aaditya Panda).
  None of its code or assets are redistributed here.
* UAC Tetris uses DejaVu fonts under their own license (`tetris_premium/assets/fonts/LICENSE.txt`).
* This is a student project. It is not affiliated with or endorsed by the University of Utah, and it is
  not related to Capcom's *Street Fighter*.
