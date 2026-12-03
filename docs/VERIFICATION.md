# Verification

## Automated tests

| Suite | Command | What it covers |
|---|---|---|
| Integration (Python) | `python -m unittest discover -s tests -v` | UART protocol + CRC-8, session handshake, timeouts, sequence wrap, Tetris HELLO/HEARTBEAT, arcade menu, Player-2 serial parsing, Tetris graduation flow |
| ECE Showdown (Python) | `python -m unittest discover -s game1/tests -v` | Combat core, parry, KO/knockdown, every fighter's kit and ultimate, cinematics, stages, training mode, frame pacing, two-player select |
| UAC Tetris (Python) | `python -m unittest discover -s tetris_premium/tests -v` | Santa's Forge crafting |
| Verilog | `python tools/run_hdl_tests.py` | Icarus Verilog runs `tb_match`, `tb_link`, `tb_io`, `tb_system`, `tb_tetris_stopwatch`; every status frame the hardware emits is decoded by the real Python parser |
| Verilog (Questa) | `do fpga/tb/run_questa.do` | Same testbenches plus `tb_display` and `tb_p2_input` |

Protocol logic is tested against fake serial ports, so the Python suites need no hardware.
The game-loop tests start pygame with `SDL_VIDEODRIVER=dummy`, so pygame must be installed.

## FPGA build

The design compiles in Quartus Prime Lite 25.1 for the DE10-Lite (`10M50DAF484C7G`):

* 2,175 / 49,760 logic elements (4 %), 1,395 registers, 86 / 360 pins
* All timing constraints met on the 50 MHz clock (setup slack +7.378 ns, hold slack +0.340 ns)

See `fpga/quartus/output_files/*.summary` for the full reports.

## Hardware acceptance checklist

1. **Keyboard mode:** launch the menu, Tetris and the fighter without a board. Check movement, pause,
   restart, scoring and the CPU opponent.
2. **Bench switches:** with SW9 ON, SW0-SW6 light LED0-LED6, and SW7/KEY1 triggers START or PAUSE.
3. **UART:** use only a 3.3 V logic adapter. Confirm status frames arrive and the session handshake completes.
4. **Tetris mode:** HEX3-HEX0 count MM:SS upward, pause stops the clock, restart and game over behave correctly.
5. **Fight mode:** the 3-second READY countdown, 99-second round, hit/health, score and rematch all match the HEX displays.
6. **Mode switch:** exit one game and launch the other. The FPGA picks the right mode with no reprogramming.
7. **Link loss:** unplug the UART mid-game. The watchdog resets to a safe state after the timeout.
