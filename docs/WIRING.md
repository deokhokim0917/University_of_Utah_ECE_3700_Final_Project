# DE10-Lite board wiring — integrated controller

**STOP: 3.3V GPIO only.** Never connect Arduino Uno 5V output/5V UART TX directly to a MAX 10 GPIO. USB-Blaster is for programming only; the game requires a separate 3.3V TTL USB-UART serial interface.

## Try on-board switches first

With SW9 ON, use built-in slide switches SW0..SW6 as button bits 0..6. SW7 emulates START/PAUSE. KEY1 is a momentary START/PAUSE alternative and KEY0 is system reset. SW8 unused. Inputs are active-high for the on-board switches: UP position is 1 (ON). Confirm switches are DOWN/OFF before starting.

These pin assignments were checked against the Terasic DE10-Lite user manual (slide switch table):

| SW | FPGA pin |
|---|---|
| SW0 | C10 |
| SW1 | C11 |
| SW2 | D12 |
| SW3 | C12 |
| SW4 | A12 |
| SW5 | B12 |
| SW6 | A13 |
| SW7 | A14 |
| SW8 | B14 |
| SW9 | F15 |

Source manual: https://www.terasic.com.tw/cgi-bin/page/archive.pl?Language=English&CategoryNo=218&No=1021

## External cabinet buttons (SW9 OFF)

The baseline Street Fight project's JP1 input and UART assignments are retained:

| Function | FPGA pin | JP1 physical pin |
|---|---|---|
| P1 UP | V10 | 1 |
| P1 DOWN | W10 | 2 |
| P1 LEFT | V9 | 3 |
| P1 RIGHT | W9 | 4 |
| P1 action 1 (ROTATE / PUNCH) | V8 | 5 |
| P1 action 2 (HARD DROP / KICK) | W8 | 6 |
| START (Tetris pause) | V7 | 7 |
| MENU (Street Fight reset) | W7 | 8 |
| FPGA UART TX -> adapter RX | W6 | 9 |
| Adapter TX -> FPGA UART RX | V5 | 10 |
| P1 action 3 (HOLD / BLOCK) | Y11 | 20 |
| GND | board ground | 12 or 30 |
| 3V3 pull-up supply | 3V3 | 29 |

### Player 2 (2026-12-01)

With these wired, 2 PLAYERS mode in FPGA mode reads P2 from the board (no Arduino needed). If `--p2-port` is given, the Arduino is used for P2 instead.

| Function | Signal | FPGA pin | JP1 physical pin |
|---|---|---|---|
| P2 UP | P2_N[0] | W5 | 13 |
| P2 DOWN (block) | P2_N[1] | AA15 | 14 |
| P2 LEFT | P2_N[2] | AA14 | 15 |
| P2 RIGHT | P2_N[3] | W13 | 16 |
| P2 action 1 (PUNCH) | P2_N[4] | W12 | 17 |
| P2 action 2 (KICK) | P2_N[5] | AB13 | 18 |
| P2 action 3 (SKILL) | P2_N[6] | AB12 | 19 |
| P2 action 4 (SPECIAL) | P2_SPECIAL_N | AB11 | 21 |

### HOME buttons (2026-12-01)

One extra button per joystick. Either one acts exactly like KEY0 (BACK to the game menu); the FPGA ANDs the three active-low signals and reports `back` to the PC.

| Function | Signal | FPGA pin | JP1 physical pin |
|---|---|---|---|
| P1 HOME (BACK) | P1_HOME_N | W11 | 22 |
| P2 HOME (BACK) | P2_HOME_N | AB10 | 23 |

Switches must be active-low: connect COM to common GND, NO to input, and preferably a 10k pull-up from the input to 3.3V. The Quartus QSF additionally enables FPGA weak pull-ups. **JP1 pin 11 is 5V; do not connect it as a controller input.**

### USB-UART adapter

- FPGA GPIO TX (JP1 pin 9) -> adapter RX.
- Adapter TX (**verified 3.3V logic**, not merely 3.3V power-output setting) -> FPGA GPIO RX (JP1 pin 10).
- Adapter GND -> board GND (JP1 pin 12 or 30).
- Leave adapter VCC/power output unconnected when the board is independently powered.
- Open Device Manager to locate `COMx`; substitute that in commands.

If you have not yet acquired a verified 3.3V USB-UART adapter, you can still test the Quartus counter, switch LEDs and 7-segment static display without serial communication, but actual Python↔FPGA integration requires this serial link.
