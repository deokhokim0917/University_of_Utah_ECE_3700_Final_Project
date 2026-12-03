# DE10-Lite connections and Quartus bring-up

The pin values below match `fpga/quartus/utah_arcade.qsf` and Terasic's DE10-Lite
User Manual Figure 3-18/Table 3-7. JP1 numbers mean physical positions on the
2x20 header, not GPIO indices or Arduino numbers. Confirm the actual board's
pin-1 marking and manual orientation before making connections.

## Controller and UART pin map

Only the P1 switches, START/MENU, UART and ground are required for player versus
computer play. The P2 pins listed below are already assigned in the unchanged
FPGA project; leave them unwired. The project enables weak pull-ups on them.

| Function | Verilog port | JP1 physical pin | FPGA location |
|---|---|---:|---|
| P1 up/jump | P1_N[0] | 1 | PIN_V10 |
| P1 down/block | P1_N[1] | 2 | PIN_W10 |
| P1 left | P1_N[2] | 3 | PIN_V9 |
| P1 right | P1_N[3] | 4 | PIN_W9 |
| P1 punch | P1_N[4] | 5 | PIN_V8 |
| P1 kick | P1_N[5] | 6 | PIN_W8 |
| Shared START | START_N | 7 | PIN_V7 |
| Shared MENU/reset match | MENU_N | 8 | PIN_W7 |
| FPGA TX -> adapter RX | UART_TX_3V3 | 9 | PIN_W6 |
| Adapter TX -> FPGA RX | UART_RX_3V3 | 10 | PIN_V5 |
| P2 up/jump | P2_N[0] | 13 | PIN_W5 |
| P2 down/block | P2_N[1] | 14 | PIN_AA15 |
| P2 left | P2_N[2] | 15 | PIN_AA14 |
| P2 right | P2_N[3] | 16 | PIN_W13 |
| P2 punch | P2_N[4] | 17 | PIN_W12 |
| P2 kick | P2_N[5] | 18 | PIN_AB13 |
| P2 block | P2_N[6] | 19 | PIN_AB12 |
| P1 block | P1_N[6] | 20 | PIN_Y11 |
| Common ground | GND | 12 or 30 | Board ground |
| Pull-up supply | 3V3 | 29 | Board 3.3 V |

**JP1 pin 11 is 5 V. Do not use it for a switch or UART signal.**
Pin 29 is a power pin, not an ordinary I/O. All signal pins listed use 3.3-V
LVTTL. Onboard KEY0/KEY1 use the manufacturer-listed Schmitt-trigger standard.

For each switch: connect its COM to board ground; connect NO to the assigned
input. Add a 10 kOhm resistor from that input to board 3.3 V. Open=1, pressed=0.
The QSF also enables weak pull-ups on external inputs as an idle safeguard;
use the explicit resistors for the initial cabinet wiring. An unused optional
block button must be held high. DOWN is already an alternative block control.
Do not connect the kit's USB encoder outputs or illuminated-button LED power
to these FPGA input pins. Confirm harness common/direction wires by continuity.

## USB-UART adapter

1. Power the DE10-Lite as specified by Terasic, with its programming cable as
   appropriate. The game display connects to the computer's video output.
2. Verify the UART adapter is TTL with **3.3 V TX logic**. A selectable 3.3 V
   supply output does not by itself prove the TX output voltage.
3. Adapter RX -> JP1 pin 9; adapter TX -> JP1 pin 10; adapter GND -> pin 12/30.
4. Leave the adapter VCC/5V/3V3 power-output wire disconnected. Do not tie
   independently powered supply rails together.
5. Plug the adapter's USB into Windows; use its COM port, not USB-Blaster.

An Arduino Uno R3 is unnecessary with this adapter. Its normal GPIO operates
at 5 V, and its sole hardware UART is shared with the onboard USB bridge. A
SoftwareSerial sketch at 9600 would require a different, reduced-traffic
protocol schedule and electrical level conversion. It is not supported by this
115200/100-Hz release. Do not use the uploaded empty-loop D0 bridge sketch.

## On-board controls and display

| Item | Behavior |
|---|---|
| KEY0 | Full hardware reset; clears session, HP, wins, timer and edge counters |
| KEY1 | Same START action as external START_N |
| External MENU | Clears match to READY, keeps the established serial session |
| HEX1:HEX0 | Countdown 03..01 during COUNTDOWN, then fight time 60..00 |
| HEX2 | P1 coarse HP 0..9 (100 and 90 both show 9, matching your original module) |
| HEX3 | P2 coarse HP 0..9 |
| HEX4 | P1 round wins 0..2 |
| HEX5 | P2 round wins 0..2 |
| LED0..LED5 | P1 up, down, left, right, punch, kick levels |
| LED6..LED7 | P2 punch and kick levels |
| LED8 | FIGHT state |
| LED9 | Live serial session |

Thus left-to-right HEX5..HEX0 reads `00 99 60` in READY and `00 99 03` at
countdown entry. It is a compact hardware diagnostic, not six digits of time.
P2 inputs are reported by the existing firmware but ignored by both games.

## Quartus process

1. Extract the new package into a separate folder. Preserve your original
   successfully compiled project and bitstream.
2. Open `utah_arcade.qpf`. Verify top `arcade_top` and part `10M50DAF484C7G`.
3. The QSF lists exactly the 14 RTL files. Do not add testbenches to synthesis.
4. Check pins against the physical board before compiling. CLOCK=P11,
   KEY0=B8, KEY1=A7; all HEX/LED assignments are already supplied.
5. The SDC constrains 50 MHz and marks asynchronous external inputs and
   unsampled display/UART outputs as false paths. It does not waive internal
   register-to-register timing. Check synchronizer recognition and no unexpected
   unconstrained internal paths in TimeQuest. Review the CRC parser timing path.
6. Run full compilation. Save logic/register usage, warnings, worst setup and
   hold slack. Resolve errors/negative slack before programming.
7. Tools -> Programmer -> USB-Blaster, JTAG -> add the generated `.sof` -> Start.
8. Press KEY0, run serial_probe, verify LED9, then press KEY1 to start countdown.
9. Test one externally wired switch before adding the remaining harness.

No compiled bitstream is included because Quartus was not available here.
`.sof` programming is volatile. For a cold-boot demonstration, use Terasic's
documented MAX 10 CFM/`.pof` flow after the volatile image has passed bench
tests; it is a separate verification step. Loading FPGA flash does not make
the Windows/Pygame game execute without a computer.
