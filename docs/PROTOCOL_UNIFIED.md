# Shared protocol and automatic mode selection

All games use the fighting project's binary serial framing. Refer to `original_street_fight/03_protocol.md` for byte offsets and CRC details. This file documents the *integration additions*.

**UART 115200 baud, 8N1, full duplex, 3.3V logic.**

- PC -> FPGA: 13-byte CRC-8/ATM command frame, magic `C3 3C`, version 1.
- FPGA -> PC: 28-byte CRC-8/ATM status frame, magic `A5 5A`, version 1.
- One and only one client (one game process) can own the serial COM port at any time.

## Game selection

On new valid HELLO (opcode 1), host chooses mode using command byte 10 (reuses `hit1` field for HELLO only):

| HELLO byte 10 | Mode |
|---|---|
| `0` (fighting game's original value) | Fight |
| `1` | Tetris |

Game changes are performed by starting a **new serial session**, not by rewiring, reprogramming a second bitstream, or switching SW9. A new session clears the old game match. The original `link_control.v` implementation and Street Fight HITS opcode 3 remain unchanged.

## Tetris stopwatch control

For Tetris mode, HEARTBEAT (opcode 2) uses two previously-unused fields:

| Command offset | Field | Meaning |
|---|---|---|
| 10 | run | `1` = run, `0` = pause/stop |
| 11 | restart epoch | `run_id mod 256`, incremented by Tetris Python on `Game.restart()` |

A changed restart epoch resets the stopwatch to 00:00. HEARTBEAT is repeated every ~100ms to continue keeping the link alive. On serial-link watchdog timeout the FPGA stops and resets the stopwatch.

## Status in Tetris mode

The frame remains **28 bytes**, with the same CRC and all the same byte offsets as Fighting:

| Status byte | Tetris meaning |
|---|---|
| 10 | `state=5` identifies Tetris |
| 11 | Stopwatch seconds (0..59) |
| 12 | 0 (not used for Tetris) |
| 13 | Stopwatch minutes (0..99; in original fighting `hp1` field) |
| 17 | P1 input bitmap: bits 0..6 same physical P1 inputs; bit 7 from START/KEY1 |
| 19,20,21 | rising-press counters for bits 0,4,5; helps catch short taps |
| 25 | bit 0: link alive; bit 1: KEY0 back pressed |

Other bytes are reserved/retain legacy fight values; Tetris must not treat them as health/score. The shared Python decoder supports state 5 and validates the Tetris seconds range. Street Fight still uses states 0–4 and unchanged frame positions.

## Button mapping and bench DIP switches

`SW9` controls only the source of input buttons (bench switches vs external P1); it is **not** game mode. The same `arcade_input.v` handles both modes. Tetris START/KEY1 is used as PAUSE, and the fighting match engine uses it as START. See `README.md`.

The old NEON STACK pair `0xA5` + one raw byte is **not compatible** and should not be used with this project.
