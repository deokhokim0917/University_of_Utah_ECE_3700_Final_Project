"""Regression checks for Deokho's kick, command range, and ultimate damage."""
import unittest
from common import settings as S
from common.authority import LocalAuthority
from game1.actions import ActionControls
from game1.deokho import Deokho
from game1.deokho_commands import AttentionCommand, STAMP_PROFILE, ATTENTION_RANGE, ATTENTION_BEHIND
from game1.junho import PRISON_CAPTURE_BEHIND, PRISON_CAPTURE_RANGE
from game1.roster import ROSTER, SelectedArena


class DeokhoBalanceTests(unittest.TestCase):
    def setUp(self):
        self.auth = LocalAuthority(round_timer=False)
        self.auth.start();self.auth.advance(3)  # skip the 3 s COUNTDOWN (restored 2026-11-28)
        deokho = next(c for c in ROSTER if c.factory is Deokho)
        self.arena = SelectedArena((deokho, ROSTER[1]))
        self.arena.synchronize(self.auth.snapshot)
        self.fighter, self.target = self.arena.fighters
        self.fighter.x, self.target.x = 400, 500

    def test_normal_kick_knocks_down_on_hit(self):
        saw_fall = False
        for frame in range(90):
            self.arena.step(S.STEP, [ActionControls(kick=(frame == 0)), ActionControls()], self.auth.snapshot)
            saw_fall |= self.target.reaction == 'fall'
        self.assertTrue(saw_fall)

    def test_attention_range_in_both_facing_directions(self):
        for direction in (1, -1):
            for offset, expected in ((ATTENTION_RANGE, 'confirmed'),
                                     (ATTENTION_RANGE + 1, 'out_of_range'),
                                     (-ATTENTION_BEHIND, 'confirmed'),
                                     (-ATTENTION_BEHIND - 1, 'out_of_range')):
                with self.subTest(direction=direction, offset=offset):
                    self.target.clear_round_effects()
                    self.fighter.ability_direction = direction
                    self.target.x = self.fighter.x + direction * offset
                    command = AttentionCommand(self.fighter, 0, 1)
                    command.decide(self.arena)
                    self.assertEqual(command.outcome, expected)
                    command.release()

        self.assertEqual(ATTENTION_RANGE, 720)                 # pinned 2026-12-02 (Junho range 360 -> 480 only)
        self.assertEqual(ATTENTION_BEHIND, 2 * PRISON_CAPTURE_BEHIND)

    def test_ultimate_damage(self):
        # 2026-12-02: 16 -> 28, just below the 32-36 of the ultimates that can be dodged or guarded.
        self.assertEqual(STAMP_PROFILE.damage, 28)

if __name__ == '__main__':
    unittest.main()
