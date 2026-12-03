"""Nonblocking serial, session handshake and stop-and-wait hit delivery.

No keyboard inputs or local timer enter this path. Stop polling when the game
loses focus: the board's watchdog then aborts the interrupted match safely.
"""
from collections import deque
import secrets
from .protocol import Snapshot, StatusParser, command, HELLO, HEARTBEAT, HITS, START_ROUND
from .input_manager import EdgeCounters, Controls
from .settings import FIGHT, READY, ROUND_OVER, GAME_OVER

class SerialManager:
    def __init__(self, port, baud=115200, factory=None):
        if factory is None:
            import serial
            factory = lambda: serial.Serial(port, baud, timeout=0, write_timeout=0)
        self.factory = factory
        self.ser = None
        self.snapshot = Snapshot()
        self.parser = StatusParser()
        self.edges = EdgeCounters()
        self.session = secrets.randbelow(65535) + 1
        self.sequence = 1
        self.pending = None
        self.queue = deque()
        self.tx = bytearray()
        self.last_rx = self.last_hello = self.last_heartbeat = self.last_send = -100
        self.retry_at = 0
        self.ready = False
        self.error = 'Waiting for FPGA'
        self.now = 0
        self.start_pending = False
        self.start_round_id = None
        self.last_start = -100

    def start(self):
        """Request one match round; it begins only after the active FPGA session is ready.

        Called when the VS intro finishes or NEXT ROUND is confirmed; never on HELLO.
        A START_ROUND packet may be resent, but the board accepts it only in READY /
        ROUND_OVER / GAME_OVER and for the matching round ID.
        """
        self.start_pending = True
        self.start_round_id = None
        self.last_start = -100

    @property
    def healthy(self):
        return self.ready and self.snapshot.linked and self.now - self.last_rx < .25

    def _disconnect(self, now, error):
        self.error = str(error)
        if self.ser:
            try:
                self.ser.close()
            except OSError:
                pass
        self.ser = None
        self.ready = False
        self.queue.clear()
        self.pending = None
        self.tx.clear()
        self.parser = StatusParser()
        self.edges = EdgeCounters()
        self.session = (self.session % 65535) + 1
        self.sequence = 1
        self.last_hello = self.last_heartbeat = -100
        self.retry_at = now + 1
        self.start_round_id = None
        self.last_start = -100

    def poll(self, now):
        self.now = now
        if self.ser is None:
            if now < self.retry_at:
                return
            try:
                self.ser = self.factory()
                self.last_rx = now
            except (OSError, ValueError) as exc:
                self._disconnect(now, exc)
                return
        try:
            raw = self.ser.read(min(8192, self.ser.in_waiting))
            for snap in self.parser.feed(raw):
                if snap.session != self.session:
                    # A physical FPGA reset clears its session. Re-handshake.
                    self.ready = False
                    continue
                baseline = not self.ready or snap.round_id != self.snapshot.round_id or snap.state != FIGHT
                if not self.ready:
                    self.sequence = (snap.ack + 1) & 65535
                    self.pending = None
                    self.queue.clear()
                    self.tx.clear()
                self.ready = True
                self.last_rx = now
                self.edges.feed(snap.edges, baseline)
                if snap.round_id != self.snapshot.round_id or snap.state != FIGHT:
                    self.queue.clear()  # Unsent events have no sequence yet.
                self.snapshot = snap
                if self.start_pending and self.start_round_id is not None and snap.round_id != self.start_round_id:
                    # A different round has started. If it reached FIGHT, our request
                    # succeeded; otherwise follow a re-handshake/reset boundary.
                    if snap.state == FIGHT:
                        self.start_pending = False
                        self.start_round_id = None
                    else:
                        self.start_round_id = snap.round_id
                        self.last_start = -100
                if self.pending and snap.ack == self.pending[0]:
                    self.pending = None
                self.error = ''
            if now - self.last_rx > 1.0:
                self._disconnect(now, 'Serial status timed out; reconnecting')
                return
            if not self.ready:
                if now - self.last_hello >= .15 and not self.tx:
                    self.tx.extend(command(HELLO, self.session))
                    self.last_hello = now
            else:
                if now - self.last_heartbeat >= .10:
                    self.tx.extend(command(HEARTBEAT, self.session))
                    self.last_heartbeat = now
                if self.start_pending and self.healthy and self.snapshot.state in (READY, ROUND_OVER, GAME_OVER):
                    if self.start_round_id is None:
                        self.start_round_id = self.snapshot.round_id
                    if now - self.last_start >= .15:
                        self.tx.extend(command(START_ROUND, self.session, round_id=self.start_round_id))
                        self.last_start = now
                if self.pending is None and self.queue and self.healthy:
                    rnd, h1, h2 = self.queue.popleft()
                    seq = self.sequence
                    self.sequence = (seq + 1) & 65535
                    self.pending = (seq, command(HITS, self.session, seq, rnd, h1, h2))
                    self.last_send = -100
                if self.pending and now - self.last_send >= .075:
                    self.tx.extend(self.pending[1])
                    self.last_send = now
            if len(self.tx) > 1024:
                self._disconnect(now, 'Serial output stalled')
                return
            if self.tx:
                sent = self.ser.write(bytes(self.tx))
                if sent:
                    del self.tx[:sent]
        except (OSError, ValueError) as exc:
            self._disconnect(now, exc)

    def controls(self):
        if not self.healthy:
            self.edges.pending = [False] * 6
            return [Controls(), Controls()]
        return self.edges.consume((self.snapshot.mask1, self.snapshot.mask2))

    def hits(self, h1, h2):
        if self.healthy and self.snapshot.state == FIGHT and (h1 or h2):
            if len(self.queue) >= 32:
                self._disconnect(self.now, 'Hit queue stalled; match aborted')
            else:
                self.queue.append((self.snapshot.round_id, h1, h2))

    def close(self):
        if self.ser:
            self.ser.close()
            self.ser = None
