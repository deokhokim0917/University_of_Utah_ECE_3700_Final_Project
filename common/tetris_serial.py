"""Tetris controller on the SAME UART wires and frames as Utah Arcade Fighter.

Unlike the legacy 0xA5 + 1-byte bitmap, this uses the existing 28-byte,
CRC-checked Utah Arcade v1 status and 13-byte HELLO/HEARTBEAT commands.

On connect HELLO hit1=1 selects Tetris mode. HEARTBEAT hit1=running and
hit2=restart_epoch controls the FPGA stopwatch without another Verilog parser.
"""
import secrets
from .protocol import HELLO, HEARTBEAT, TETRIS, StatusParser, command


class TetrisSerial:
    def __init__(self, port, baud=115200, factory=None):
        if factory is None:
            import serial
            factory = lambda: serial.Serial(port, baud, timeout=0, write_timeout=0)
        self.ser = factory()
        self.session = secrets.randbelow(65535) + 1
        self.parser = StatusParser()
        self.connected = False
        self.previous = 0
        self.back_previous = False
        self.back_requested = False
        self.last_edges = None
        self.last_repeat = {}
        self.last_receive = 0
        self.last_hello = -1000
        self.last_heartbeat = -1000
        self.last_run_id = None
        self.tx = bytearray()
        self.error = 'Waiting for FPGA session'
        self.minutes = 0
        self.seconds = 0

    def _handle_input(self, game, mask, counters, now):
        # The FPGA provides independent edge counters for UP, ROTATE, DROP.
        # Their changes let a short press survive even if no mask report
        # happened to capture the physical button in its held state.
        remembered = {}
        if self.last_edges is not None:
            for idx, bit in enumerate((0, 4, 5)):
                if counters[idx] != self.last_edges[idx]:
                    remembered[bit] = True
        self.last_edges = tuple(counters[:3])

        actions = ((0, 'rotate'), (1, 'down'), (2, 'left'), (3, 'right'),
                   (4, 'rotate'), (5, 'drop'), (6, 'hold'), (7, 'pause'))
        for bit, name in actions:
            active = bool(mask & (1 << bit))
            edge = active and not (self.previous & (1 << bit))
            repeating = bit in (1, 2, 3) and active and (
                now - self.last_repeat.get(bit, -10000) >= 125
            )
            if remembered.get(bit) or edge or repeating:
                game.action(name)
                self.last_repeat[bit] = now
        self.previous = mask

    def poll(self, game, now_ms):
        # Game.restart() increments run_id. The FPGA detects changes in
        # HEARTBEAT hit2 and resets the stopwatch, even if a packet was lost.
        run_id = game.run_id & 255
        if self.last_run_id != run_id:
            self.last_run_id = run_id
            self.previous = 0
            self.last_edges = None
            self.last_repeat.clear()
            self.last_heartbeat = -1000

        raw = self.ser.read(min(8192, self.ser.in_waiting))
        snapshots = self.parser.feed(raw)
        for snap in snapshots:
            if snap.session == self.session and snap.linked and snap.state == TETRIS:
                if not self.connected:
                    self.previous = snap.mask1  # Do not trigger stale button edges on connect
                    self.last_edges = snap.edges[:3]
                if snap.back and not self.back_previous and self.connected:
                    self.back_requested = True
                self.back_previous = snap.back
                self.connected = True
                self.last_receive = now_ms
                self.minutes, self.seconds = snap.hp1, snap.seconds
                self.error = ''
                # Apply only the latest status once per frame.
                self._handle_input(game, snap.mask1, snap.edges, now_ms)
            else:
                self.connected = False

        if self.connected and now_ms - self.last_receive > 500:
            self.connected = False
            self.error = 'Lost FPGA status; retrying handshake'
            self.previous = 0
            self.last_edges = None

        if not self.connected:
            if now_ms - self.last_hello >= 200:
                self.tx.extend(command(HELLO, self.session, hit1=1))
                self.last_hello = now_ms
        else:
            if now_ms - self.last_heartbeat >= 100:
                running = int(not game.paused and not game.over)
                self.tx.extend(command(HEARTBEAT, self.session,
                                       hit1=running, hit2=game.run_id & 255))
                self.last_heartbeat = now_ms

        if len(self.tx) > 1024:
            raise RuntimeError('Tetris serial transmit buffer stalled')
        if self.tx:
            n = self.ser.write(bytes(self.tx))
            if n:
                del self.tx[:n]

    def close(self):
        self.ser.close()
