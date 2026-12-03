import unittest
from game1.flow import Flow, TWO_PLAYER_MODE, VS_INTRO
from game1.menu_input import CONFIRM, MENU_RIGHT
from game1.player2_serial import Player2Serial
from common.settings import RIGHT

class FakeSerial:
    def __init__(self): self.data = bytearray()
    @property
    def in_waiting(self): return len(self.data)
    def read(self, n):
        data = self.data[:n]; del self.data[:n]; return bytes(data)
    def close(self): pass

class TwoPlayerTests(unittest.TestCase):
    def test_separate_character_selection(self):
        flow = Flow(main_menu=True)
        flow.mode = TWO_PLAYER_MODE
        flow.to_selection()
        self.assertEqual(flow.update(.01, {CONFIRM}), 'p2_select')
        first = flow.player
        flow.update(.01, {MENU_RIGHT})
        self.assertEqual(flow.update(.01, {CONFIRM}), 'vs')
        self.assertEqual(flow.state, VS_INTRO)
        self.assertNotEqual(first, flow.cpu)

    def test_player_one_not_blocked_by_held_player_two(self):
        from common.authority import LocalAuthority
        from common.input_manager import Controls
        from common import settings
        from game1.app import Session
        from game1.actions import ActionControls
        class Audio:
            def play(self, name): pass
        session = Session(LocalAuthority(round_timer=False))
        session.flow.mode = TWO_PLAYER_MODE
        session.flow.update(.01, {CONFIRM})
        session.flow.update(.01, {MENU_RIGHT})
        session.flow.update(.01, {CONFIRM})
        session.start_fight()
        session.authority.advance(3)
        session.simulate(settings.STEP, settings.STEP, Controls(), True, Audio(), ActionControls(RIGHT), False)
        self.assertFalse(session.block_controls)
        self.assertTrue(session.block_controls2)
        session.simulate(settings.STEP, settings.STEP, Controls(RIGHT), False, Audio(), ActionControls(RIGHT), False)
        self.assertEqual(session.pending.mask, RIGHT)
        self.assertEqual(session.pending2.mask, 0)

    def test_partner_protocol(self):
        fake = FakeSerial()
        p2 = Player2Serial('fake', factory=lambda: fake)
        fake.data.extend(b'X: 512 | Y: 512 | Buttons: 0000000\n')
        p2.poll(1)
        fake.data.extend(b'X: 900 | Y: 900 | Buttons: 1110000\n')
        p2.poll(1.1)
        c = p2.controls()
        self.assertEqual(c.mask, RIGHT | 1)
        self.assertTrue(c.jump and c.punch and c.skill and c.special)
        self.assertFalse(c.kick)

    def test_partner_buttons_and_vertical_direction(self):
        p2 = Player2Serial('fake', factory=FakeSerial)
        def mask(y, buttons):
            return p2.parse_line(f'X: 512 | Y: {y} | Buttons: {buttons}'.encode())
        self.assertEqual(mask(512, '1000000'), 16)  # A punch
        self.assertEqual(mask(512, '0001000'), 32)  # D kick
        self.assertEqual(mask(512, '0100000'), 64)  # B skill
        self.assertEqual(mask(512, '0010000'), 128) # C special
        self.assertEqual(mask(900, '0000000'), 1)   # up
        self.assertEqual(mask(100, '0000000'), 2)   # down

    def test_serial_edges_and_disconnect(self):
        fake = FakeSerial()
        p2 = Player2Serial('fake', factory=lambda: fake, protocol='arcade')
        fake.data.extend(b'P2,0\n')
        p2.poll(1)
        fake.data.extend(b'P2,216\nP2,8\n') # right + punch + skill + special
        p2.poll(1.1)
        c = p2.controls()
        self.assertEqual(c.mask, RIGHT)
        self.assertTrue(c.punch and c.skill and c.special)
        self.assertFalse(p2.controls().punch)
        p2.poll(1.7)
        self.assertEqual(p2.mask, 0)
        self.assertTrue(p2.error)

if __name__ == '__main__': unittest.main()
