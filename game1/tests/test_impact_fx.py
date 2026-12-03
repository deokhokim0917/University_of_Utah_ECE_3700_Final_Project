"""Task 2: tiered impact feedback, hit-stop and screen shake (checklist items 1-7)."""
import unittest
from common import settings as S
from common.authority import LocalAuthority
from game1.actions import ActionControls
from game1.app import Session
from game1.benoit import Benoit, Bicycle
from game1.bhutta import Bhutta
from game1.combat import deliver_events
from game1.combat_rules import AttackProfile, Reaction, SKILL_PROFILE, SPECIAL_PROFILE, NORMAL_PROFILES
from game1.impact_fx import (STYLES, TIER_ORDER, BLOCK, NORMAL, SKILL, SPECIAL, MAX_HITSTOP,
                             MAX_SHAKE, ImpactFeedback, impact_tier)
from game1.roster import ROSTER, SelectedArena

BEN = next(c for c in ROSTER if c.factory is Benoit)
BHU = next(c for c in ROSTER if c.factory is Bhutta)


class SilentAudio:
    def play(self, name): pass


class Harness(unittest.TestCase):
    def setup_arena(self, pair=(BEN, BHU)):
        self.auth = LocalAuthority(round_timer=False); self.auth.start(); self.auth.advance(3)
        self.arena = SelectedArena(pair); self.arena.synchronize(self.auth.snapshot)
        self.a, self.b = self.arena.fighters

    def tick(self, left=None, right=None, n=1):
        for _ in range(n):
            hits = self.arena.step(S.STEP, [left or ActionControls(), right or ActionControls()], self.auth.snapshot)
            deliver_events(self.auth, 'keyboard', [hits] + self.arena.extra_hits)

    def tiers(self):
        return [b.tier for b in self.arena.fx.bursts if b.source != 'clone_spawn']


class HierarchyTests(unittest.TestCase):
    def test_visual_hierarchy_block_normal_skill_special(self):
        fields = ('radius', 'sparks', 'particles', 'core', 'life')
        for lower, higher in zip(TIER_ORDER, TIER_ORDER[1:]):
            for name in fields:
                with self.subTest(lower=lower, higher=higher, field=name):
                    self.assertLess(getattr(STYLES[lower], name), getattr(STYLES[higher], name))
        self.assertEqual(STYLES[NORMAL].shake, 0)            # normal: no screen shake
        self.assertEqual(STYLES[NORMAL].hitstop, 0)
        self.assertLess(STYLES[NORMAL].hitstop, STYLES[SKILL].hitstop)
        self.assertLess(STYLES[SKILL].hitstop, STYLES[SPECIAL].hitstop)
        self.assertLess(STYLES[SKILL].shake, STYLES[SPECIAL].shake)
        self.assertLessEqual(STYLES[SPECIAL].shake, MAX_SHAKE)
        self.assertLessEqual(STYLES[SPECIAL].hitstop, MAX_HITSTOP)

    def test_tier_mapping_and_profile_requests(self):
        self.assertEqual(impact_tier('punch', NORMAL_PROFILES['punch']), NORMAL)
        self.assertEqual(impact_tier('skill', SKILL_PROFILE), SKILL)
        self.assertEqual(impact_tier('special', SPECIAL_PROFILE), SPECIAL)
        self.assertEqual(impact_tier('skill', SKILL_PROFILE, blocked=True), BLOCK)
        self.assertEqual(impact_tier('code', SKILL_PROFILE, clone=True), NORMAL)
        # A profile can request a tier without changing damage or reaction.
        loud = AttackProfile(8, 2, Reaction.HIT, impact='special')
        self.assertEqual(impact_tier('', loud), SPECIAL)
        self.assertEqual((loud.damage, loud.reaction), (8, Reaction.HIT))
        with self.assertRaises(ValueError):
            AttackProfile(8, impact='mega')

    def test_existing_balance_values_unchanged(self):
        self.assertEqual((SKILL_PROFILE.damage, SKILL_PROFILE.chip, SKILL_PROFILE.reaction), (20, 4, Reaction.KNOCKDOWN))
        self.assertEqual((SPECIAL_PROFILE.damage, SPECIAL_PROFILE.chip, SPECIAL_PROFILE.push_speed), (32, 8, 420))
        self.assertEqual([NORMAL_PROFILES[k].damage for k in ('punch', 'kick')], [8, 12])


class ConfirmedHitTests(Harness):
    def test_normal_hit_creates_one_subtle_effect(self):           # item 1
        self.setup_arena(); self.b.x = self.a.x + 100
        self.tick(ActionControls(punch=True)); self.tick(n=20)
        self.assertEqual(self.tiers(), [NORMAL])
        self.assertEqual(self.arena.fx.shake, 0)
        self.assertEqual(self.arena.fx.hitstop, 0)
        self.assertEqual(self.auth.snapshot.hp2, 94)                  # Benoit's left punch (Task 14 combo)

    def test_skill_hit_is_stronger(self):                           # item 2
        self.setup_arena(); self.b.x = self.a.x + 300
        self.tick(ActionControls(skill=True))
        # BICYCLE RUSH (2026-11-26): two ordinary passes (6 + 6), then the third pass (8) is the
        # skill-tier knockdown with shake and hit-stop.
        seen, hp = [], self.auth.snapshot.hp2
        for _ in range(600):
            self.tick()
            if self.auth.snapshot.hp2 != hp:
                hp = self.auth.snapshot.hp2
                seen.append(self.tiers())
                if len(seen) == 3: break
        self.assertEqual(seen, [[NORMAL], [NORMAL], [SKILL]])
        self.assertGreater(self.arena.fx.current_shake, 0)
        self.assertGreater(self.arena.fx.hitstop, 0)
        self.assertEqual(self.auth.snapshot.hp2, 80)

    def test_special_laser_is_strongest(self):                       # item 3
        self.setup_arena(); self.a.special_gauge = 100
        self.tick(ActionControls(special=True))
        for _ in range(300):
            self.tick()
            if SPECIAL in self.tiers(): break
        self.assertEqual(self.tiers(), [SPECIAL])
        self.assertEqual(self.auth.snapshot.hp2, 91)                  # Task 14: Auto-Lock Strike I = 9
        burst = self.arena.fx.bursts[-1]
        self.assertEqual((burst.character_id, burst.source), ('professor_benoit', 'special'))
        self.assertEqual(self.arena.fx.current_shake, STYLES[SPECIAL].shake)
        self.assertEqual(self.arena.fx.hitstop, STYLES[SPECIAL].hitstop)

    def test_no_effect_on_whiff_protection_or_duplicate(self):     # item 4
        self.setup_arena(); self.b.x = self.a.x + 400
        self.tick(ActionControls(punch=True)); self.tick(n=40)
        self.assertEqual(self.tiers(), [])                            # whiff
        self.setup_arena(); self.b.special_gauge = 100; self.b.x = self.a.x + 100
        self.tick(right=ActionControls(special=True))
        self.assertTrue(self.b.protected_casting)
        self.tick(ActionControls(punch=True)); self.tick(n=20)
        self.assertEqual(self.tiers(), [])                            # protected target
        self.assertEqual(self.auth.snapshot.hp2, 100)
        self.setup_arena(); self.b.x = self.a.x + 100
        profile = SKILL_PROFILE
        box = self.b.body
        self.assertTrue(self.arena.strike(0, box, profile, self.b.x, 1, ('dup', 1)))
        self.assertTrue(self.arena.strike(0, box, profile, self.b.x, 1, ('dup', 1)))
        self.assertEqual(self.tiers(), [SKILL])                        # duplicate ID: no second effect

    def test_blocked_hit_uses_block_tier_without_hitstop(self):
        self.setup_arena(); self.b.x = self.a.x + 100
        self.tick(ActionControls(punch=True), ActionControls(S.BLOCK)); self.tick(right=ActionControls(S.BLOCK), n=20)
        self.assertEqual(self.tiers(), [BLOCK])
        self.assertEqual(self.arena.fx.hitstop, 0)

    def test_projectile_and_clone_routes_create_effects(self):
        self.setup_arena((BHU, BEN)); self.b.x = self.a.x + 260
        self.tick(ActionControls(skill=True))
        for _ in range(240):
            self.tick()
            if self.tiers(): break
        self.assertEqual(self.tiers(), [SKILL])                        # textbook word projectile

    def test_shake_resets_and_hitstop_never_stacks(self):          # item 6
        fx = ImpactFeedback()
        for _ in range(5): fx.impact(500, 400, SPECIAL)
        self.assertLessEqual(fx.hitstop, MAX_HITSTOP)
        self.assertEqual(len(fx.bursts), 5)
        self.assertNotEqual(fx.current_shake, 0)
        for _ in range(240): fx.advance(S.STEP)
        self.assertEqual(fx.shake_offset(), (0, 0))
        self.assertEqual((fx.shake, fx.shake_left, fx.hitstop, fx.flash_alpha), (0, 0, 0, 0))
        self.assertEqual(fx.bursts, [])

    def test_knockdown_landing_dust_and_recovery_still_work(self):  # item 7
        self.setup_arena(); self.b.x = self.a.x + 300
        self.tick(ActionControls(skill=True))
        seen = set()
        for _ in range(500):
            self.tick(); seen.add(self.b.reaction)
            if self.arena.fx.dust: break
        self.assertIn('fall', seen)
        self.assertEqual(self.b.reaction, 'down')
        self.assertEqual(len(self.arena.fx.dust), 1)
        self.tick(n=200)
        self.assertEqual(self.b.reaction, '')
        self.assertTrue(self.b.can_act)

    def test_round_clear_removes_presentation_state(self):
        self.setup_arena(); self.arena.fx.impact(1, 2, SPECIAL)
        self.arena.clear_abilities()
        self.assertEqual((self.arena.fx.bursts, self.arena.fx.hitstop, self.arena.fx.shake), ([], 0, 0))


class HitStopTimingTests(unittest.TestCase):                      # item 5
    def test_hitstop_freezes_whole_steps_without_corrupting_timers(self):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = 1; session.flow.update(.01, {'confirm'}); session.start_fight()
        session.authority.advance(3); session.synchronize(); session.block_controls = False
        arena = session.arena; a, b = arena.fighters
        b.x = a.x + 300
        session.computer.decide = lambda *args, **kw: ActionControls()
        session.simulate(S.STEP, S.STEP, ActionControls(skill=True), True, SilentAudio())
        cooldown0 = a.skill_cooldown
        steps = 0
        while not arena.fx.hitstop and steps < 300:
            session.simulate(S.STEP, S.STEP, ActionControls(), True, SilentAudio()); steps += 1
        self.assertGreater(arena.fx.hitstop, 0)
        frozen = (a.x, b.x, b.y, b.reaction_age, a.skill_cooldown, a.attack_id, b.vy)
        held = 0
        while arena.fx.hitstop > 0:
            session.simulate(S.STEP, S.STEP, ActionControls(punch=True), True, SilentAudio()); held += 1
            self.assertEqual((a.x, b.x, b.y, b.reaction_age, a.skill_cooldown, a.attack_id, b.vy), frozen)
        self.assertGreaterEqual(held, 1)
        self.assertLessEqual(held * S.STEP, MAX_HITSTOP + S.STEP)
        # Cooldown elapsed only for simulated (not held) steps.
        self.assertAlmostEqual(cooldown0 - a.skill_cooldown, steps * S.STEP, places=6)
        session.simulate(S.STEP, S.STEP, ActionControls(), True, SilentAudio())
        self.assertNotEqual(b.reaction_age, frozen[3])           # simulation resumed
        self.assertEqual(session.snapshot.hp2, 180)              # damage applied exactly once (200 HP)


if __name__ == '__main__':
    unittest.main()
