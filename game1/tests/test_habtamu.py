"""Task 3: Professor Habtamu (checklist items 1-55)."""
import os
import random
import unittest
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
try:
    import pygame as pg
except ImportError:
    pg = None
from common import settings as S
from common.authority import LocalAuthority
from common.fighter import overlaps
from game1 import flow as F
from game1.actions import ActionControls as A
from game1.app import Session
from game1.benoit import Benoit
from game1.bhutta import Bhutta
from game1.cinematics import profile_for
from game1.combat import deliver_events
from game1.combat_rules import MOVEMENT, Reaction, NORMAL_PROFILES
from game1.habtamu import (Habtamu, HumanShield, SPIKE_RANGE, SPIKE_DURATION, HABTAMU_SKILL_COOLDOWN,
                           MUSCLE_CAST, MUSCLE_SECONDS, DAMAGE_MULTIPLIER, SPEED_MULTIPLIER,
                           JUMP_HEIGHT_MULTIPLIER, SLAM_RADIUS, STUDENTS, scaled, LAUNCH_PROFILE, SPIKE_PROFILE)
from game1.impact_fx import SPECIAL
from game1.menu_input import CONFIRM, MENU_DOWN
from game1.roster import ROSTER, SelectedArena
from game1.training import TrainingArena, TrainingDummy, DUMMY_X

HAB = next(c for c in ROSTER if c.factory is Habtamu)
BEN = next(c for c in ROSTER if c.factory is Benoit)
BHU = next(c for c in ROSTER if c.factory is Bhutta)


class SilentAudio:
    def play(self, name): pass


class Harness(unittest.TestCase):
    def setup_arena(self, pair=(HAB, BEN)):
        self.auth = LocalAuthority(round_timer=False); self.auth.start(); self.auth.advance(3)
        self.arena = SelectedArena(pair); self.arena.synchronize(self.auth.snapshot)
        self.a, self.b = self.arena.fighters

    def tick(self, left=None, right=None, n=1):
        for i in range(n):
            l = left if i == 0 else (A(left.mask) if left else None)
            r = right if i == 0 else (A(right.mask) if right else None)
            hits = self.arena.step(S.STEP, [l or A(), r or A()], self.auth.snapshot)
            deliver_events(self.auth, 'keyboard', [hits] + self.arena.extra_hits)

    def transform(self):
        self.a.special_gauge = 100
        self.tick(A(special=True))
        self.tick(n=int(MUSCLE_CAST / S.STEP) + 2)
        self.assertTrue(self.a.muscular)


class IntegrationTests(Harness):
    def test_roster_select_versus_and_training(self):                   # items 1-3, 51
        self.assertEqual([c.id for c in ROSTER], ['professor_bhutta', 'professor_benoit', 'professor_habtamu', 'professor_bellows', 'professor_fatemeh',
                          'deokho_kim', 'junho'])
        self.assertEqual(HAB.name, 'PROFESSOR HABTAMU')
        flow = F.Flow()
        flow.index = 2
        self.assertEqual(flow.highlighted.id, 'professor_habtamu')
        self.assertEqual(flow.update(.01, {CONFIRM}), 'confirm')
        self.assertIn(flow.cpu.id, ('professor_bhutta', 'professor_benoit', 'professor_bellows', 'professor_fatemeh', 'deokho_kim', 'junho'))
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = 2; session.flow.update(.01, {CONFIRM}); session.start_fight()
        self.assertIsInstance(session.arena.fighters[0], Habtamu)
        session = Session(LocalAuthority(round_timer=False), main_menu=True)
        session.flow.update(.01, {MENU_DOWN}); session.flow.update(.01, {CONFIRM}); session.selection()
        session.flow.index = 2; session.flow.update(.01, {CONFIRM})
        self.assertEqual(session.flow.update(.5, set()), 'training')
        session.start_training()
        self.assertIsInstance(session.arena.fighters[0], Habtamu)
        self.assertIsInstance(session.arena.fighters[1], TrainingDummy)

    def test_same_controls_and_cooldown_convention(self):                # items 18, 54
        # Balance 2026-12-02: spike 6 s, Bhutta's blast 7 s, Benoit's bicycle 5 s.
        self.assertEqual(Habtamu.skill_spec.cooldown, 5.0)
        self.assertEqual((Bhutta.skill_spec.cooldown, Benoit.skill_spec.cooldown), (7.0, 5.0))
        self.assertEqual(Habtamu.special_spec.gauge_cost, 100)
        # Task 12: Habtamu has the shared three-hit combo; no single hit exceeds the shared basics.
        for name, spec in Habtamu.normal_attacks.items():
            self.assertLessEqual(spec.profile.damage, Benoit.normal_attacks['kick'].profile.damage, name)


class NormalAttackTests(Harness):
    def test_punch_and_kick_normal_damage_without_knockdown(self):       # items 5-7
        for command, damage in ((A(punch=True), 6), (A(kick=True), 10)):     # Task 12: lpunch / kick_single
            self.setup_arena(); self.b.x = self.a.x + 100
            self.tick(command); self.tick(n=60)
            self.assertEqual(self.auth.snapshot.hp2, 100 - damage)
            self.assertNotIn(self.b.reaction, ('fall', 'down'))
            self.assertEqual(self.b.y, S.FLOOR)


class SpikeTests(Harness):
    def start_spike(self, gap=110):
        self.setup_arena(); self.b.x = self.a.x + gap
        self.tick(A(skill=True))

    def test_out_of_range_does_nothing(self):                          # items 8, 9
        self.setup_arena(); self.b.x = self.a.x + SPIKE_RANGE + 40
        self.tick(A(skill=True)); self.tick(n=30)
        self.assertFalse(self.a.ability)
        self.assertEqual(self.a.skill_cooldown, 0)
        self.assertEqual(self.auth.snapshot.hp2, 100)
        self.assertEqual(self.b.x, self.a.x + SPIKE_RANGE + 40)          # never pulled in
        self.b.x = self.a.x + 110
        self.tick(A(skill=True))
        self.assertEqual(self.a.ability, 'spike')                         # retry works once close

    def test_full_combo_timeline(self):                                 # items 10-17
        self.start_spike()
        self.assertEqual(self.a.skill_cooldown, HABTAMU_SKILL_COOLDOWN)
        seen = {'fall': False, 'jump': False, 'wall': False, 'down': False}
        hp_log = []
        for _ in range(int(3.0 / S.STEP)):
            self.tick()
            hp_log.append(self.auth.snapshot.hp2)
            if self.b.reaction == 'fall' and self.b.y < S.FLOOR - 120: seen['fall'] = True
            if self.a.ability == 'spike' and self.a.y < S.FLOOR - 120: seen['jump'] = True
            if any(e.kind == 'wall' for e in self.arena.fx.sprite_events): seen['wall'] = True
            if self.b.reaction == 'down': seen['down'] = True
            self.assertGreaterEqual(self.b.x, 48); self.assertLessEqual(self.b.x, S.WIDTH - 48)
        self.assertTrue(all(seen.values()), seen)
        self.assertEqual(sorted(set(hp_log), reverse=True), [100, 90, 76])   # 10 then 14, once each
        self.assertEqual(hp_log[-1], 76)
        self.assertGreater(self.b.x, S.WIDTH - 140)                       # carried to the far wall
        self.assertFalse(self.a.ability); self.assertTrue(self.a.can_act)
        self.assertEqual(self.b.reaction, '')                              # recovered
        self.assertEqual(self.a.y, S.FLOOR)

    def test_spike_toward_left_wall(self):
        self.setup_arena(); self.a.x, self.b.x = 900, 790
        self.tick(A(skill=True)); self.tick(n=int(2.0 / S.STEP))
        self.assertLess(self.b.x, 160)
        self.assertEqual(self.auth.snapshot.hp2, 76)

    def test_protected_or_blocking_opponent(self):                    # items 38-like, 16
        self.setup_arena(); self.b.x = self.a.x + 110; self.b.special_gauge = 100
        self.tick(right=A(special=True))
        self.assertTrue(self.b.protected_casting)
        self.tick(A(skill=True))
        self.assertFalse(self.a.ability)                                   # cannot launch the invincible
        self.assertEqual(self.a.skill_cooldown, 0)
        self.setup_arena(); self.b.x = self.a.x + 110
        self.tick(A(skill=True), A(S.BLOCK)); self.tick(right=A(S.BLOCK), n=200)
        self.assertEqual(self.auth.snapshot.hp2, 98)                       # chip only, no spike
        self.assertFalse(self.a.ability); self.assertEqual(self.b.reaction, '')

    def test_interrupted_combo_cleans_up(self):
        self.start_spike()
        self.tick(n=int(.3 / S.STEP))
        self.a.cancel_ability()                                            # legitimate interruption
        self.tick(n=int(2.5 / S.STEP))
        self.assertFalse(self.a.ability); self.assertEqual(self.a.y, S.FLOOR)
        self.assertEqual(self.b.reaction, ''); self.assertIsNone(self.b.juggle_token)
        self.assertEqual(self.auth.snapshot.hp2, 90)                       # launch only (10)

    def test_cpu_uses_spike_only_in_range(self):
        self.assertEqual(Habtamu.cpu_skill_distance[1], SPIKE_RANGE - 15)


class MuscleTests(Harness):
    def test_cutin_protection_and_fifteen_second_duration(self):    # items 19, 22-24 (Task 12: 15 s)
        self.setup_arena(); self.a.special_gauge = 100
        self.tick(A(special=True))
        cut = self.arena.cinematics.active
        self.assertEqual((cut.profile.display_name, cut.profile.ability_title),
                         ('PROFESSOR HABTAMU', 'MUSCLE TRANSFORMATION'))
        self.assertTrue(self.a.protected_casting)
        for kind in ('punch', 'kick', 'skill', 'special'):
            self.assertFalse(self.a.receive_hit(-1, kind))
        steps = 0
        while self.a.ability:
            self.tick(); steps += 1
            self.assertLess(steps, 1000)
        self.assertAlmostEqual(steps * S.STEP, MUSCLE_CAST, delta=S.STEP * 1.5)
        self.assertFalse(self.a.protected_casting)                         # removed immediately
        self.assertTrue(self.a.hittable)
        self.assertEqual(self.a.muscle_time, MUSCLE_SECONDS)               # timer starts after animation
        self.assertEqual(MUSCLE_SECONDS, 15.0)
        n = 0
        while self.a.muscular:
            self.tick(); n += 1
        self.assertEqual(n, round(MUSCLE_SECONDS / S.STEP))
        self.assertGreater(self.a.deflate, 0)

    def test_multipliers_exact_and_restore(self):                         # items 25-28
        self.setup_arena()
        normal = (self.a.power, self.a.speed_scale, self.a.movement.jump_speed)
        self.assertEqual(normal[:2], (1.0, 1.0))
        self.transform()
        self.assertEqual(self.a.power, DAMAGE_MULTIPLIER); self.assertEqual(DAMAGE_MULTIPLIER, 1.5)
        self.assertEqual(self.a.speed_scale, SPEED_MULTIPLIER); self.assertEqual(SPEED_MULTIPLIER, 1.4)
        apex = lambda v: v * v / (2 * S.GRAVITY)
        self.assertAlmostEqual(apex(self.a.movement.jump_speed) / apex(normal[2]), JUMP_HEIGHT_MULTIPLIER)
        x = self.a.x; self.tick(A(S.RIGHT), n=60)
        self.assertAlmostEqual(self.a.x - x, 60 * S.STEP * S.SPEED * 1.4, places=4)
        self.b.x = self.a.x + 100; self.tick(A(punch=True)); self.tick(n=60)
        self.assertEqual(self.auth.snapshot.hp2, 100 - 9)
        self.a.muscle_time = S.STEP / 2; self.tick()
        self.assertFalse(self.a.muscular)
        self.assertEqual((self.a.power, self.a.speed_scale, self.a.movement.jump_speed), normal)

    def test_jump_height_measured(self):
        heights = []
        for muscle in (False, True):
            self.setup_arena(); self.b.x = 1200
            if muscle: self.transform()
            self.tick(A(jump=True)); top = S.FLOOR
            for _ in range(200):
                self.tick(); top = min(top, self.a.y)
            heights.append(S.FLOOR - top)
        self.assertAlmostEqual(heights[1] / heights[0], 1.2, delta=.03)

    def test_no_repeat_or_stack(self):                                 # item 29
        self.setup_arena(); self.transform()
        self.a.special_gauge = 100; t = self.a.muscle_time
        self.tick(A(special=True))
        self.assertFalse(self.a.ability)
        self.assertEqual(self.a.special_gauge, 100)                         # not consumed
        self.assertLess(self.a.muscle_time, t)                              # not extended
        self.assertEqual(self.a.power, DAMAGE_MULTIPLIER)

    def test_expiry_mid_attack_keeps_latched_damage(self):
        self.setup_arena(); self.transform(); self.b.x = self.a.x + 100
        self.a.muscle_time = 2 * S.STEP
        self.tick(A(punch=True)); self.tick(n=60)
        self.assertFalse(self.a.muscular)
        self.assertEqual(self.auth.snapshot.hp2, 91)
        self.tick(n=10)
        self.assertGreater(self.a.deflate + self.a.deflate_pending, 0)    # deflate after the attack

    def test_enhanced_spike(self):                                     # item 30
        self.setup_arena(); self.transform(); self.b.x = self.a.x + 110
        self.tick(A(skill=True)); self.assertEqual(self.a.skill_cooldown, HABTAMU_SKILL_COOLDOWN)
        tiers = set()
        for _ in range(int(2.5 / S.STEP)):
            self.tick(); tiers.update(b.tier for b in self.arena.fx.bursts)
        self.assertEqual(self.auth.snapshot.hp2, 100 - 15 - 21)
        self.assertIn(SPECIAL, tiers)                                      # muscular visuals kept
        self.assertEqual(SPIKE_PROFILE.damage + LAUNCH_PROFILE.damage, 24)
        self.assertEqual(scaled(SPIKE_PROFILE, DAMAGE_MULTIPLIER).damage, 21)


class GroundSlamTests(Harness):
    def jump_land(self, gap=90):
        self.b.x = self.a.x + gap
        self.tick(A(jump=True))
        for _ in range(200):
            self.tick()
            if self.a.grounded: break
        self.tick(n=2)

    def test_slam_hits_once_with_knockback_and_effects(self):            # items 31-35, 37
        self.setup_arena(); self.transform()
        self.jump_land()
        self.assertEqual(self.auth.snapshot.hp2, 85)
        self.assertEqual(self.b.reaction, 'hit')
        self.assertGreater(self.b.knock_vx, 0)                               # pushed away
        self.assertTrue(any(e.kind == 'slam' for e in self.arena.fx.sprite_events))
        self.assertGreater(self.arena.fx.current_shake, 0)
        self.tick(n=int(1.0 / S.STEP))
        self.assertEqual(self.arena.fx.shake_offset(), (0, 0))
        self.assertEqual(self.auth.snapshot.hp2, 85)                        # no repeat while grounded
        self.assertEqual(self.a.slam_count, 1)

    def test_out_of_range_normal_form_walking_and_invincible(self):   # items 36, 38
        self.setup_arena(); self.transform(); self.jump_land(SLAM_RADIUS + 60)
        self.assertEqual(self.auth.snapshot.hp2, 100)
        self.setup_arena(); self.jump_land(90)
        self.assertEqual((self.auth.snapshot.hp2, self.a.slam_count), (100, 0))   # normal form: no slam
        self.setup_arena(); self.transform(); self.b.x = self.a.x + 90
        self.tick(A(S.RIGHT), n=60); self.tick(A(S.LEFT), n=60)
        self.assertEqual(self.a.slam_count, 0)                                # walking never slams
        self.setup_arena(); self.transform(); self.b.invulnerable = 5
        self.jump_land(90)
        self.assertEqual(self.auth.snapshot.hp2, 100)

    def test_slam_on_training_dummy(self):                            # item 39
        arena = TrainingArena(HAB); h, d = arena.fighters
        h.special_gauge = 100; arena.step(S.STEP, [A(special=True), A()])
        for _ in range(int(MUSCLE_CAST / S.STEP) + 2): arena.step(S.STEP, [A(), A()])
        h.x = d.x - 90
        arena.step(S.STEP, [A(jump=True), A()])
        for _ in range(200): arena.step(S.STEP, [A(), A()])
        self.assertEqual(arena.stats.last_damage, 15)
        self.assertEqual((d.x, d.y), (DUMMY_X, S.FLOOR))


class TrainingSpikeTests(unittest.TestCase):
    def test_spike_against_anchored_dummy(self):
        arena = TrainingArena(HAB); h, d = arena.fighters
        h.x = d.x - 110
        arena.step(S.STEP, [A(skill=True), A()])
        hop = 0
        for _ in range(int(2 / S.STEP)):
            arena.step(S.STEP, [A(), A()]); hop = max(hop, d.hop)
        self.assertEqual(arena.stats.total, 24)                             # launch + spike registered (10 + 14)
        self.assertGreater(hop, .5)                                         # visible launch reaction
        self.assertEqual((d.x, d.y, d.reaction), (DUMMY_X, S.FLOOR, ''))
        self.assertIsNone(d.carry)
        self.assertFalse(h.ability); self.assertEqual(h.y, S.FLOOR)

    def test_full_transformation_in_training(self):
        session = Session(LocalAuthority(round_timer=False), main_menu=True)
        session.flow.update(.01, {MENU_DOWN}); session.flow.update(.01, {CONFIRM}); session.selection()
        session.flow.index = 2; session.flow.update(.01, {CONFIRM}); session.flow.update(.5, set())
        session.start_training(); session.block_controls = False
        h = session.arena.fighters[0]; h.special_gauge = 100
        session.simulate(S.STEP, S.STEP, A(special=True), True, SilentAudio())
        self.assertIsNotNone(session.arena.cinematics.active)
        for _ in range(int(2.6 / S.STEP)):
            session.simulate(S.STEP, S.STEP, A(), True, SilentAudio())
        self.assertTrue(h.muscular)
        self.assertGreater(h.muscle_time, MUSCLE_SECONDS - 1.0)            # cut-in time not counted


class HumanShieldTests(Harness):
    def test_students_behind_and_not_combatants(self):                # items 40, 47
        self.setup_arena()
        self.tick(n=60)
        sh = self.a.shield
        for name in STUDENTS:
            self.assertLess(sh.positions[name], self.a.x)                   # facing right -> behind
        self.assertLess(sh.positions['deokho'], sh.positions['junho'])
        self.assertEqual(len(self.arena.fighters), 2)
        self.b.x = self.a.x - 100                                           # opponent on the student side
        self.assertEqual([c[0] for c in self.arena.candidates(1, (0, 0, S.WIDTH, S.HEIGHT), self.b.x)], ['fighter'])

    def test_random_choice_consistent_per_sequence(self):            # items 41, 45
        counts = {'junho': 0, 'deokho': 0}
        f = Habtamu(400, 1); opp = Benoit(800, -1)
        f.shield = HumanShield(seed=3)
        for _ in range(400):
            chosen = set()
            for _ in range(20):
                f.update(S.STEP, A(S.BLOCK), opp); chosen.add(f.shield.selected)
            self.assertEqual(len(chosen), 1)
            counts[chosen.pop()] += 1
            for _ in range(30): f.update(S.STEP, A(), opp)
            self.assertIsNone(f.shield.selected)
        self.assertGreater(min(counts.values()), 150)                        # ~equal probability

    def test_shield_uses_existing_block_rules(self):                  # items 46, 48
        for muscle in (False, True):
            self.setup_arena(); self.b.x = self.a.x + 100
            if muscle: self.transform()
            self.tick(A(S.BLOCK), n=14)
            self.assertEqual(self.a.shield.phase, 'hold')
            self.tick(A(S.BLOCK), A(punch=True)); self.tick(A(S.BLOCK), n=40)
            self.assertEqual(self.auth.snapshot.hp1, 98)                      # normal chip damage
            self.assertEqual(self.a.reaction, '')
            self.tick(n=40)
            self.assertEqual(self.a.shield.phase, 'idle')
        self.setup_arena(); self.b.x = self.a.x + 100                         # not blocking: normal hit
        self.tick(right=A(punch=True)); reactions = set()
        for _ in range(40):
            self.tick(); reactions.add(self.a.reaction); self.assertFalse(self.a.shield.active)
        self.assertIn('hit', reactions); self.assertEqual(self.auth.snapshot.hp1, 94)   # Benoit left punch (6)


@unittest.skipUnless(pg, 'Pygame is required for rendering tests')
class VisualTests(Harness):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init(); pg.display.set_mode((1280, 720))

    def record(self, v):
        calls = []
        original = v.lib.blit

        def blit(s, name, scale, index, x, y, facing=1, alpha=None):
            calls.append((name, index, x, facing))
            return original(s, name, scale, index, x, y, facing, alpha)
        v.lib.blit = blit
        self.addCleanup(lambda: setattr(v.lib, 'blit', original))
        return calls

    def test_named_pack_loads_at_one_scale_for_bodies_and_students(self):  # Task 12
        from game1.renderer import Renderer
        from game1.habtamu_visuals import HabtamuVisuals, SCALE, BODY, STUDENT_ANIMS, FORMS
        r = Renderer()
        r.set_characters((HAB, BHU))
        v = r.visuals['professor_habtamu']
        self.assertIsInstance(v, HabtamuVisuals)
        self.assertAlmostEqual(SCALE, 162 / 550)
        for form in FORMS:
            for name in BODY:
                frames = v.lib.frames[(f'character/{form}/{name}', round(SCALE, 4))]
                self.assertEqual(len(frames), 5 if name.startswith('attack_') else 4, name)
        for student in ('junho', 'deokho'):
            heights = []
            for name in STUDENT_ANIMS:
                frames = v.lib.frames[(f'students/{student}/{name}', round(SCALE, 4))]
                self.assertEqual(len(frames), 4)
            image, anchor = v.lib.get(f'students/{student}/idle_waiting', SCALE, 0)
            heights.append(anchor[1] - image.get_bounding_rect(min_alpha=128).top)
            self.assertAlmostEqual(heights[0], 162, delta=8)        # playable-character height, not mini
        # the six-frame wall burst is loaded as six frames
        self.assertEqual(len(v.lib.frames[('vfx/volleyball_wall_impact', round(.45, 4))]), 6)

    def test_render_every_state_both_forms_and_facings(self):
        from game1.renderer import Renderer
        r = Renderer(); canvas = pg.Surface((1280, 720))
        self.setup_arena((HAB, BHU)); r.set_characters((HAB, BHU))
        v = r.visuals['professor_habtamu']
        calls = self.record(v)
        snap = self.auth.snapshot
        t = 1.0
        def run(c=None, n=1):
            nonlocal t
            for _ in range(n):
                self.tick(c or A()); t += S.STEP
                r.draw(canvas, self.arena, snap, t, 'keyboard', '', False)
        self.b.x = self.a.x + 100
        run(n=10)
        for i in range(120):
            run(A(punch=True) if i in (0, 20, 44) else None)
        run(n=120); self.b.x = self.a.x + 100; run(n=2)
        run(A(S.DOWN), n=30)
        self.tick(A(S.DOWN), A(punch=True)); run(A(S.DOWN), n=30); run(n=60)
        self.b.x = self.a.x + 110; run(A(skill=True)); run(n=200)
        self.a.special_gauge = 100; self.b.x = self.a.x + 300
        run(A(special=True)); run(n=int(MUSCLE_CAST / S.STEP) + 160)
        self.b.x = self.a.x + 100
        run(A(punch=True)); run(n=50)
        run(A(S.DOWN), n=30); run(n=30)
        run(A(jump=True)); run(n=120)
        self.a.muscle_time = 2 * S.STEP; run(n=80)
        names = {c[0] for c in calls}
        for form in ('normal', 'muscular'):
            for anim in ('idle', 'attack_1_left_punch', 'block_student_grab', 'block_student_hold', 'landing'):
                self.assertIn(f'character/{form}/{anim}', names)
        # Task 17: the guard release is instant (the student snaps back), so block_student_release
        # is no longer drawn; the walk uses students/<name>/return_to_waiting.
        self.assertNotIn('character/normal/block_student_release', names)
        for anim in ('attack_2_right_punch', 'attack_3_kick', 'block_student_impact',
                     'volleyball_startup', 'volleyball_launch', 'volleyball_auto_jump', 'volleyball_spike',
                     'volleyball_landing', 'ultimate_activation', 'transformation_start', 'transformation_growth',
                     'transformation_complete'):
            self.assertIn(f'character/normal/{anim}', names)
        for anim in ('transformation_end', 'return_to_normal'):
            self.assertIn(f'character/muscular/{anim}', names)
        for name in ('melee_impact', 'student_shield_impact', 'volleyball_launch', 'volleyball_spike',
                     'volleyball_wall_impact', 'volleyball_landing', 'transformation_activation',
                     'transformation_growth', 'transformation_completion', 'muscular_aura',
                     'muscular_landing_impact', 'muscular_landing_shockwave', 'muscular_landing_dust',
                     'transformation_expiration', 'transformation_dissipation'):
            self.assertIn('vfx/' + name, names)
        students = {c[0].split('/')[1] for c in calls if c[0].startswith('students/')}
        self.assertTrue(students <= {'junho', 'deokho'})
        for name in ('idle_waiting', 'surprised_grab', 'pitiful_shield_hold'):   # Task 17: no relief pose
            self.assertTrue(any(c[0].endswith(name) for c in calls), name)
        # every body frame renders mirrored too
        for (key, scale) in list(v.lib.frames):
            if key.startswith('character/'):
                for i in range(len(v.lib.frames[(key, scale)])):
                    v.lib.blit(canvas, key, scale, i, 640, S.FLOOR, -1)
        profile = profile_for('professor_habtamu')
        self.assertEqual((profile.theme, profile.portrait), ('muscle', 'assets/habtamu/habtamu_muscle_portrait.png'))
        self.assertEqual(profile.subtitle, '')            # every cut-in subtitle was removed (2026-11-24)

    def test_select_vs_and_training_render(self):
        from game1.renderer import Renderer
        from game1.screens import Screens
        from game1.training_stage import TrainingView
        r = Renderer(); canvas = pg.Surface((1280, 720))
        flow = F.Flow(); screens = Screens(flow.roster, r)
        self.assertGreater(screens.portraits['professor_habtamu', 'select'].get_width(), 500)
        flow.index = 2; screens.draw(canvas, flow, 1)
        flow.update(.01, {CONFIRM}); flow.update(.7, set()); screens.draw(canvas, flow, 1.2)
        view = TrainingView(r); view.set_character(HAB)
        arena = TrainingArena(HAB); fl = F.Flow(); fl.state = F.TRAINING
        arena.fighters[0].x = DUMMY_X - 110
        arena.step(S.STEP, [A(skill=True), A()])
        for _ in range(60):
            arena.step(S.STEP, [A(), A()]); view.draw(canvas, arena, fl, 1, 'keyboard')


class RegressionTests(Harness):
    def test_other_professors_unchanged(self):                        # items 4, 49, 50
        self.setup_arena((BHU, BEN)); self.a.special_gauge = 100
        self.tick(A(special=True)); self.tick(n=int(1.0 / S.STEP))
        # Shadow sequence (2026-11-26): the four clones exist from the spawn; they appear in turn.
        self.assertEqual(len(self.arena.clone_managers[0].clones), 4)
        self.setup_arena((BEN, BHU)); self.a.special_gauge = 100
        self.tick(A(special=True)); self.tick(n=int(2.4 / S.STEP))
        self.assertEqual(self.auth.snapshot.hp2, 80)          # Task 14: Auto-Lock I + II (9 + 11) so far
        self.assertEqual((NORMAL_PROFILES['punch'].damage, NORMAL_PROFILES['kick'].damage), (8, 12))
        self.assertEqual(Benoit.special_spec.protected_until, Benoit.special_spec.duration)

    def test_long_random_play_never_stuck(self):                      # item 55
        for pair in ((HAB, BEN), (HAB, BHU), (BEN, HAB)):
            self.setup_arena(pair)
            rng = random.Random(5)
            protected = reacting = 0
            for i in range(120 * 40):
                if self.auth.snapshot.state != S.FIGHT:
                    self.auth.start(); self.auth.advance(3)
                    self.arena.synchronize(self.auth.snapshot); self.a, self.b = self.arena.fighters
                for f in self.arena.fighters:
                    if i % 900 == 0: f.special_gauge = 100
                mask = rng.choice((0, S.LEFT, S.RIGHT, S.BLOCK))
                ctrl = A(mask, i % 50 == 0, i % 11 == 0, i % 23 == 0, i % 97 == 0, i % 900 == 1)
                opp = A(rng.choice((0, S.LEFT, S.RIGHT)), i % 70 == 0, i % 13 == 0, i % 31 == 0, i % 211 == 0, i % 900 == 2)
                self.tick(ctrl, opp)
                for f in self.arena.fighters:
                    self.assertGreaterEqual(f.x, 48); self.assertLessEqual(f.x, S.WIDTH - 48)
                    self.assertFalse(f.protected_casting and not f.ability)
                protected = protected + 1 if any(f.protected_casting for f in self.arena.fighters) else 0
                reacting = reacting + 1 if any(f.reaction for f in self.arena.fighters) else 0
                self.assertLess(protected, int(3.0 / S.STEP))
                self.assertLess(reacting, int(4.0 / S.STEP))


if __name__ == '__main__':
    unittest.main()
