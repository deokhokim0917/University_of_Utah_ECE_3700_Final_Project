"""Hardware-free tests for the integrated Tetris UART client."""
import unittest
from common.protocol import HELLO, HEARTBEAT, Snapshot, TETRIS, crc8
from common.tetris_serial import TetrisSerial


class FakeSerial:
    def __init__(self):
        self.input = bytearray()
        self.output = bytearray()
        self.closed = False

    @property
    def in_waiting(self):
        return len(self.input)

    def read(self, n):
        data = self.input[:n]
        del self.input[:n]
        return bytes(data)

    def write(self, data):
        self.output.extend(data)
        return len(data)

    def close(self):
        self.closed = True

    def drain(self):
        result = bytes(self.output)
        self.output.clear()
        return result


class FakeGame:
    run_id = 1
    paused = False
    over = False

    def __init__(self):
        self.actions = []

    def action(self, name):
        self.actions.append(name)
        if name == 'pause':
            self.paused = not self.paused


class TetrisSerialTests(unittest.TestCase):
    def setUp(self):
        self.port = FakeSerial()
        self.serial = TetrisSerial('fake', factory=lambda: self.port)
        self.game = FakeGame()

    def status(self, frame=1, mask=0, edges=(0, 0, 0, 0, 0, 0), **kw):
        pkt = Snapshot(session=self.serial.session, linked=True, state=TETRIS,
                       frame=frame, mask1=mask, edges=edges, seconds=0, hp1=0, **kw).encode()
        self.port.input.extend(pkt)

    def test_hello_selects_tetris_mode(self):
        self.serial.poll(self.game, 0)
        sent = self.port.drain()
        self.assertEqual(len(sent), 13)
        self.assertEqual(sent[:4], b'\xc3\x3c\x01' + bytes([HELLO]))
        self.assertEqual(sent[10], 1)  # mode id
        self.assertEqual(crc8(sent[:-1]), sent[-1])

    def test_heartbeat_run_pause_and_epoch(self):
        self.serial.poll(self.game, 0)
        self.port.drain()
        self.status()
        self.serial.poll(self.game, 20)
        pkt = self.port.drain()
        self.assertEqual(pkt[3], HEARTBEAT)
        self.assertEqual(pkt[10:12], b'\x01\x01')  # running, epoch 1
        self.game.paused = True
        self.status(frame=2)
        self.serial.poll(self.game, 150)
        pkt = self.port.drain()
        self.assertEqual(pkt[10:12], b'\x00\x01')  # stopped
        self.game.run_id += 1
        self.game.paused = False
        self.status(frame=3)
        self.serial.poll(self.game, 151)
        pkt = self.port.drain()
        self.assertEqual(pkt[10:12], b'\x01\x02')  # restart epoch and run

    def test_inputs_and_short_press_counters(self):
        self.serial.poll(self.game, 0)
        self.port.drain()
        self.status(mask=0)
        self.serial.poll(self.game, 20)
        self.assertEqual(self.game.actions, [])  # first status establishes baseline
        self.port.drain()
        self.status(frame=2, mask=1 << 2)
        self.serial.poll(self.game, 40)
        self.assertEqual(self.game.actions, ['left'])
        self.status(frame=3, mask=0, edges=(0, 1, 0, 0, 0, 0))
        self.serial.poll(self.game, 60)
        self.assertEqual(self.game.actions, ['left', 'rotate'])
        self.status(frame=4, mask=1 << 7, edges=(0, 1, 0, 0, 0, 0))
        self.serial.poll(self.game, 80)
        self.assertTrue(self.game.paused)

    def test_snapshot_minutes_and_seconds(self):
        snap = Snapshot(state=TETRIS, seconds=53, hp1=98, linked=True)
        self.assertEqual(Snapshot.decode(snap.encode()), snap)
        with self.assertRaises(ValueError):
            Snapshot.decode(Snapshot(state=TETRIS, seconds=60).encode())

    def test_key0_requests_back_once_connected(self):
        self.serial.poll(self.game, 0)
        self.status()
        self.serial.poll(self.game, 20)
        self.status(frame=2, back=True)
        self.serial.poll(self.game, 40)
        self.assertTrue(self.serial.back_requested)

    def test_close(self):
        self.serial.close()
        self.assertTrue(self.port.closed)


if __name__ == '__main__':
    unittest.main()
