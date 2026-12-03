"""Parry system (2026-12-02): holding guard never stops an ultimate; a fresh, timed press does.

Run from the project root: python -m unittest game1.tests.test_parry -v
"""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import unittest
from types import SimpleNamespace
from common import settings as S
from game1 import combat as C
from game1.actions import ActionControls as A
from game1.fatemeh import FINAL_TIME, PULSE_TIMES, FINAL_PROFILE
from game1.health import MAX_HP
from game1.tests.test_fatemeh import Harness


class ParryTimingTests(Harness):
    """Fatemeh's Circuit Overload: three pulses + a final blast, each a separate parry."""

    CONTACTS = PULSE_TIMES + (FINAL_TIME,)

    def run_overload(self, guard):
        """guard(overload) -> True to hold BLOCK this frame; runs the cast to its end."""
        self.setup_fight()
        overload = self.activate(420)
        self.finish_activation()
        for _ in range(2000):
            if not self.a.ability:
                break
            self.opponent_control = A(S.BLOCK if guard(overload) else 0)
            self.frame()
        self.opponent_control = A()
        return overload

    def test_holding_guard_does_not_stop_the_ultimate(self):
        overload = self.run_overload(lambda o: True)
        self.assertLess(self.hp2, MAX_HP - FINAL_PROFILE.chip)        # more than chip: it landed
        self.assertTrue(any(result == 'hit' for _, result in overload.results))
        self.assertEqual(self.arena.parries, [])

    def test_a_timed_press_before_every_hit_parries_all_of_them(self):
        pressed = set()

        def guard(o):
            for t in self.CONTACTS:
                if t not in pressed and 0 < t - o.time <= .06:
                    pressed.add(t)
                    return True                                       # one-frame tap per contact
            return False

        overload = self.run_overload(guard)
        self.assertEqual(self.hp2, MAX_HP)                            # zero damage, not even chip
        self.assertEqual([r for _, r in overload.results], ['blocked'] * len(self.CONTACTS))
        self.assertIsNone(self.b.carry)                               # never lifted

    def test_one_press_parries_only_one_hit(self):
        pressed = []

        def guard(o):
            t = self.CONTACTS[0]
            if not pressed and 0 < t - o.time <= .06:
                pressed.append(t)
                return True
            return False

        overload = self.run_overload(guard)
        self.assertEqual(overload.results[0][1], 'blocked')
        self.assertIn('hit', [r for _, r in overload.results[1:]])
        self.assertLess(self.hp2, MAX_HP)

    def test_mashing_guard_does_not_parry_everything(self):
        frames = [0]

        def guard(o):
            frames[0] += 1
            return frames[0] % 2 == 0                                 # press / release every frame
        overload = self.run_overload(guard)
        self.assertLess(self.hp2, MAX_HP)
        self.assertIn('hit', [r for _, r in overload.results])


class ParryUnitTests(unittest.TestCase):
    def arena(self, casting=True):
        arena = C.AbilityArena.__new__(C.AbilityArena)
        spec = SimpleNamespace(name='orbital')
        caster = SimpleNamespace(special_spec=spec, ability='orbital' if casting else '')
        target = SimpleNamespace(y=S.FLOOR, x=600)
        arena.fighters = [caster, target]
        arena.effects, arena.parries, arena.sounds = [], [], []
        arena.resolved_strikes, arena.parried_ids = set(), set()
        return arena, target

    def press(self, arena, mask_sequence, dt=S.STEP):
        for mask in mask_sequence:
            arena.track_guard(1, A(mask), dt)

    def test_normal_hits_keep_the_normal_guard_rules(self):
        arena, target = self.arena(casting=False)
        self.press(arena, [S.BLOCK])
        self.assertIsNone(arena.parried(0, target, 600))

    def test_window_and_consumption(self):
        arena, target = self.arena()
        self.press(arena, [S.BLOCK])
        self.assertTrue(arena.parried(0, target, 600, 'h1'))
        self.assertFalse(arena.parried(0, target, 600, 'h2'))        # the press was consumed
        self.assertIn((0, 'h1'), arena.parried_ids)
        self.assertEqual(len(arena.parries), 1)

    def test_late_press_is_not_a_parry(self):
        arena, target = self.arena()
        self.press(arena, [S.BLOCK] * (int(C.PARRY_WINDOW / S.STEP) + 3))   # held past the window
        self.assertFalse(arena.parried(0, target, 600))

    def test_down_also_arms_and_whiff_locks_out(self):
        arena, target = self.arena()
        self.press(arena, [S.DOWN] + [0] * (int(C.PARRY_WINDOW / S.STEP) + 2))
        self.assertGreater(target.parry_lockout, 0)                   # whiffed during the ultimate
        self.press(arena, [S.BLOCK])
        self.assertFalse(arena.parried(0, target, 600))               # locked out
        self.press(arena, [0] * int(C.PARRY_WHIFF_LOCKOUT / S.STEP + 2) + [S.BLOCK])
        self.assertTrue(arena.parried(0, target, 600))                # re-armed after the lockout


if __name__ == '__main__':
    unittest.main()
