"""Task 5: Professor Fatemeh (the prompt's "Professor Fatima") - the prompt's 13 test items and more."""
import os
import random
import unittest
from pathlib import Path
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
try:
    import pygame as pg
except ImportError:
    pg = None
from common import settings as S
from common.authority import LocalAuthority
from common.fighter import overlaps
from common.protocol import Snapshot
from game1.actions import ActionControls as A
from game1.app import Session
from game1.benoit import Benoit
from game1.bhutta import Bhutta, CloneManager
from game1.bellows import Bellows
from game1.cinematics import profile_for
from game1.combat import hardware_damage_packets
from game1.combat_rules import NORMAL_ATTACKS, NORMAL_PROFILES
from game1.fatemeh import (Fatemeh, CHARACTER_ID, CircuitOverload, OverloadLift, ThunderArrow, plan_zones,
                           WIRE_ATTACK, BOX_ATTACK, WIRE_RANGE, BOX_RANGE, NORMAL_RANGE, CLOSE_ENTER, CLOSE_EXIT,
                           ARROW_COOLDOWN, ARROW_SPEED, ARROW_PROFILE, ARROW_HEIGHT, ACTIVATION_SECONDS,
                           OVERLOAD_WARNING, PULSE_TIMES, FINAL_TIME, OVERLOAD_END, OVERLOAD_RECOVERY,
                           OVERLOAD_SECONDS, PULSE_PROFILE, FINAL_PROFILE, PILLAR_HEIGHT,
                           FATEMEH_ATTACKS, COMBO, COMBO_ATTACKS, COMBO_WINDOW, ARROW_RELEASE, ARROW_SECONDS, ARROW_FORWARD)
from common.settings import BODY_W
from game1.combat_rules import Reaction
from game1.habtamu import Habtamu
from game1.health import MAX_HP
from game1.menu_input import CONFIRM, MENU_DOWN
from game1.roster import ROSTER, SelectedArena
from game1.training import TrainingDummy, DUMMY_X

FAT = next(c for c in ROSTER if c.factory is Fatemeh)
BEN = next(c for c in ROSTER if c.factory is Benoit)
BHU = next(c for c in ROSTER if c.factory is Bhutta)
HAB = next(c for c in ROSTER if c.factory is Habtamu)
BEL = next(c for c in ROSTER if c.factory is Bellows)
ASSETS = Path(__file__).resolve().parents[1] / 'assets' / 'fatemeh'
HW = {2: 12, 1: 8, 4: 3, 3: 2}


class RecordingAudio:
    def __init__(self):
        self.played = []

    def play(self, name):
        self.played.append(name)


def training_session(player=FAT):
    session = Session(LocalAuthority(round_timer=False), main_menu=True)
    session.flow.update(.01, {MENU_DOWN}); session.flow.update(.01, {CONFIRM}); session.selection()
    session.flow.index = next(i for i, c in enumerate(session.flow.roster) if c is player)
    session.flow.update(.01, {CONFIRM})
    assert session.flow.update(.5, set()) == 'training'
    session.start_training(); session.block_controls = False
    return session


class Harness(unittest.TestCase):
    """A real Session: fixed step, presentation hold and edge discarding; scripted opponent."""

    def setup_fight(self, player=FAT, opponent=BEN, cpu=False):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = next(i for i, c in enumerate(session.flow.roster) if c is player)
        session.flow.update(.01, {'confirm'})
        session.flow.cpu = opponent
        session.start_fight()
        session.authority.advance(3); session.synchronize()
        session.block_controls = False
        self.opponent_control = A()
        if not cpu:
            session.computer.decide = lambda *args, **kw: self.opponent_control
        self.session, self.arena = session, session.arena
        self.a, self.b = self.arena.fighters
        self.audio = RecordingAudio()
        return session

    def frame(self, control=None, n=1):
        for _ in range(n):
            self.session.simulate(S.STEP, S.STEP, control or A(), True, self.audio)

    def hold(self, control, n):
        for _ in range(n):
            self.frame(A(control.mask))

    @property
    def hp1(self):
        return self.session.snapshot.hp1        # shown HP (MAX_HP = 200)

    @property
    def hp2(self):
        return self.session.snapshot.hp2

    def place(self, a_x, b_x):
        self.a.x, self.b.x = a_x, b_x
        self.frame(n=2)

    def wait(self, condition, limit=2000):
        for _ in range(limit):
            if condition():
                return
            self.frame()
        self.fail('condition never became true')

    def objects(self, kind):
        return [e for e in self.arena.ability_objects if isinstance(e, kind) and not e.expired]

    def activate(self, distance=420):
        self.place(400, 400 + distance)
        self.a.special_gauge = 100
        self.frame(A(special=True))
        self.assertEqual(self.a.ability, 'overload')
        return self.objects(CircuitOverload)[0]

    def finish_activation(self):
        self.wait(lambda: self.arena.cinematics.active is None)


class IdentityTests(Harness):
    def test_roster_assets_and_profiles(self):
        self.assertEqual((FAT.id, FAT.name), ('professor_fatemeh', 'PROFESSOR FATEMEH'))
        # Task 11: the named animation pack replaced the old atlases (portrait kept).
        for name in ('fatemeh_portrait.png', 'animation_metadata.json', 'character/idle/frame_000.png',
                     'character/breadboard_block_hold/frame_000.png', 'character/thunder_arrow_release/frame_001.png',
                     'equipment/red_wire/frame_002.png', 'vfx/thunder_arrow_projectile/frame_000.png',
                     'vfx/electric_pillars/frame_000.png', 'vfx/massive_final_shockwave/frame_005.png',
                     'portraits/ultimate_cut_in/frame_000.png'):
            self.assertTrue((ASSETS / name).is_file(), name)
        profile = profile_for(CHARACTER_ID)
        self.assertEqual((profile.ability_title, profile.kind, profile.duration),
                         ('CIRCUIT DOMINATION', 'sequence', ACTIVATION_SECONDS))
        self.assertTrue(profile.freezes_world)
        # Thunder Arrow uses charges since 2026-11-30 (3 charges, one refills every ARROW_COOLDOWN s),
        # not a single skill cooldown.
        from game1.fatemeh import ARROW_MAX_CHARGES
        self.assertEqual((Fatemeh.skill_spec.cooldown, ARROW_MAX_CHARGES, ARROW_COOLDOWN), (0, 3, 2.5))
        self.assertEqual(Fatemeh.special_spec.gauge_cost, 100)

    def test_balance_numbers_match_the_prompt(self):
        punch = NORMAL_ATTACKS['punch']
        self.assertEqual(NORMAL_RANGE, S.BODY_W + punch.reach)
        self.assertAlmostEqual(WIRE_RANGE / NORMAL_RANGE, 1.30, delta=.01)              # +30 % range
        self.assertAlmostEqual(BOX_RANGE / NORMAL_RANGE, .80, delta=.01)                # 80 % range
        self.assertEqual(WIRE_ATTACK.profile.damage, 10)                                 # balance 2026-12-02: 6 -> 10
        self.assertAlmostEqual(BOX_ATTACK.profile.damage / punch.profile.damage, .85, delta=.04)   # 85 %
        self.assertEqual((WIRE_ATTACK.recovery, BOX_ATTACK.recovery), (.22, .15))
        self.assertLess(BOX_ATTACK.startup, WIRE_ATTACK.startup)                         # punches faster
        self.assertLess(BOX_ATTACK.duration, WIRE_ATTACK.duration)
        self.assertLess(WIRE_ATTACK.profile.push_speed, NORMAL_PROFILES['punch'].push_speed)  # little knockback
        self.assertAlmostEqual(OVERLOAD_WARNING, .55)
        self.assertAlmostEqual(OVERLOAD_RECOVERY, .70)
        self.assertGreater(ARROW_SPEED, 520)                                             # faster than code/bikes
        self.assertEqual(PULSE_PROFILE.damage * len(PULSE_TIMES) + FINAL_PROFILE.damage, 32)
        for amount in (6, 7, 2, 18, 4, 20, 8, 32):
            self.assertEqual(sum(HW[p] for p in hardware_damage_packets(amount)), amount)


class BasicAttackTests(Harness):
    def test_1_wire_at_mid_range(self):
        self.setup_fight(); self.place(400, 400 + 165)
        self.frame(A(punch=True))
        self.assertEqual(self.a.attack, 'wire')
        self.frame(n=40)
        self.assertEqual(self.hp2, MAX_HP - WIRE_ATTACK.profile.damage)
        self.assertLess(abs(self.b.x - 565), 20)                         # no excessive knockback

    def test_2_left_punch_at_close_range(self):
        self.setup_fight(); self.place(400, 400 + 90)
        self.frame(A(punch=True))
        self.assertEqual(self.a.attack, 'lpunch')                    # Task 11: combo opener
        self.frame(n=40)
        self.assertEqual(self.hp2, MAX_HP - FATEMEH_ATTACKS['lpunch'].profile.damage)

    def test_ranges_are_measured_by_collision(self):
        reach = lambda name: BODY_W + FATEMEH_ATTACKS[name].reach
        for style, distance, lands in (('wire', WIRE_RANGE - 4, True), ('wire', WIRE_RANGE + 6, False),
                                       ('lpunch', reach('lpunch') - 4, True), ('lpunch', reach('lpunch') + 1, False)):
            with self.subTest(style=style, distance=distance):
                self.setup_fight(); self.place(400, 400 + distance)
                self.a.close_mode = style == 'lpunch'
                self.frame(A(punch=True))
                self.assertEqual(self.a.attack, style)
                self.frame(n=50)
                self.assertEqual(self.hp2 < MAX_HP, lands)

    def test_hysteresis_band_prevents_flicker(self):
        self.setup_fight()
        self.place(400, 400 + (CLOSE_ENTER + CLOSE_EXIT) / 2)     # inside the band
        self.assertFalse(self.a.close_mode)                         # came from far: still wire
        self.place(400, 400 + CLOSE_ENTER - 4)
        self.assertTrue(self.a.close_mode)
        self.place(400, 400 + (CLOSE_ENTER + CLOSE_EXIT) / 2)
        self.assertTrue(self.a.close_mode)                          # came from close: still boxing
        self.place(400, 400 + CLOSE_EXIT + 4)
        self.assertFalse(self.a.close_mode)

    def test_wire_recovery_cannot_be_cancelled_into_boxing(self):
        self.setup_fight(); self.place(400, 600)
        self.frame(A(punch=True))
        self.assertEqual(self.a.attack, 'wire')
        self.b.x = 470                                              # opponent rushes in
        started = self.a.attack_id
        for _ in range(int(WIRE_ATTACK.duration / S.STEP) // 2 - 2):     # two steps per pass
            self.frame(A(punch=True)); self.frame()                 # mashing
            if not self.a.attack:
                break
            self.assertEqual((self.a.attack, self.a.attack_id), ('wire', started))
        self.wait(lambda: not self.a.attack)
        self.frame(A(punch=True))
        self.assertEqual(self.a.attack, 'lpunch')                    # the next attack switches

    def test_3_missed_wire_leaves_fatemeh_open_to_a_counter(self):
        self.setup_fight(); self.place(400, 400 + WIRE_RANGE + 40)
        self.frame(A(punch=True))
        self.wait(lambda: self.a.age > WIRE_ATTACK.startup + WIRE_ATTACK.active)
        self.assertEqual(self.a.attack, 'wire')                     # in recovery, no hit
        self.assertEqual(self.hp2, MAX_HP)
        recovery_left = WIRE_ATTACK.duration - self.a.age
        self.assertGreater(recovery_left, .2)
        self.b.x = self.a.x + 120                                   # opponent closes in
        self.opponent_control = A(punch=True)
        self.frame(); self.opponent_control = A()
        self.frame(n=20)
        self.assertLess(self.hp1, MAX_HP)                               # punished during recovery

    def test_3_wire_spam_cannot_stop_an_approaching_opponent(self):
        self.setup_fight(); self.place(300, 300 + 175)
        reached = None
        for i in range(600):
            self.opponent_control = A(S.LEFT)
            self.frame(A(punch=True) if i % 2 == 0 else A())
            if abs(self.b.x - self.a.x) <= BOX_RANGE:
                reached = i * S.STEP
                break
            if self.b.reaction == 'hit':
                self.assertLessEqual(self.b.reaction_duration, WIRE_ATTACK.recovery)
        self.assertIsNotNone(reached)
        self.assertLess(reached, 2.0)


class ThunderArrowTests(Harness):
    def fire(self, a_x, b_x):
        self.place(a_x, b_x)
        self.frame(A(skill=True))
        self.assertEqual(self.a.ability, 'arrow')
        self.wait(lambda: self.objects(ThunderArrow))
        return self.objects(ThunderArrow)[0]

    def test_4_fires_horizontally_in_both_directions(self):
        for a_x, b_x, d in ((300, 900, 1), (980, 300, -1)):
            with self.subTest(direction=d):
                self.setup_fight()
                arrow = self.fire(a_x, b_x)
                self.assertEqual(arrow.direction, d)
                self.assertEqual(arrow.y, S.FLOOR - ARROW_HEIGHT)
                x0 = arrow.x; self.frame()
                self.assertAlmostEqual(arrow.x - x0, d * ARROW_SPEED * S.STEP, places=3)
                self.assertEqual(len(self.objects(ThunderArrow)), 1)
                self.wait(lambda: not self.objects(ThunderArrow))
                self.assertEqual(self.hp2, MAX_HP - ARROW_PROFILE.damage)
                self.assertEqual(self.b.reaction in ('fall', 'down', 'getup'), True)
                self.assertTrue(any(e.kind == 'shock' for e in self.arena.fx.sprite_events))
                self.assertLess(self.a.arrow_charges, 3)                       # a charge was spent (2026-11-30)

    def test_5_dodged_by_jumping_and_does_not_track(self):
        self.setup_fight()
        arrow = self.fire(300, 900)
        y = arrow.y
        jumped = False
        for _ in range(240):
            if not jumped and abs(arrow.x - self.b.x) < 240:
                self.opponent_control = A(jump=True); jumped = True
            else:
                self.opponent_control = A()
            self.frame()
            if arrow.expired:
                break
            self.assertEqual(arrow.y, y)                                    # never tracks
        self.assertTrue(jumped)
        self.assertEqual(self.hp2, MAX_HP)

    def test_5_dodged_by_moving_out_of_the_line(self):
        self.setup_fight()
        self.fire(1000, 640)                                               # fires left
        arrow = self.objects(ThunderArrow)[0]
        self.b.x = 1150                                                     # behind Fatemeh now
        self.wait(lambda: arrow.expired)
        self.assertEqual(self.hp2, MAX_HP)

    def test_blocked_arrow_is_chip_and_passes_through_clones(self):
        self.setup_fight()
        self.opponent_control = A(S.BLOCK)
        self.fire(300, 800)
        self.wait(lambda: not self.objects(ThunderArrow))
        self.assertEqual(self.hp2, MAX_HP - ARROW_PROFILE.chip)
        self.setup_fight(opponent=BHU)
        self.b.facing = -1
        manager = CloneManager(1, 5, self.b)              # echoes in front of Bhutta follow him
        self.arena.clone_managers[1] = manager
        self.fire(300, 900)
        self.wait(lambda: not self.objects(ThunderArrow))
        self.assertEqual(sum(c.hits for c in manager.clones), 0)      # Task 17: invulnerable echoes
        self.assertEqual(self.hp2, MAX_HP - ARROW_PROFILE.damage)    # the arrow reaches Bhutta


class BreadboardTests(Harness):
    def test_6_block_uses_the_shared_guard_rules(self):
        results = {}
        for player in (FAT, BEN):
            self.setup_fight(player=player)
            self.place(400, 490)
            for i in range(30):
                self.opponent_control = A(punch=True) if i == 4 else A()
                self.frame(A(S.BLOCK))
            results[player.id] = (self.hp1, self.a.reaction)
        self.assertEqual(results['professor_fatemeh'], results['professor_benoit'])
        self.assertEqual(results['professor_fatemeh'][0], MAX_HP - NORMAL_PROFILES['punch'].chip)


class OverloadTests(Harness):
    def test_7_only_with_a_full_gauge_and_never_twice(self):
        self.setup_fight(); self.place(400, 800)
        self.a.special_gauge = 99
        self.frame(A(special=True)); self.frame()
        self.assertEqual((self.a.ability, self.a.special_gauge), ('', 99))
        self.assertIsNone(self.arena.cinematics.active)
        self.a.special_gauge = 100
        self.frame(A(special=True))
        self.assertEqual((self.a.ability, self.a.special_gauge), ('overload', 0))
        self.finish_activation()
        self.a.special_gauge = 100
        self.frame(); self.frame(A(special=True))
        self.assertEqual(len(self.objects(CircuitOverload)), 1)               # no overlapping ultimate
        self.assertEqual(self.a.special_gauge, 100)

    def test_8_activation_freezes_and_cannot_be_interrupted(self):
        self.setup_fight()
        self.place(400, 520)
        self.a.special_gauge = 100
        self.frame(A(special=True))
        cut = self.arena.cinematics.active
        self.assertIsNotNone(cut)
        self.assertTrue(self.arena.cinematics.freezes_world)
        before = (self.b.x, self.b.y, self.a.ability_age, self.b.anim_time)
        held = 0
        self.opponent_control = A(S.RIGHT, punch=True, kick=True)
        while self.arena.cinematics.active is not None:
            self.frame(A(punch=True, kick=True, skill=True)); held += 1
            self.assertEqual((self.b.x, self.b.y, self.a.ability_age, self.b.anim_time), before)
            self.assertTrue(self.a.protected_casting)
            self.assertLess(held, 400)
        self.assertAlmostEqual(held * S.STEP, ACTIVATION_SECONDS, delta=2 * S.STEP)
        self.assertEqual(self.a.ability, 'overload')
        self.assertFalse(self.session.pending.punch or self.session.pending.skill)
        # An opponent attack during the warning does not cancel the ultimate.
        self.opponent_control = A(punch=True)
        self.b.x = self.a.x + 100
        self.frame(); self.opponent_control = A(); self.frame(n=20)
        self.assertEqual(self.a.ability, 'overload')
        self.assertEqual(self.hp1, MAX_HP)
        cues = [s for s in self.audio.played if s in ('circuit_form', 'zap', 'wire_plug')]
        self.assertEqual(cues[:5], ['circuit_form', 'zap', 'wire_plug', 'zap', 'circuit_form'])

    def test_9_opponent_moves_during_the_dodge_window(self):
        self.setup_fight()
        overload = self.activate(420)
        self.finish_activation()
        x0 = self.b.x
        self.opponent_control = A(S.LEFT)
        self.frame(n=int(.3 / S.STEP))
        self.assertTrue(overload.warning)
        self.assertLess(self.b.x, x0 - 80)

    def test_10_caught_opponent_takes_multi_hits_lift_and_launch(self):
        self.setup_fight()
        overload = self.activate(420)
        self.finish_activation()
        self.wait(lambda: overload.time >= PULSE_TIMES[0] + S.STEP)
        self.assertIsInstance(self.b.carry, OverloadLift)
        self.wait(lambda: overload.time >= FINAL_TIME - .05)
        self.assertLess(self.b.y, S.FLOOR - 100)                               # lifted
        x_before = self.b.x
        self.wait(lambda: self.b.reaction == 'down')
        self.assertGreater(abs(self.b.x - x_before), 60)                      # launched backward
        self.assertGreater((self.b.x - x_before) * (1 if self.b.x > self.a.x else -1), 0)
        self.assertEqual([r for _, r in overload.results], ['hit'] * 4)
        self.assertEqual(self.hp2, MAX_HP - 32)

    def test_11_moving_never_dodges_it(self):
        """2026-12-03: walking toward Fatemeh used to dodge the whole ultimate."""
        moves = {'toward': A(S.LEFT), 'away': A(S.RIGHT), 'jump over': A(S.LEFT, jump=True), 'guard': A(S.DOWN)}
        for distance in (70, 130, 220, 420, 700):
            for name, control in moves.items():
                with self.subTest(distance=distance, move=name):
                    self.setup_fight()
                    self.activate(distance)
                    self.finish_activation()
                    self.opponent_control = control
                    self.wait(lambda: not self.a.ability)
                    self.assertEqual(self.hp2, MAX_HP - 32)

    def test_11_a_protected_skill_is_no_dodge(self):
        self.setup_fight()                                   # Benoit's bicycle: cannot be hit while riding
        self.activate(420)
        self.finish_activation()
        self.opponent_control = A(skill=True)
        self.frame(n=5); self.opponent_control = A()
        self.assertEqual(self.b.ability, 'bicycle')
        self.wait(lambda: not self.a.ability)
        self.assertEqual(self.hp2, MAX_HP - 32)

    def test_11_hits_an_opponent_who_was_just_knocked_down(self):
        knockdown = COMBO_ATTACKS['kick_finisher'].profile
        for wait in (0, .2, .5, .7, .9):
            with self.subTest(seconds_after_the_knockdown=wait):
                self.setup_fight()
                self.place(400, 520)
                self.b.receive_hit(1, profile=knockdown)
                self.frame(n=1 + int(wait / S.STEP))
                self.a.special_gauge = 100
                self.frame(A(special=True))
                self.wait(lambda: not self.a.ability)
                self.assertEqual(self.hp2, MAX_HP - 32)
                self.wait(lambda: not self.b.reaction)
                self.assertTrue(self.b.grounded)

    def test_11_a_timed_press_before_every_hit_stops_it(self):
        self.setup_fight()
        overload = self.activate(420)
        self.finish_activation()
        for at in (*PULSE_TIMES, FINAL_TIME):
            self.wait(lambda: overload.time >= at - .05)
            self.opponent_control = A(S.DOWN)                # a real press, released before the next one
            self.wait(lambda: overload.time >= at + .02)
            self.opponent_control = A()
        self.wait(lambda: self.a.ability_age > OVERLOAD_END + .05)
        self.assertEqual(self.hp2, MAX_HP)
        self.assertFalse(self.a.protected_casting)
        self.b.x = self.a.x + 100
        self.opponent_control = A(punch=True)
        self.frame(); self.opponent_control = A(); self.frame(n=20)
        self.assertLess(self.hp1, MAX_HP)                    # and then she is open to a counterattack

    def test_blocking_takes_chip_without_the_lift(self):
        # 2026-12-02 parry system: only timed presses stop it - parrying every hit: no damage, no lift.
        self.setup_fight()
        self.activate(420)
        self.finish_activation()
        self.opponent_control = A()
        for _ in range(2000):
            if not self.a.ability:
                break
            self.b.guard_press_age = 0.0
            self.frame()
        self.assertIsNone(self.b.carry)
        self.assertEqual(self.hp2, MAX_HP)

    def test_12_finishes_without_frozen_or_invincible_states(self):
        for flip in (False, True):
            with self.subTest(flip=flip):
                self.setup_fight()
                if flip:
                    self.place(900, 480)
                    self.a.special_gauge = 100
                    self.frame(A(special=True))
                else:
                    self.activate(420)
                self.wait(lambda: not self.a.ability)
                self.wait(lambda: not self.b.reaction)
                self.frame(n=40)
                self.assertTrue(self.a.hittable)
                self.assertFalse(self.a.protected_casting or self.a.body_anchored)
                self.assertTrue(self.b.hittable)
                self.assertIsNone(self.b.carry)
                self.assertTrue(self.b.grounded)
                self.assertFalse(self.objects(CircuitOverload))
                self.assertFalse(self.arena.loops)
                self.assertIsNone(self.arena.cinematics.active)
                self.assertFalse(self.arena.presentation_paused)
                x = self.a.x
                self.frame(A(S.RIGHT), 10)
                self.assertNotEqual(self.a.x, x)                               # Fatemeh moves again

    def test_cleanup_on_round_end_and_ko_in_every_phase(self):
        for phase in ('activation', 'warning', 'pulses', 'final'):
            for path in ('round', 'ko'):
                with self.subTest(phase=phase, path=path):
                    self.setup_fight()
                    overload = self.activate(420)
                    if phase != 'activation':
                        self.finish_activation()
                        target = {'warning': .2, 'pulses': .75, 'final': FINAL_TIME + .05}[phase]
                        self.wait(lambda: overload.time >= target)
                    if path == 'round':
                        self.session.authority.finish_round(); self.session.synchronize()
                    else:
                        self.a.alive = False; self.a.cancel_ability()
                        self.finish_activation()                        # a frozen sequence still ends
                        self.frame(n=20)
                    self.assertFalse(self.objects(CircuitOverload))
                    self.assertNotIsInstance(self.b.carry, OverloadLift)
                    if path == 'round':
                        self.assertIsNone(self.arena.cinematics.active)
                        self.assertEqual(self.a.ability, '')
                    self.frame(n=150)
                    self.assertTrue(self.b.grounded or self.session.authority.snapshot.state != S.FIGHT)
                    self.assertFalse(self.arena.loops)

    def test_training_dummy_stays_anchored(self):
        session = training_session()
        arena = session.arena; p, dummy = arena.fighters
        audio = RecordingAudio()
        frame = lambda c=None, n=1: [session.simulate(S.STEP, S.STEP, c or A(), True, audio) for _ in range(n)]
        p.x = dummy.x - 400
        frame(n=2)
        p.special_gauge = 100
        frame(A(special=True))
        self.assertEqual(p.ability, 'overload')
        for _ in range(int((ACTIVATION_SECONDS + OVERLOAD_SECONDS) / S.STEP) + 30):
            frame()
            self.assertEqual(dummy.x, DUMMY_X)
            self.assertIsNone(dummy.carry)
        self.assertEqual(arena.stats.total, 32)
        self.assertEqual(session.authority.snapshot.hp2, 100)                 # never delivered


class ZoneDesignTests(unittest.TestCase):
    def test_no_spot_on_the_stage_is_safe(self):
        for fx in range(48, S.WIDTH - 47, 4):
            _, zones = plan_zones(fx, 600)
            self.assertTrue(all(0 <= x0 < x1 <= S.WIDTH for x0, x1 in zones))
            for x in range(48, S.WIDTH - 47, 4):
                self.assertTrue(any(x0 < x + 30 and x - 30 < x1 for x0, x1 in zones), (fx, x, zones))

    def test_layout_is_deterministic_and_fixed(self):
        self.assertEqual(plan_zones(400, 820), plan_zones(400, 820))
        self.assertEqual(plan_zones(400, 820)[1], plan_zones(400, 500)[1])       # does not follow the opponent


class IntegrationTests(Harness):
    def test_works_as_player_two_cpu(self):
        self.setup_fight(player=BEN, opponent=FAT, cpu=True)
        self.assertIsInstance(self.b, Fatemeh)
        used = set()
        for i in range(3000):
            if i == 300:
                self.a.x, self.b.x = 300, 800              # the shared CPU casts specials beyond 140 px
            if i >= 300 and 'overload' not in used:
                self.b.special_gauge = 100                 # full gauge: the CPU should cast it
            self.frame()
            if self.b.ability:
                used.add(self.b.ability)
            if self.b.attack:
                used.add(self.b.attack)
            if self.session.authority.snapshot.state != S.FIGHT:
                break
        self.assertIn('overload', used)
        self.assertTrue(used & {'arrow', 'wire', 'box', 'kick'})

    def test_13_other_professors_and_modes_still_work(self):
        for opponent in (BEN, BHU, HAB, BEL):
            with self.subTest(opponent=opponent.id):
                self.setup_fight(opponent=opponent, cpu=True)
                rng = random.Random(55)
                for i in range(2000):
                    c = rng.random()
                    control = (A(skill=True) if c < .03 else A(special=True) if c < .05 else
                               A(punch=True) if c < .2 else A(kick=True) if c < .25 else
                               A(S.RIGHT) if c < .4 else A(S.LEFT) if c < .55 else A(S.BLOCK) if c < .6 else A())
                    if c < .05:
                        self.a.special_gauge = 100
                    self.frame(control)
                    if self.session.authority.snapshot.state != S.FIGHT:
                        break
                    for f in self.arena.fighters:
                        self.assertTrue(48 <= f.x <= S.WIDTH - 48)
                        self.assertLessEqual(f.y, S.FLOOR)
                self.assertLessEqual(len(self.arena.ability_objects), 12)

    def test_select_and_training(self):
        session = training_session()
        self.assertIsInstance(session.arena.fighters[0], Fatemeh)
        self.assertIsInstance(session.arena.fighters[1], TrainingDummy)



# ---- Task 11: combo, distance selection, instant Thunder Arrow, breadboard on DOWN ---------------
class ComboTests(Harness):
    FAST = {0: A(punch=True), 20: A(punch=True), 44: A(punch=True)}

    def chain(self, presses, n=200, attacker=None):
        attacker = attacker or self.a
        target = self.b if attacker is self.a else self.a
        names, reactions = [], set()
        for i in range(n):
            if attacker is self.a:
                self.frame(presses.get(i, A()))
            else:
                self.opponent_control = presses.get(i, A()); self.frame()
            reactions.add(target.reaction)
            if attacker.attack and (not names or names[-1][0] != attacker.attack_id):
                names.append((attacker.attack_id, attacker.attack))
        return [name for _, name in names], reactions

    def test_specs_follow_the_animation_contact_frame(self):
        self.assertEqual(COMBO, ('lpunch', 'rpunch', 'kick_finisher'))
        self.assertEqual(COMBO_WINDOW, .5)
        for name in ('lpunch', 'rpunch', 'kick_single'):
            self.assertEqual(FATEMEH_ATTACKS[name].profile.reaction, Reaction.HIT)
            self.assertEqual(FATEMEH_ATTACKS[name].frames[1], 3)            # contact frame 003
        self.assertEqual(FATEMEH_ATTACKS['kick_finisher'].profile.reaction, Reaction.KNOCKDOWN)
        self.assertEqual(FATEMEH_ATTACKS['wire'], WIRE_ATTACK)              # wire unchanged

    def test_full_combo_at_close_range_both_directions(self):
        for a_x, b_x in ((560, 640), (720, 640)):
            with self.subTest(facing=1 if b_x > a_x else -1):
                self.setup_fight(); self.place(a_x, b_x)
                facing, bx = self.a.facing, self.b.x
                names, reactions = self.chain(self.FAST)
                self.assertEqual(names, list(COMBO))
                self.assertEqual(MAX_HP - self.hp2, sum(FATEMEH_ATTACKS[n].profile.damage for n in COMBO))
                self.assertIn('fall', reactions); self.assertIn('down', reactions)
                self.assertGreater((self.b.x - bx) * facing, 40)
                self.assertEqual(self.a.combo_completed, 1)

    def test_single_hits_never_knock_down(self):
        for presses in ({0: A(punch=True)}, {0: A(kick=True)}, {0: A(punch=True), 20: A(punch=True)}):
            with self.subTest(presses=sorted(presses)):
                self.setup_fight(); self.place(560, 640)
                _, reactions = self.chain(presses, 120)
                self.assertFalse(reactions & {'fall', 'down'})

    def test_miss_block_window_and_interruption_reset(self):
        self.setup_fight(); self.place(560, 640)
        late = int((FATEMEH_ATTACKS['lpunch'].startup + COMBO_WINDOW) / S.STEP) + 12
        names, _ = self.chain({0: A(punch=True), late: A(punch=True)}, late + 40)
        self.assertEqual(names, ['lpunch', 'lpunch'])                       # window expired
        self.setup_fight(); self.place(560, 640)
        self.opponent_control = A(S.DOWN); self.frame(n=3)
        names, _ = self.chain({0: A(punch=True), 50: A(punch=True), 100: A(punch=True)}, 150)
        self.assertEqual(names, ['lpunch'] * 3)                             # blocked: never chains
        self.setup_fight(); self.place(560, 640)
        self.chain({0: A(punch=True)}, 18)
        self.assertEqual(self.a.combo_stage, 1)
        self.a.receive_hit(1, 'punch'); self.frame()
        self.assertEqual(self.a.combo_stage, 0)                             # interrupted

    def test_wire_never_counts_as_a_combo_hit_and_range_cannot_corrupt_a_combo(self):
        self.setup_fight(); self.place(400, 400 + 165)
        names, _ = self.chain({0: A(punch=True), 90: A(punch=True)}, 150)
        self.assertEqual(names, ['wire', 'wire'])
        self.assertEqual(self.a.combo_stage, 0)
        self.setup_fight(); self.place(560, 640)
        self.chain({0: A(punch=True)}, 18)
        self.assertEqual(self.a.combo_stage, 1)
        self.b.x = self.a.x + 150                    # pushed out of close range mid-combo
        while self.a.attack:
            self.frame()
        self.frame()
        self.assertFalse(self.a.close_mode)          # idle again: the range mode says "wire" ...
        self.assertGreater(self.a.combo_timer, 0)
        names, _ = self.chain({0: A(punch=True)}, 30)
        self.assertEqual(names[-1], 'rpunch')        # ... but the combo in progress continues

    def test_combo_as_cpu_side_player_two(self):
        self.setup_fight(player=BEN, opponent=FAT); self.place(560, 640)
        names, reactions = self.chain(self.FAST, attacker=self.b)
        self.assertEqual(names, list(COMBO))
        self.assertIn('down', reactions)

    def test_round_reset_clears_combo(self):
        self.setup_fight(); self.place(560, 640)
        self.chain({0: A(punch=True)}, 18)
        self.a.clear_round_effects()
        self.assertEqual((self.a.combo_stage, self.a.combo_timer, self.a.combo_buffer), (0, 0.0, False))


class InstantArrowTests(Harness):
    def test_animation_starts_on_the_press_and_the_arrow_leaves_on_the_release_frame(self):
        self.setup_fight(); self.place(300, 900)
        self.frame(A(skill=True))
        self.assertEqual(self.a.ability, 'arrow')                           # accepted immediately
        self.assertEqual(self.a.arrow_charges, 2)                            # a charge spent on the press
        self.assertEqual(self.objects(ThunderArrow), [])                     # still drawing the bow
        steps = 1
        while not self.objects(ThunderArrow):
            self.frame(); steps += 1
            self.assertLess(steps, 60)
        self.assertAlmostEqual((steps - 1) * S.STEP, ARROW_RELEASE, delta=S.STEP * 1.5)
        arrow = self.objects(ThunderArrow)[0]
        self.assertAlmostEqual(arrow.x, 300 + ARROW_FORWARD + ARROW_SPEED * S.STEP, delta=ARROW_SPEED * S.STEP * 1.5)
        self.assertLessEqual(ARROW_SECONDS, .3)                              # no longer lock than before
        self.wait(lambda: not self.a.ability)
        self.assertEqual(len([e for e in self.arena.ability_objects if isinstance(e, ThunderArrow)]) <= 1, True)
        self.frame(A(skill=True)); self.frame()
        # Charges (2026-11-30): a stored charge fires again at once; spam stops when they run out.
        self.assertEqual((self.a.ability, self.a.arrow_charges), ('arrow', 1))

    def test_interrupted_draw_refunds_and_fires_nothing(self):
        self.setup_fight(); self.place(400, 480)
        self.frame(A(skill=True))
        self.a.receive_hit(-1, 'punch')                                     # hit during the draw
        self.frame(n=60)
        self.assertEqual(self.objects(ThunderArrow), [])
        self.assertEqual(self.a.skill_cooldown, 0.0)

    def test_cannot_punch_while_releasing(self):
        self.setup_fight(); self.place(300, 900)
        self.frame(A(skill=True))
        for _ in range(int(ARROW_SECONDS / S.STEP / 2) - 2):
            self.frame(A(punch=True)); self.frame()
            self.assertEqual(self.a.attack, '')
            self.assertEqual(self.a.ability, 'arrow')


class BreadboardDownTests(Harness):
    def test_keyboard_or_joystick_down_blocks_and_release_ends_it(self):
        self.setup_fight(); self.place(400, 490)
        for i in range(30):
            self.opponent_control = A(punch=True) if i == 4 else A()
            self.frame(A(S.DOWN))
            if i > 2:
                self.assertTrue(self.a.blocking or self.a.guard_stun > 0)
        self.assertEqual(self.hp1, MAX_HP - NORMAL_PROFILES['punch'].chip)
        self.frame(n=3)
        self.assertFalse(self.a.blocking)                                    # released: guard ends
        self.frame(n=40)                                                     # opponent recovers
        hp = self.hp1
        self.opponent_control = A(punch=True); self.frame(); self.opponent_control = A(); self.frame(n=40)
        self.assertEqual(hp - self.hp1, Benoit.normal_attacks['lpunch'].profile.damage)   # no lingering protection


@unittest.skipIf(pg is None, 'pygame unavailable')
class VisualTests(Harness):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init(); pg.display.set_mode((S.WIDTH, S.HEIGHT))
        from game1.renderer import Renderer
        from game1.training_stage import TrainingView
        cls.renderer = Renderer(); cls.view = TrainingView(cls.renderer)
        cls.canvas = pg.Surface((S.WIDTH, S.HEIGHT))

    def setUp(self):
        self.renderer._freeze_offset, self.renderer._frozen_at = 0.0, None

    def draw(self, t=1.0):
        self.renderer.draw(self.canvas, self.arena, self.session.authority.snapshot, t, 'keyboard', '', False)

    def record(self, v):
        calls = []
        original = v.lib.blit

        def blit(s, name, sx, index, x, y, facing=1, alpha=None, sy=None):
            calls.append((name, index, x, facing))
            return original(s, name, sx, index, x, y, facing, alpha, sy)
        v.lib.blit = blit
        self.addCleanup(lambda: setattr(v.lib, 'blit', original))
        baked = v.lib.blit_baked            # Task 17: constant-alpha layers use baked frames

        def blit_baked(s, name, sx, index, x, y, facing=1, alpha=255, sy=None):
            calls.append((name, index, x, facing))
            return baked(s, name, sx, index, x, y, facing, alpha, sy)
        v.lib.blit_baked = blit_baked
        self.addCleanup(lambda: setattr(v.lib, 'blit_baked', baked))
        return calls

    def run_draw(self, control=None, n=1):
        for _ in range(n):
            self.frame(control)
            self.t = getattr(self, 't', 10.0) + S.STEP
            self.draw(self.t)

    def test_named_animations_load_at_one_scale_with_alpha(self):
        from game1.fatemeh_visuals import CHARACTER, SCALE
        self.renderer.set_characters((FAT, BEN))
        v = self.renderer.visuals[CHARACTER_ID]
        self.assertAlmostEqual(SCALE, 162 / 550)
        for name in CHARACTER:                              # all 39 supplied body animations used
            frames, anchor = v.lib.frames[('character/' + name, round(SCALE, 4), round(SCALE, 4))]
            self.assertEqual({f.get_size() for f in frames}, {(round(896 * SCALE), round(768 * SCALE))}, name)
            self.assertEqual(anchor, (384 * SCALE, 720 * SCALE))
            for f in frames:
                self.assertEqual(f.get_at((0, 0)).a, 0)       # transparent canvas: no boxes
        self.assertEqual(len(CHARACTER), 39)
        image, anchor = v.lib.get('character/idle', SCALE, 0, -1)
        self.assertAlmostEqual(anchor[0], image.get_width() - 384 * SCALE)
        # the old atlases (baked sparks / second prop atlas) are gone
        self.assertFalse(any((ASSETS / n).exists() for n in ('fatemeh_wire_2x3.png', 'fatemeh_fx_4x4.png',
                                                             'fatemeh_breadboard_2x2.png')))

    def test_ordinary_attacks_and_block_show_no_electrical_effects(self):
        self.setup_fight()
        self.renderer.set_characters((FAT, BEN))
        v = self.renderer.visuals[CHARACTER_ID]
        calls = self.record(v)
        self.place(560, 640)
        for i in range(120):                                     # full combo
            self.run_draw(A(punch=True) if i in (0, 20, 44) else None)
        self.frame(n=100); self.place(400, 565)
        self.run_draw(A(punch=True)); self.run_draw(n=60)        # wire
        self.place(400, 490)
        for i in range(40):                                      # breadboard block
            self.opponent_control = A(punch=True) if i == 20 else A()
            self.run_draw(A(S.DOWN))
        self.opponent_control = A()
        self.run_draw(n=30)
        names = {c[0] for c in calls}
        for need in ('character/attack_1_left_punch', 'character/attack_2_right_punch', 'character/attack_3_kick',
                     'character/red_wire_startup', 'character/red_wire_attack', 'character/red_wire_retraction',
                     'equipment/red_wire', 'vfx/melee_physical_impact', 'vfx/red_wire_physical_impact',
                     'character/breadboard_block_activation', 'character/breadboard_block_hold',
                     'character/breadboard_block_impact', 'character/breadboard_block_recovery',
                     'vfx/breadboard_physical_impact'):
            self.assertIn(need, names)
        electrical = {n for n in names if n.startswith('vfx/') and ('thunder' in n or 'circuit' in n
                      or 'electric' in n or 'pillar' in n or 'shock' in n or 'node' in n)}
        self.assertEqual(electrical, set())
        self.assertFalse(any(n.startswith('equipment/breadboard') or n.startswith('equipment/electric_bow')
                             for n in names))                    # embedded props never drawn twice

    def test_wire_stays_on_the_hand_both_directions_and_is_put_away(self):
        for a_x, b_x in ((400, 565), (800, 635)):
            with self.subTest(facing=1 if b_x > a_x else -1):
                self.setup_fight()
                self.renderer.set_characters((FAT, BEN))
                v = self.renderer.visuals[CHARACTER_ID]
                calls = self.record(v)
                self.place(a_x, b_x)
                self.run_draw(A(punch=True))
                while self.a.attack:
                    name, index = v.choose(self.a, MAX_HP, self.t)
                    frame = v.lib.meta['character/' + name]['frames'][index]
                    for item in frame.get('attachments', ()):
                        hx, hy = v.body_point(name, index, item['point'], self.a.x, self.a.y, self.a.facing)
                        self.assertEqual((hx - self.a.x) * self.a.facing > -40, True)   # hand side
                    self.run_draw()
                wires = [c for c in calls if c[0] == 'equipment/red_wire']
                self.assertTrue(wires)
                self.assertTrue(all(c[3] == self.a.facing for c in wires))
                calls.clear(); self.run_draw(n=20)
                self.assertNotIn('equipment/red_wire', {c[0] for c in calls})   # never left extended

    def test_bow_sequence_and_one_projectile(self):
        self.setup_fight()
        self.renderer.set_characters((FAT, BEN))
        v = self.renderer.visuals[CHARACTER_ID]
        calls = self.record(v)
        self.place(300, 900)
        self.run_draw(A(skill=True))
        for _ in range(80):
            self.run_draw()
        bodies = [c[0] for c in calls if c[0].startswith('character/')]
        order = ['character/electric_bow_summon', 'character/electric_bow_draw', 'character/thunder_arrow_charge',
                 'character/thunder_arrow_release', 'character/thunder_arrow_recovery']
        firsts = [bodies.index(n) for n in order]
        self.assertEqual(firsts, sorted(firsts))
        names = [c[0] for c in calls]
        self.assertIn('vfx/thunder_arrow_charge', names)
        self.assertIn('vfx/thunder_arrow_trail', names)
        self.assertNotIn('equipment/thunder_arrow', names)           # ONE rendered arrow per projectile
        self.assertGreater(names.count('vfx/thunder_arrow_projectile'), 5)
        self.wait(lambda: not self.objects(ThunderArrow))
        calls.clear(); self.run_draw(n=60)
        self.assertNotIn('vfx/thunder_arrow_projectile', {c[0] for c in calls})

    def test_circuit_domination_phases_render_and_clean_up(self):
        self.setup_fight()
        self.renderer.set_characters((FAT, BEN))
        v = self.renderer.visuals[CHARACTER_ID]
        calls = self.record(v)
        self.activate(420)
        self.t = 20.0
        self.draw(self.t)
        while self.arena.cinematics.active is not None:
            self.run_draw()
        seq = {c[0] for c in calls}
        for need in ('character/ultimate_activation', 'vfx/circuit_domination_activation', 'vfx/ground_illumination',
                     'vfx/circuit_domination_aura', 'vfx/electrical_charging_particles',
                     'vfx/circuit_network_appearance', 'vfx/circuit_network_expansion'):
            self.assertIn(need, seq)
        calls.clear()
        while self.a.ability == 'overload':
            self.run_draw()
        names = [c[0] for c in calls]
        for need in ('vfx/circuit_traces', 'vfx/circuit_node_warning', 'vfx/ground_target_warning',
                     'vfx/electric_pillar_warning', 'vfx/electric_pillar_startup', 'vfx/electric_pillars',
                     'vfx/node_discharge', 'vfx/energy_convergence', 'vfx/final_energy_charge',
                     'vfx/final_shockwave_warning', 'vfx/massive_final_shockwave', 'vfx/circuit_wide_discharge',
                     'vfx/electrical_dissipation', 'vfx/circuit_disappearance',
                     'character/ultimate_circuit_control', 'character/ultimate_final_charge',
                     'character/ultimate_shockwave_release', 'character/ultimate_recovery'):
            self.assertIn(need, names)
        # warnings strictly before the first pulse, pillars strictly after
        first_pillar = names.index('vfx/electric_pillar_startup')
        last_warning = max(i for i, n in enumerate(names) if n == 'vfx/electric_pillar_warning')
        self.assertLess(last_warning, first_pillar)
        calls.clear(); self.run_draw(n=20)
        self.assertFalse([c for c in calls if c[0].startswith('vfx/')])        # nothing lingers
        self.assertEqual(self.objects(CircuitOverload), [])

    def test_warning_column_matches_the_danger_geometry(self):
        self.setup_fight()
        self.renderer.set_characters((FAT, BEN))
        overload = self.activate(420)
        self.finish_activation()
        surface = pg.Surface((S.WIDTH, S.HEIGHT)); surface.fill((0, 0, 0))
        v = self.renderer.visuals[CHARACTER_ID]
        v.draw_warning(surface, overload.zones[1], .1)
        x0, x1 = overload.zones[1]
        # The warning is a hollow dashed outline on the zone's edges (2026-11-30), not a filled column.
        edge = max(sum(surface.get_at((round(x0), y))[:3]) for y in range(S.FLOOR - PILLAR_HEIGHT, S.FLOOR))
        outside = surface.get_at((int(x0) - 8, S.FLOOR - 40))
        self.assertGreater(edge, 0)
        self.assertEqual(tuple(outside[:3]), (0, 0, 0))
        box = overload.boxes()[1]
        self.assertEqual((box[0], box[2]), (x0, x1 - x0))
        self.assertEqual(box[1], S.FLOOR - PILLAR_HEIGHT)

    def test_training_render_and_hud(self):
        from game1 import flow as F
        from game1.training import TrainingArena
        arena = TrainingArena(FAT)
        self.view.set_character(FAT)
        flow = F.Flow(main_menu=True); flow.state = F.TRAINING
        self.view.draw(self.canvas, arena, flow, 1.0, 'keyboard')
        self.setup_fight(player=BEN, opponent=FAT)
        self.renderer.set_characters((BEN, FAT))
        self.draw()                                                             # as player two


if __name__ == '__main__':
    unittest.main()
