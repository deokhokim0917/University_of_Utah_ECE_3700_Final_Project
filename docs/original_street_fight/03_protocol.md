# UART v1 specification

Both games use this exact protocol. The uploaded legacy seven-byte fighting
packet and two-byte Tetris packet are intentionally incompatible. There is no
ASCII/Serial Monitor command mode.

Physical link: 3.3 V TTL, full duplex, idle high, **115200 baud, 8 data bits,
no parity, one stop bit**, no flow control. At 50 MHz the reused UART divides
by 434 (approximately 115207 baud). A 5 V TTL or RS-232 adapter is unsuitable.

Integers of two bytes are little-endian. All other values are binary bytes.
CRC-8/ATM: polynomial 0x07, initial value 0, no reflection, xor-out 0. Includes
every byte before the final CRC, including magic/version. Check vector:
ASCII `123456789` -> 0xF4. Implementations are in `common/protocol.py`,
`command_rx.v`, and `status_tx.v`.

## PC to FPGA: 13 bytes

| Offset | Field | Values |
|---|---|---|
| 0-1 | Magic | C3 3C |
| 2 | Version | 01 |
| 3 | Opcode | 1 HELLO, 2 HEARTBEAT, 3 HITS |
| 4-5 | Session | Nonzero 16-bit ID chosen by host |
| 6-7 | Sequence | HITS: expected previous ACK + 1, modulo 65536 |
| 8-9 | Round ID | HITS: copy most recent FPGA round ID |
| 10 | Hit against P1 | 0 none, 1 punch, 2 kick, 3 blocked punch, 4 blocked kick |
| 11 | Hit against P2 | Same codes; both may be nonzero for a trade |
| 12 | CRC | CRC of bytes 0..11 |

For HELLO/HEARTBEAT, set sequence, round ID and both hit fields to zero.
HELLO with a new session resets match and ACK=0; repeated HELLO with the same
session does not reset it again. HEARTBEAT is accepted only for the established
session. Both refresh the 500 ms watchdog. HITS do not refresh that watchdog.

The first HITS sequence is 1. The host sends only one unacknowledged HITS command
at a time and retries it every 75 ms. FPGA accepts only the expected next
sequence for the active session. Old/out-of-order sequences are ignored.
For the expected sequence, stale round IDs or invalid damage codes are
acknowledged but not applied. Valid hits outside FIGHT or after timeout/KO
also have no damage effect. The acknowledgement confirms processing, not
necessarily a change to HP; the returned HP/state is authoritative.

Damage amounts are chosen in hardware: punch 8, kick 12, blocked punch 2,
blocked kick 3. No arbitrary damage byte is accepted. Health saturates at zero.
The PC sends a hit only during an attack's active collision window, once per
attack, after checking block state. Holding an attack button does not emit
repeated hit commands.

## FPGA to PC: 28 bytes, nominally 100 reports/second

| Offset | Field | Meaning |
|---|---|---|
| 0-1 | Magic | A5 5A |
| 2 | Version | 01 |
| 3 | Report counter | 8-bit wrapping counter |
| 4-5 | Session | Established session; 0 before handshake |
| 6-7 | ACK | Last processed HITS sequence |
| 8-9 | Round ID | 16-bit counter incremented on new round or match clear |
| 10 | State | 0 READY, 1 COUNTDOWN, 2 FIGHT, 3 ROUND_OVER, 4 GAME_OVER |
| 11 | Seconds | 60..0; only decrements during FIGHT |
| 12 | Countdown | 3..0 |
| 13-14 | HP1, HP2 | Each 100..0 |
| 15-16 | Wins1, Wins2 | Each 0..2 |
| 17-18 | P1/P2 held inputs | P1 is used; P2 is retained for wire compatibility but ignored by the current player-versus-CPU game |
| 19-21 | P1 jump/punch/kick press counters | Three independent wrapping 8-bit counters |
| 22-24 | P2 jump/punch/kick press counters | Same |
| 25 | Link alive | 0 or 1 |
| 26 | Winner | 0 none/draw, 1 P1, 2 P2 |
| 27 | CRC | CRC of bytes 0..26 |

| Input bit | Action | Physical polarity |
|---|---|---|
| 0 | UP / jump | Pin low when pressed |
| 1 | DOWN / block alternative | Pin low when pressed |
| 2 | LEFT | Pin low when pressed |
| 3 | RIGHT | Pin low when pressed |
| 4 | PUNCH | Pin low when pressed |
| 5 | KICK | Pin low when pressed |
| 6 | BLOCK | Pin low when pressed |
| 7 | Unused | Internally tied inactive |

START/MENU are handled by FPGA, so they do not need to become host input bits.
The computer's actions originate in Python and use the existing HITS command
for confirmed collisions against P1. P2 switch inputs are not required.
The whole state snapshot is latched before byte transmission. Counter values
and levels therefore belong to the same report. A short press/release can still
be seen through an increment even when neither held-state snapshot catches it.

## Error handling and compatibility

The host parser slides one byte after invalid frames; the FPGA parser examines
a sliding 13-byte window. Either recovers from noise or a dropped byte at the
next valid frame, even if magic bytes occur inside payload. CRC is an error
detector, not encryption or authentication. A valid frame with unsupported
version is ignored. Unknown opcodes do nothing.

The host clears unsent hits on a new round. Any in-flight hit is retried/drained
with its original sequence/round ID. A new process uses a new nonzero session
ID and resets the match. A physical board reset sets session=0 and forces a new
handshake. Simultaneous raw left/right remains visible in the packet; Pygame
neutralizes those directions. The debugger shows raw masks in hexadecimal.

Examples can be generated without hardware:

```python
from common.protocol import command, HITS, Snapshot
print(command(HITS, 0x1234, 1, 7, 0, 2).hex(' '))
print(Snapshot().encode().hex(' '))
```

Do not send these examples to a live match from another program. Use the
included probe for observing real inputs and the unit tests for injected hits.
