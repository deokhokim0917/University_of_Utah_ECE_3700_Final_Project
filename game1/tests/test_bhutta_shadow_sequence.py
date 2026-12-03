"""Behavioral checks for Bhutta's confirmed four-clone special."""
import unittest
from common import settings as S
from common.authority import LocalAuthority
from game1.actions import ActionControls
from game1.bhutta import CloneManager, CLONE_PREVIEW_SECONDS
from game1.roster import ROSTER, SelectedArena


class ShadowSequenceTests(unittest.TestCase):
    def run_combo(self, block=False):
        authority = LocalAuthority(round_timer=False)
        authority.start();authority.advance(3)  # skip the 3 s COUNTDOWN (restored 2026-11-28)
        arena = SelectedArena((ROSTER[0], ROSTER[1]))
        arena.synchronize(authority.snapshot)
        attacker, target = arena.fighters
        attacker.x, target.x = 480, 700
        manager = CloneManager(0, 31, attacker, seed=1)
        arena.clone_managers[0] = manager
        final_reaction = None
        for _ in range(1800):
            arena.step(S.STEP, [ActionControls(), ActionControls(S.DOWN if block else 0)], authority.snapshot)
            if manager.clones[3].hit_result == 'hit' and final_reaction is None:
                final_reaction = target.reaction
            if not manager.active:
                break
        return [c.hit_result for c in manager.clones], target, final_reaction

    def test_hit_confirms_all_four_and_finisher_knocks_down(self):
        results, target, reaction = self.run_combo()
        self.assertEqual(results, ['hit'] * 4)
        self.assertEqual(reaction, 'fall')
        self.assertIsNone(target.combo_lock)

    def test_blocked_first_hit_stops_the_combo(self):
        results, target, _ = self.run_combo(block=True)
        self.assertEqual(results, ['blocked', None, None, None])
        self.assertIsNone(target.combo_lock)

    def test_clones_spawn_near_opponent_and_strikes_flow(self):
        authority = LocalAuthority(round_timer=False); authority.start();authority.advance(3)  # skip the 3 s COUNTDOWN (restored 2026-11-28)
        arena = SelectedArena((ROSTER[0], ROSTER[1])); arena.synchronize(authority.snapshot)
        attacker, target = arena.fighters
        attacker.x, target.x = 150, 1000
        manager = CloneManager(0, 73, attacker, seed=1); arena.clone_managers[0] = manager
        hit_times = {}
        for frame in range(240):
            arena.step(S.STEP, [ActionControls(), ActionControls()], authority.snapshot)
            for clone in manager.clones:
                if clone.state == 'summon':
                    self.assertLessEqual(abs(clone.spawn_x - target.x), 130)
                self.assertNotEqual(clone.state, 'run')
                if clone.hit_result == 'hit' and clone.slot not in hit_times:
                    hit_times[clone.slot] = frame * S.STEP
        self.assertEqual(len(hit_times), 4)
        self.assertLess(hit_times[3] - hit_times[0], 1.0)

    def test_first_attack_miss_cancels_followups(self):
        authority = LocalAuthority(round_timer=False); authority.start();authority.advance(3)  # skip the 3 s COUNTDOWN (restored 2026-11-28)
        arena = SelectedArena((ROSTER[0], ROSTER[1])); arena.synchronize(authority.snapshot)
        attacker, target = arena.fighters
        attacker.x, target.x = 200, 700
        manager = CloneManager(0, 74, attacker, seed=1); arena.clone_managers[0] = manager
        for frame in range(240):
            if manager.clones[0].state == 'startup':
                target.x = 1100
            arena.step(S.STEP, [ActionControls(), ActionControls()], authority.snapshot)
            if not manager.active: break
        self.assertEqual([c.hit_result for c in manager.clones], ['miss', None, None, None])

    def test_preview_precedes_damage_and_has_four_distinct_positions(self):
        from game1.bhutta_visuals import BhuttaVisuals
        for x in (48, 640, S.WIDTH - 48):
            positions = BhuttaVisuals.clone_preview_positions(x)
            self.assertEqual(len(set(positions)), 4)
            self.assertTrue(all(40 <= p <= S.WIDTH - 40 for p in positions))
        authority = LocalAuthority(round_timer=False); authority.start();authority.advance(3)  # skip the 3 s COUNTDOWN (restored 2026-11-28)
        arena = SelectedArena((ROSTER[0], ROSTER[1])); arena.synchronize(authority.snapshot)
        manager = CloneManager(0, 75, arena.fighters[0], seed=1); arena.clone_managers[0] = manager
        for _ in range(int((CLONE_PREVIEW_SECONDS - .03) / S.STEP)):
            arena.step(S.STEP, [ActionControls(), ActionControls()], authority.snapshot)
        self.assertTrue(all(c.state == 'pending' and c.hit_result is None for c in manager.clones))

if __name__ == '__main__':
    unittest.main()
