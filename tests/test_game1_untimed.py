"""Arcade Fighter's untimed policy, independent of rendering or hardware."""
import unittest

from common.authority import LocalAuthority
from common.settings import COUNTDOWN, FIGHT, GAME_OVER, READY, ROUND_OVER


class UntimedMatchTests(unittest.TestCase):
    def setUp(self):
        self.authority = LocalAuthority(round_timer=False)

    def fight(self):
        self.authority.start()
        self.authority.advance(3)
        self.assertEqual(self.authority.snapshot.state, FIGHT)

    def test_get_ready_is_preserved(self):
        self.authority.start()
        self.authority.advance(2.99)
        self.assertEqual(self.authority.snapshot.state, COUNTDOWN)
        self.authority.advance(.01)
        self.assertEqual(self.authority.snapshot.state, FIGHT)

    def test_elapsed_time_cannot_end_or_change_round(self):
        self.fight()
        self.authority.hits(1, 0)  # Unequal HP must not cause a timeout win.
        snapshot = self.authority.snapshot
        for dt in (59.99, .01, 60, 3600):
            self.authority.advance(dt)
            self.assertEqual(self.authority.snapshot, snapshot)

    def test_large_step_across_get_ready_does_not_timeout(self):
        self.authority.start()
        self.authority.advance(3600)
        self.assertEqual(self.authority.snapshot.state, FIGHT)
        self.authority.hits(0, 1)
        self.assertEqual(self.authority.snapshot.state, FIGHT)

    def test_zero_seconds_placeholder_does_not_end_on_hit(self):
        self.fight()
        self.assertEqual(self.authority.snapshot.seconds, 0)
        self.authority.hits(3, 4)
        s = self.authority.snapshot
        self.assertEqual((s.hp1, s.hp2, s.state), (98, 97, FIGHT))

    def test_ko_first_to_two_and_rematch(self):
        for expected_state in (ROUND_OVER, GAME_OVER):
            self.fight()
            for _ in range(9):
                self.authority.hits(0, 2)
            s = self.authority.snapshot
            self.assertEqual((s.hp1, s.hp2, s.winner, s.state),
                             (100, 0, 1, expected_state))
            self.authority.finish_round()  # Repeated completion cannot add wins.
            self.assertEqual(self.authority.snapshot, s)
        self.assertEqual(self.authority.snapshot.wins1, 2)
        self.authority.start()
        s = self.authority.snapshot
        self.assertEqual((s.wins1, s.wins2, s.hp1, s.hp2), (0, 0, 100, 100))
        self.authority.advance(3600)
        self.assertEqual(self.authority.snapshot.state, FIGHT)

    def test_cpu_ko_and_double_ko(self):
        for hits, winner in (((2, 0), 2), ((2, 2), 0)):
            self.authority.reset()
            self.fight()
            for _ in range(9):
                self.authority.hits(*hits)
            s = self.authority.snapshot
            self.assertEqual((s.state, s.winner), (ROUND_OVER, winner))

    def test_reset_stays_untimed_and_ignores_damage(self):
        self.fight()
        old_round = self.authority.snapshot.round_id
        self.authority.reset()
        self.authority.hits(2, 2)
        s = self.authority.snapshot
        self.assertEqual((s.state, s.hp1, s.hp2, s.seconds), (READY, 100, 100, 0))
        self.assertNotEqual(s.round_id, old_round)
        self.fight()
        self.authority.advance(600)
        self.assertEqual(self.authority.snapshot.state, FIGHT)

    def test_completion_boundary_can_be_used_later(self):
        self.fight()
        self.authority.hits(1, 0)
        self.authority.finish_round()
        s = self.authority.snapshot
        self.assertEqual((s.state, s.winner, s.wins2), (ROUND_OVER, 2, 1))


if __name__ == '__main__':
    unittest.main()
