# Test results and acceptance procedure

## What was actually run during creation

| Check | Result |
|---|---|
| Read all supplied source/documents and PDF | Complete; missing fighting ZIP identified |
| Python compileall | Passed |
| Standard-library unittest discovery | 46 tests passed; detailed log in `test_results_python.txt` |
| Computer opponent | Chases and lands damage against idle player, pauses outside FIGHT and resets behavior for the next round |
| Combat model | Whiffs, one hit/attack, kick reach, block, trades, movement+attack, neutral opposite directions, jump/landing, walls and round reset passed |
| Local match authority | Countdown, full first second, timeout, KO, saturation, draws, first-to-two and restart passed |
| Host UART bytes/device model | CRC, partial frames, noise, deleted byte, partial writes, duplicate retries, stale rounds, sequence wrap and board-reset/reconnect passed |
| Pygame graphics/audio/window execution | NOT RUN: dependency unavailable; install attempt failed |
| Actual PySerial COM-port operations | NOT RUN: dependency/device unavailable |
| Icarus/Questa HDL simulation | NOT RUN: simulator unavailable; supplied runner reports this and exits nonzero |
| Quartus synthesis/fitter/timing | NOT RUN: Quartus unavailable |
| FPGA, wiring, adapter, measured latency | NOT TESTED |

The in-memory device model tests host behavior; it does not execute Verilog.
Do not treat it as hardware-in-the-loop testing. Testbench PASS messages in
source are expected outputs, not recorded results.

## Automated checks to run locally

From the package root:

```powershell
py -m unittest discover -s tests -v
py tools/run_hdl_tests.py
.\.venv\Scripts\python.exe -m game1.main --smoke 360 --demo --mute --screenshot previews/game1.png
.\.venv\Scripts\python.exe -m game2.main --smoke 360 --demo --mute --screenshot previews/game2.png
```

Inspect both screenshots for clipping; then launch normally to test actual
keyboard input, sound and window focus. The smoke test uses a dummy display,
so it cannot prove desktop interaction or physical controls.

HDL benches run at reduced clock-frequency parameters to simulate seconds
quickly. They preserve counter behavior while avoiding billions of 50 MHz
cycles. `tb_system` sends real simulated UART bit streams in both directions;
the runner decodes its FRAME lines using `common/protocol.py`, catching a
hardware/software byte-order mismatch. `tb_io` loops back all 256 byte values.

## Manual gameplay acceptance for EACH game

1. Launch keyboard mode. Enter: see 3,2,1 then 60. Let a complete no-hit round
   expire: result DRAW, score unchanged, no negative timer. Enter starts again.
2. Move fighters together. Punch once and hold: exactly one attack, eight damage.
   Release/press to repeat. Kick: twelve damage and longer startup/reach.
3. Attack from far away: no damage. Jump clear of a hitbox: no damage.
4. Hold block (H or S) as the computer attacks: a blocked punch costs two HP,
   a blocked kick costs three HP. It may take a few attacks to see each.
5. Move while attacking. Hold left+right: neutral. Hold jump: one jump, no flight.
6. Attack while the computer attacks: both can hit in the same active frame.
7. KO one player: health stops at zero and winner gains one round win.
   Win again: GAME OVER/victory. Enter: fresh match with both wins zero.
8. R resets; Escape exits; resize/fullscreen does not distort collision positions.
   F1 exposes green body and yellow attack rectangles.
9. Repeat using FPGA mode with one physical P1 controller. Do not count keyboard
   mode as evidence for the FPGA requirement.

## Hardware acceptance, aligned to guideline T01-T11

| ID | Procedure and pass criterion | Evidence to record |
|---|---|---|
| T01 | KEY0 -> READY, 60, 100/100 HP, 0/0 wins; LED9 returns after handshake | Photo + simulation wave |
| T02 | One bouncing START press -> one three-second countdown | Debounce/START waveform and video |
| T03 | Hold left then release; no ghost attack | LEDs plus probe input mask |
| T04 | Left+right pressed -> both bits visible, player does not move | Probe + game clip |
| T05 | From FIGHT entry measure full 60 seconds; HEX agrees with screen within serial/display delay | Stopwatch video, both displays visible |
| T06 | Timeout ends exactly once and never wraps | Waveform and round score photo |
| T07 | Repeated valid hits saturate HP at zero; one win, correct winner | HDL log and game video |
| T08 | Repeat an identical sequenced hit packet in simulation -> one damage application | tb_link/tb_system logs |
| T09 | Unplug UART during movement/attack; PC stops accepting controls; FPGA aborts after heartbeat loss. Replug -> READY, physical START required | Video and serial log |
| T10 | At least 100 taps per installed P1 switch, then 30-minute player-versus-CPU session with no ghost/stuck input or loose connector | Counts, failures, session duration |
| T11 | Optional configured CFM cold boot loads FPGA image, then PC game connects normally | Cold-boot video |

Also stop/restart the Python program while the board remains powered: the new
session must reset the match. Test physical KEY0 during a fight. Test turning
off the adapter without turning off the board, and switching focus away from
the game. Never preserve a partially played match after serial loss.

## Troubleshooting

| Symptom | First checks |
|---|---|
| `No module named pygame/serial` | Install requirements using the same interpreter that launches the game |
| COM port access denied | Close probe, Serial Monitor and the other game; only one process owns the port |
| LED9 off / connecting panel | Correct adapter COM port, common GND, crossed TX/RX, 115200, new bitstream |
| Only keyboard works | Launch with `--mode fpga --port COMx`; check every physical switch in probe |
| START does nothing | Live UART session required; LED9 must be on; check active-low START/KEY1 |
| Random/stuck directions | Verify COM/NO contacts, 3.3 V pull-ups and grounding; do not connect lamp leads |
| HEX and screen disagree | New protocol/bitstream on both ends; screen uses no local timer in FPGA mode |
| An attack misses visually | Use F1; artwork is decorative around the documented rectangular hitboxes |
| Keyboard combinations missing | Keyboard hardware ghosting; use alternate keyboard or physical FPGA controls |

## What to submit after bench verification

Retain actual synthesis/resource/timing reports, generated programming image,
HDL logs/waves, wiring schematic, labeled photos, cabinet measurements/CAD,
100-press and 30-minute results, measured latency if available, and a short demo
video. Add the actual instructor rubric before asserting final course compliance.
