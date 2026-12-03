"""Nonblocking serial input for the independent Arduino Player 2 controller."""
import re
from game1.actions import ActionControls

class Player2Serial:
    def __init__(self, port, factory=None, protocol="partner"):
        if factory is None:
            import serial
            factory = lambda: serial.Serial(port, 9600 if protocol == "partner" else 115200, timeout=0, write_timeout=0)
        self.protocol = protocol
        self.factory = factory
        self.ser = None
        self.buffer = bytearray()
        self.mask = 0
        self.previous = None
        self.last_rx = -100.0
        self.retry_at = 0.0
        self.error = 'Waiting for Player 2 Arduino'
        self.pending = 0

    def poll(self, now):
        if self.ser is None:
            if now < self.retry_at:
                return
            try:
                self.ser = self.factory()
            except (OSError, ValueError) as exc:
                self.error = str(exc)
                self.retry_at = now + 1
                return
        try:
            self.buffer.extend(self.ser.read(min(4096, self.ser.in_waiting)))
            while b'\n' in self.buffer:
                line, _, rest = self.buffer.partition(b'\n')
                self.buffer = bytearray(rest)
                mask = self.parse_line(line)
                if mask is None:
                    continue
                if self.previous is not None:
                    self.pending |= mask & ~self.previous
                self.mask = self.previous = mask
                self.last_rx = now
                self.error = ''
            if len(self.buffer) > 128:
                self.buffer.clear()
            if now - self.last_rx > .5:
                self.mask = self.pending = 0
                self.previous = None
                self.error = 'Waiting for Player 2 Arduino'
        except (OSError, ValueError) as exc:
            self.close()
            self.error = str(exc)
            self.retry_at = now + 1

    def parse_line(self, line):
        if self.protocol == 'partner':
            match = re.search(rb'X:\s*(\d+)\s*\|\s*Y:\s*(\d+)\s*\|\s*Buttons:\s*([01]{7})', line)
            if not match:
                return None
            x, y = int(match.group(1)), int(match.group(2))
            if x > 1023 or y > 1023:
                return None
            buttons = match.group(3)
            mask = (4 if x < 300 else 8 if x > 700 else 0)
            mask |= (2 if y < 300 else 1 if y > 700 else 0)
            # Partner's button string is assumed to be A, B, C, D, ...
            # A = punch, D = kick, B = skill, C = special.
            for i, bit in enumerate((16, 64, 128, 32)):
                if buttons[i] == ord('1'):
                    mask |= bit
            return mask
        try:
            if not line.startswith(b'P2,'):
                return None
            mask = int(line[3:].strip())
            return mask if 0 <= mask <= 255 else None
        except ValueError:
            return None

    def controls(self):
        edge, self.pending = self.pending, 0
        return ActionControls(self.mask & 15, bool(edge & 1), bool(edge & 16),
                              bool(edge & 32), bool(edge & 64), bool(edge & 128), bool(self.mask & 64))

    def close(self):
        if self.ser:
            self.ser.close()
            self.ser = None
        self.mask = self.pending = 0
        self.previous = None
