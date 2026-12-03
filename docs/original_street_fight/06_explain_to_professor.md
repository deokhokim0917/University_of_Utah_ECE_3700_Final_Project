# Explaining the project without memorizing every line

Start with: "Our computer draws the game and detects geometric collisions.
The FPGA conditions real inputs, controls the round timing and state, and owns
health and score registers. UART carries inputs out and validated hit events
back. The FPGA is necessary to run the physical mode."

"Player 1 uses the physical FPGA joystick and buttons; Player 2 is the Python
computer opponent in both editions. It produces the same movement and attack
inputs as a player would. Its confirmed hits are sent to the FPGA, which
updates P1 health. We do not need a second controller or a new bitstream."

## Trace a physical punch

1. The microswitch closes to ground. Its input changes from one to zero.
2. Two flip-flops in `debounce.v` bring it into the 50 MHz domain. They reduce
   metastability propagation; they cannot mathematically eliminate metastability.
3. A stable-state counter waits 250,000 cycles (5 ms). Short bounce pulses do not
   change the clean pressed level.
4. `arcade_system.v` detects the clean rising pressed edge and increments a
   punch counter. A held input remains in the level bitmap but does not keep
   incrementing the edge counter.
5. `status_tx.v` snapshots all values, computes CRC while streaming bytes,
   and the reused `uart_tx.v` emits start/data/stop bits.
6. `StatusParser` verifies the complete frame. `EdgeCounters` notices the
   increment. The fighter starts one punch animation with startup and recovery.
7. `Arena.step` checks the active attack rectangle against the other fighter.
   A miss does nothing. A hit emits a code with session, sequence and round ID.
8. `uart_rx.v` synchronizes/samples the return wire. `command_rx.v` checks its
   header/version/CRC. `link_control.v` rejects duplicate or stale commands.
9. `match_engine.v` selects eight damage (or two if blocked), and the original
   health module subtracts without underflow. KO ends the round and the original
   scoreboard increments the correct player once.
10. The next authoritative snapshot updates the screen. HEX uses the same
    health/timer/score registers, so there is one owner for each result.

## Digital design concepts to demonstrate

| Concept | Concrete code / demonstration |
|---|---|
| Sequential registers | HP and wins update only on clock edges |
| Combinational logic | Damage case table, winner comparison, seven-segment decoder |
| FSM | READY, COUNTDOWN, FIGHT, ROUND_OVER, GAME_OVER; also UART start/data/stop states |
| Counter and clock enable | 50 million cycles per second; all state stays in one clock domain |
| Synchronization | Two-FF input and UART RX synchronizers |
| Debouncing | Counter requires stable input for 5 ms |
| Edge detection | Current clean level AND NOT previous level; held press is not repeated |
| Saturating arithmetic | If damage >= HP, assign zero rather than unsigned wraparound |
| Framing and error detection | CRC, fixed packet formats and byte-stream resynchronization |
| Idempotence | Repeated HITS sequence cannot reduce HP twice |
| Watchdog | No heartbeat for 500 ms clears an uncertain match |
| Simulation | Reduced clock parameters and self-checking assertions before hardware |
| Timing constraints | 20 ns main clock; review internal timing closure in Quartus |

## Questions to practice

**Why not calculate the whole game in Python?** The course needs meaningful
digital hardware design. In physical mode, Python cannot independently advance
the round clock, assign damage, award scores or start a match.

**Why not do graphics on the FPGA?** This scope uses the PC as a renderer.
A self-contained VGA game would need a separate video/graphics engine, and
Python does not execute merely because we store a bitstream in flash.

**Why a two-way UART?** Inputs/state go to Python; confirmed collisions and
heartbeats return. A button press alone is not proof that a fighter was hit.

**Why a phase counter instead of the original free-running 1 Hz pulse?** A
free-running pulse might occur immediately after START. Resetting phase on
round entry guarantees a full first second.

**What happens at simultaneous KO or equal-health timeout?** Draw, no round
win, replay. Both hits from one physics step travel in the same command.

**What have you actually verified?** Answer using `05_testing.md` and your
bench evidence. Do not claim Quartus compilation, timing or physical operation
from software unit tests alone.

## Suggested study order

Read `seven_segment.v`, `game_timer.v`, `health_system.v`, `scoreboard.v`, then
`match_engine.v`. Trace one countdown and KO in a waveform. Next read the input
modules, then the UART modules and protocol table. Only after this, trace the
Python input -> fighter -> collision -> hit-command path. The two renderers
are presentation code and can be studied last.
