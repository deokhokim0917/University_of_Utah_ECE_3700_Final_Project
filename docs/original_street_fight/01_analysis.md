# Analysis completed before implementation

## What the attachments actually contain

All archive entries were inventoried and all text source/document files were
read. The bundled Python bytecode cache is derived build output and was not run
or reused. The full 12-page PDF was extracted and read; its first page was also
visually checked.

| Attachment | Findings |
|---|---|
| `ECE3700_Mini_Arcade_Full_Project_Guideline(1).pdf` | Team planning version 1.0, dated 2026-11-12; 8 MVP bullets, optional targets, tests T01-T11, proposed schedule. No instructor-issued rubric or grading weights are present. |
| `FPGA_Arcade_Verilog_ECE3700(2).zip` | 15 synthesizable modules, two testbenches, documentation; board-only top has no external UART pins; external top is a future one-player interface. |
| `NEON_STACK_Tetris_FPGA(1).zip` | A falling-block Pygame game, one-player input-only UART RTL, debounce testbench and an Uno sketch. It is not a fighting-game reference. |

The guideline points to https://github.com/AadityaPanda/Street_Fighter . Its
public README describes single-player Warrior versus Wizard AI, a mouse menu,
animations and MIT source licensing. Its older prebuilt release is described as
two-player. The repository README and LICENSE were inspected online. Attempts
to fetch `src/main.py` and `src/fighter.py` failed; no claim is made to have read
or adapted those source files. Individual sprite/music/font permissions were
not established. No such assets were reused.

**Consequences:** a literal requirement to modify that exact reference remains
unmet until the missing source is available. The delivered games are original
implementations of the requested mechanics. This is a documented substitution,
not an assertion that an absent attachment was analyzed. Confirm with the
instructor whether source adaptation itself is mandatory. The source is not
needed to run either delivered game.

## Existing Verilog: reuse decisions

| Original module | Decision and reason |
|---|---|
| `debounce.v` | Reused unchanged: two flip-flops plus stable-state counter. New top uses 250,000 cycles = 5 ms. |
| `arcade_input.v` | Reused logic for each player; only bit-mapping comments updated. |
| `uart_tx.v`, `uart_rx.v` | Reused unchanged at 115200 8N1. |
| `seven_segment.v` | Reused unchanged, active-low gfedcba. |
| `health_system.v`, `scoreboard.v`, `game_timer.v` | Reused unchanged: saturating HP, first-to-two scores and enabled decrement. |
| `clock_enable.v` | Replaced with a phase counter in `match_engine.v`: original global 1 Hz tick can shorten the first second of a newly started round. |
| `game_fsm.v` | Replaced: needs COUNTDOWN and session/disconnect reset behavior. |
| `combat_logic.v` | Removed from the new project: attack presses cannot directly damage a distant player. Python validates spatial hits. |
| `uart_status.v` | Replaced: old 7-byte packet lacks inputs, CRC, session, round ID and acknowledgement. |
| `arcade_system.v`, top modules | Reintegrated for two input sets and a real bidirectional serial connection. New top has explicit pins. |

The old protocol accepts raw `S` and `C` bytes and reports status at roughly 1 Hz.
It is incompatible with the new versioned 28-byte status/13-byte command format.
Do not mix the new games with the old FPGA image or NEON STACK's two-byte format.

The NEON STACK code confirms useful input-adapter ideas, but none of its Tetris
gameplay is relevant to fighting. Its Uno sketch only calls `Serial.begin` and
has an empty loop; it does not relay FPGA bytes from the ATmega328P to USB as a
software bridge and supplies no independent reverse channel. It is not reused.

## Requirements and evidence matrix

The supplied guideline is the primary design reference, with its MVP bullets
treated as required. Two local players are a stretch goal there; the updated
request chooses one human against a computer. Full standalone operation
is not part of this PC-connected deliverable.

| Guideline item | Delivered design | Still needed for acceptance |
|---|---|---|
| Real joystick and at least two buttons | P1 7-bit controller; P2 GPIO remains available but computer is controlled in Python. Down can block with two action buttons | Actual switches, pull-ups, assembly and press tests |
| Synchronize/debounce in Verilog | Reused two-FF/counter modules | HDL execution and physical bounce/hold checks |
| 50 MHz hardware timer | Phase counter plus original game_timer | Quartus timing and stopwatch/HEX comparison |
| READY / COUNTDOWN / FIGHT / ROUND_OVER / GAME_OVER | Implemented in match_engine | Execute testbenches and demonstrate on board |
| Seven-segment and LEDs | Timer/countdown, coarse HP and round wins | Verify real pin orientation and displays |
| Tested safe computer interface | 3.3 V USB-UART, framed two-way protocol and host tests | Real bidirectional UART/voltage check |
| Pygame physical controls obey FPGA states | Both games use P1 input through the same SerialManager; computer inputs are generated locally | Pygame runtime and end-to-end physical play |
| Complete round, reset, input, documented testbench | Complete logic, 46 passing Python tests, 4 HDL benches | HDL/Quartus execution and recorded complete round |
| Optional FPGA HP/scores | Implemented, collision outcome codes from Python | Hardware duplicate-hit and KO checks |
| Optional button-driven menu | START, next round, rematch and MENU reset need no mouse | Verify cabinet controls |
| Cabinet/perfboard and durability | Wiring and acceptance procedure supplied | Actual measurements, CAD, assembly, strain relief, 30-minute trial |
| Final evidence package | Source, constraints, tests and instructions | Real .sof/.pof if used, reports, schematics/photos, video and presentation |

There is no basis here to promise a particular grade or claim every physical
requirement is satisfied. Keep the prior working project as a rollback while
bringing up this separate design.

## Sources checked

- Supplied guideline, pages 1, 3-7, 8-10 and 12.
- Terasic DE10-Lite board specifications:
  https://www.terasic.com.tw/cgi-bin/page/archive.pl?CategoryNo=205&Language=English&No=1021&PartNo=2
- Terasic User Manual, tables 3-2 through 3-7 and Figure 3-18 (manufacturer
  document mirrored by Mouser):
  https://www.mouser.com/datasheet/2/598/DE10-Lite_User_Manual-1100361.pdf
- Reference overview/license:
  https://github.com/AadityaPanda/Street_Fighter and
  https://github.com/AadityaPanda/Street_Fighter/blob/main/LICENSE
- Pygame display API: https://www.pygame.org/docs/ref/display.html
- PySerial nonblocking read/write API:
  https://pyserial.readthedocs.io/en/latest/pyserial_api.html

These are design references, not evidence that this specific hardware has run.
