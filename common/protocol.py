"""UART v1: fixed frames, little-endian 16-bit fields, CRC-8/ATM."""
from dataclasses import dataclass
import struct
from .settings import READY, ROUND_SECONDS

HELLO, HEARTBEAT, HITS, START_ROUND = 1, 2, 3, 4
TETRIS = 5  # Status state identifier (not a command opcode)
COMMAND_MAGIC, STATUS_MAGIC = b'\xc3\x3c', b'\xa5\x5a'
COMMAND_SIZE, STATUS_SIZE = 13, 28

def crc8(data):
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ (0x07 if crc & 0x80 else 0)) & 0xff
    return crc

def command(op, session, sequence=0, round_id=0, hit1=0, hit2=0):
    body = COMMAND_MAGIC + struct.pack('<BBHHHBB', 1, op, session, sequence, round_id, hit1, hit2)
    return body + bytes([crc8(body)])

@dataclass(frozen=True)
class Snapshot:
    frame: int = 0
    session: int = 0
    ack: int = 0
    round_id: int = 0
    state: int = READY
    seconds: int = ROUND_SECONDS
    countdown: int = 0
    hp1: int = 100
    hp2: int = 100
    wins1: int = 0
    wins2: int = 0
    mask1: int = 0
    mask2: int = 0
    edges: tuple = (0, 0, 0, 0, 0, 0)
    linked: bool = False
    winner: int = 0
    back: bool = False

    def encode(self):
        body = STATUS_MAGIC + struct.pack('<BBHHH', 1, self.frame, self.session, self.ack, self.round_id)
        body += bytes((self.state, self.seconds, self.countdown, self.hp1, self.hp2,
                       self.wins1, self.wins2, self.mask1, self.mask2, *self.edges,
                       int(self.linked) | (int(self.back) << 1), self.winner))
        return body + bytes([crc8(body)])

    @classmethod
    def decode(cls, data):
        if len(data) != STATUS_SIZE or data[:3] != STATUS_MAGIC + b'\x01' or crc8(data[:-1]) != data[-1]:
            raise ValueError('Invalid status frame')
        if (data[10] > 5 or data[11] > (59 if data[10] == TETRIS else ROUND_SECONDS) or
            data[12] > 3 or
            data[13] > 100 or data[14] > 100 or data[15] > 2 or data[16] > 2 or
            data[25] > 3 or data[26] > 2):
            raise ValueError('Invalid status values')
        session, ack, rnd = struct.unpack_from('<HHH', data, 4)
        return cls(data[3], session, ack, rnd, *data[10:19], tuple(data[19:25]), bool(data[25] & 1), data[26], bool(data[25] & 2))

class StatusParser:
    def __init__(self):
        self.buffer = bytearray()
        self.bad_frames = 0

    def feed(self, data):
        self.buffer.extend(data)
        result = []
        while len(self.buffer) >= STATUS_SIZE:
            try:
                snap = Snapshot.decode(self.buffer[:STATUS_SIZE])
            except ValueError:
                del self.buffer[0]
                self.bad_frames += 1
            else:
                del self.buffer[:STATUS_SIZE]
                result.append(snap)
        return result
