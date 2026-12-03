# Ownership and execution

The actual chain is dry-contact P1 controller -> synchronized/debounced FPGA
inputs -> UART adapter -> Windows Pygame -> computer video output -> monitor.
UART is bidirectional because collision events and heartbeats return to FPGA.
The DE10-Lite's VGA port does not display the Python program.

| Value or function | FPGA mode owner | Keyboard mode owner |
|---|---|---|
| P1 inputs, debounce, press counters | FPGA | KeyboardInput |
| Computer decisions | Python AI using the current arena and FPGA state | Same Python AI |
| Countdown, match FSM, 60-second timer | FPGA | LocalAuthority |
| HP, damage amounts, wins, winner | FPGA | LocalAuthority |
| Positions, gravity, attack windows, collision, block validity | Pygame Arena | Pygame Arena |
| Rendering and sound | Pygame | Pygame |

The keyboard authority is never instantiated in FPGA mode. FPGA snapshots
directly drive displayed HP, timer, wins and state. Positions are local because
the monitor and collision engine run on the same computer.
The CPU opponent is created by `common/ai.py` in both modes. P2 hardware inputs
remain present in the original RTL packet but are ignored by the game. The AI's
landed hits against P1 travel back over the existing UART protocol. No FPGA
bitstream or UART format change is needed to replace local P2 with the CPU.

## Hardware organization

`arcade_top` handles physical ports and asynchronous-reset assertion with
synchronous release. `arcade_system` instantiates both input banks, button
filters, edge counters, UART RX, command parser, link supervisor, match engine,
status sender and six original seven-segment decoders.

`match_engine` instantiates the original timer, health and scoreboard modules.
Its clock-enable condition is a comparison on a counter; every register still
uses the real 50 MHz clock. Starting a countdown resets its phase. Exactly
three complete seconds precede FIGHT, and the first fight decrement happens
one full second later. No logic-generated secondary clock is used.

| State | Entry / exit |
|---|---|
| READY (0) | Reset/session start/menu/disconnect. Live link + START enters COUNTDOWN. |
| COUNTDOWN (1) | 3, 2, 1; then FIGHT. Ignores additional START presses. |
| FIGHT (2) | 60..0; accepts validated collision codes; KO or timeout ends round. |
| ROUND_OVER (3) | Winner is higher HP. Scores once; draw gives no score. START begins next countdown. |
| GAME_OVER (4) | Reached when either score is two. START clears scores and begins a new match. |

The normal next-round transition goes directly from ROUND_OVER to COUNTDOWN
on START, as allowed by the guideline's detailed suggested FSM. MENU always
returns to READY. A double KO or equal-health timeout is a draw/replay.

## Collision and fairness

The simulation steps at 120 Hz, renders at up to 60 FPS, and uses held movement
plus press edges. Startup/active/recovery windows are in `settings.py`.
Both fighters move before collisions are evaluated. Both hit tests complete
before reactions commit, allowing simultaneous trades. A punch or kick can
hit at most once per attack. Misses do not reach the FPGA. Block validity is
evaluated by the PC at collision time; the FPGA chooses the fixed damage for
the reported result (8/12 normal, 2/3 blocked).
The computer chases, attacks with cooldowns, sometimes guards or jumps, and
backs off when its hardware health is low. It cannot write HP or round wins;
the FPGA decides damage and the winner after receiving a collision report.

For simplicity, multiple rapid press edges between host polls coalesce into one
action. There is no combo input queue: presses during an attack or stun are
discarded. A new attack requires release and press. Counter-based edges retain
a short tap across a dropped status packet; they are baselined on new rounds.

## Serial failure policy

A new process/session clears the match to READY. Hardware needs a valid HELLO
before START works. Host heartbeats occur every 100 ms. After 500 ms without
a HELLO/heartbeat, FPGA clears the match, HP and scores, increments the round
ID and refuses damage until the link returns. It does not resume an uncertain
partially played round. A new physical START is required.

After 250 ms without valid status, the PC suppresses controls and freezes its
arena. It attempts reconnection after a one-second status timeout or OS error.
Loss of window focus stops host polling/heartbeats; hardware then follows the
same watchdog policy. In keyboard mode focus loss pauses the game.

Commands have session, sequence and round IDs. Only the expected sequence is
acknowledged as new. Duplicates cannot damage twice. Stale-round or invalid
damage commands consume their expected sequence but apply no damage. The host
can therefore clear queued unsent hits and drain any already transmitted hit
at a round boundary without deadlocking the protocol. This is accidental-error
protection, not a secure protocol against a malicious serial peer.

## Design limitations to explain

At 115200 baud, a 28-byte 8N1 status takes about 2.43 ms on the wire, before USB
buffering. Debounce is 5 ms and reports occur at 100 Hz. These are configured
timings, not measured end-to-end latency. Late hits received after hardware
timeout/KO are ignored. Host hit reactions may animate before the authoritative
HP response arrives. No network play or rollback simulation is implemented.
