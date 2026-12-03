"""Deokho's drill-instructor commands: ATTENTION! (skill) and WRONG ANSWER! (ultimate).

Every test drives a real Session (fixed step, presentation hold, health ledger), like test_deokho.
"""
import hashlib
import json
import os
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
from game1.actions import ActionControls as A
from game1.app import Session
from game1.combat import AbilityCPU
from game1.deokho import Deokho
from game1.deokho_commands import (AttentionCommand, WrongAnswerCommand, ATTENTION_PROFILE, STAMP_PROFILE,
                                   ATTENTION_RANGE,
                                   ATTENTION_TIMES, ATTENTION_BLOCKED_TOTAL, ATTENTION_COOLDOWN, QUESTION,
                                   ANSWER_WINDOW, BRANCH, CAPTIONS, PUSHUP_SECONDS, pushup_frame)
from game1.roster import ROSTER

ROOT = Path(__file__).resolve().parents[1]
DEO = next(c for c in ROSTER if c.factory is Deokho)
OPPONENTS = [c for c in ROSTER if c is not DEO]
BY_ID = {c.id: c for c in ROSTER}


class RecordingAudio:
    def __init__(self):
        self.played = []

    def play(self, name):
        self.played.append(name)


class Harness(unittest.TestCase):
    def setup_fight(self, player=DEO, opponent=None, real_cpu=False):
        opponent = opponent or BY_ID['professor_benoit']
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = next(i for i, c in enumerate(session.flow.roster) if c is player)
        session.flow.update(.01, {'confirm'})
        session.flow.cpu = opponent
        session.start_fight()
        self.audio = RecordingAudio()
        session.authority.advance(3)
        session.synchronize()
        session.block_controls = False
        self.opponent_control = A()
        if not real_cpu:
            session.computer.decide = lambda *args, **kw: self.next_opponent()
        else:
            # Keep the real CPU from opening with its own skill (Benoit's BICYCLE RUSH is protected
            # for the whole ride, and WRONG ANSWER is refused against a protected opponent).
            session.arena.fighters[1].skill_cooldown = 1e9
        self.session, self.arena = session, session.arena
        self.a, self.b = self.arena.fighters
        return session

    def next_opponent(self):
        control = self.opponent_control
        if control.skill or control.special or control.punch or control.jump:
            self.opponent_control = A(control.mask)        # edges last one step
        return control

    def frame(self, control=None, n=1):
        for _ in range(n):
            self.session.simulate(S.STEP, S.STEP, control or A(), True, self.audio)

    @property
    def hp(self):
        snap = self.session.snapshot
        return snap.hp1, snap.hp2

    def place(self, a_x, b_x):
        self.a.x, self.b.x = a_x, b_x
        self.frame(n=2)

    def wait(self, condition, limit=4000, control=None):
        for _ in range(limit):
            if condition():
                return
            self.frame(control() if control else None)
        self.fail('condition never became true')

    def command(self, kind):
        found = [e for e in self.arena.ability_objects if isinstance(e, kind)]
        return found[0] if found else None

    def deokho(self):
        return self.a if isinstance(self.a, Deokho) else self.b

    def other(self):
        return self.b if isinstance(self.a, Deokho) else self.a

    def press(self, **edge):
        """Deokho presses an ability (Deokho is fighter 0 unless the test swapped slots)."""
        if self.deokho() is self.a:
            self.frame(A(**edge))
        else:
            self.opponent_control = A(**edge)
            self.frame()

    def finish(self, limit=3000):
        d = self.deokho()
        self.wait(lambda: not d.ability, limit)
        o = self.other()
        self.wait(lambda: not o.reaction and o.grounded, limit)


# ==== ATTENTION! ===================================================================================
class AttentionTests(Harness):
    def cast(self, a_x=300, b_x=900, block=False, after=None):
        self.place(a_x, b_x)
        if block:
            self.opponent_control = A(S.BLOCK)
            self.frame(n=6)
            self.assertTrue(self.other().blocking)
        before = self.hp
        self.press(skill=True)
        cmd = self.command(AttentionCommand)
        self.assertIsNotNone(cmd, 'ATTENTION did not start')
        if after is not None:
            self.opponent_control = after
        return cmd, before

    def damage_to_other(self, before):
        index = 1 if self.deokho() is self.a else 0
        return before[index] - self.hp[index]

    def test_already_defending_blocks_completely(self):
        self.setup_fight()
        cmd, before = self.cast(block=True)
        self.assertEqual(cmd.outcome, 'blocked')
        d = self.deokho()
        start = d.x
        xs = []
        while d.ability:
            xs.append(d.x)
            self.assertTrue(d.grounded)
            self.frame()
        self.assertTrue(all(abs(x - start) < 1e-6 for x in xs), 'Deokho moved on a resisted ATTENTION')
        self.assertAlmostEqual(len(xs) * S.STEP, ATTENTION_BLOCKED_TOTAL, delta=2 * S.STEP)
        self.assertEqual(self.damage_to_other(before), 0)
        self.assertIsNone(cmd.hit_at)
        self.assertNotIn('kick_whoosh', self.arena.sounds)
        self.assertGreater(d.skill_cooldown, ATTENTION_COOLDOWN - 1.0)
        self.assertIsNone(self.other().command_hold)

    def run_confirmed(self, **kw):
        cmd, before = self.cast(**kw)
        self.assertEqual(cmd.outcome, 'confirmed')
        d, o = self.deokho(), self.other()
        trace = []
        while cmd.hit_at is None:
            self.assertLess(len(trace), 600)
            trace.append((d.x, d.y, self.damage_to_other(before)))
            self.frame()
        self.finish()
        return cmd, before, trace

    def check_hit(self, cmd, before, trace):
        self.assertEqual(cmd.result, 'hit')
        self.assertEqual(cmd.damage_events, 1)
        self.assertEqual(self.damage_to_other(before), ATTENTION_PROFILE.damage)
        self.assertTrue(all(t[2] == 0 for t in trace), 'damage before contact')
        d = self.deokho()
        self.assertTrue(d.grounded and not d.ability)
        self.assertIsNone(self.other().command_hold)
        self.assertIsNone(self.other().combo_lock)

    def test_not_defending_is_hit_once_with_visible_flight(self):
        self.setup_fight()
        cmd, before, trace = self.run_confirmed()
        self.check_hit(cmd, before, trace)
        airborne = [t for t in trace if t[1] < S.FLOOR - 20]
        self.assertGreater(len(airborne), 30, 'flight is not visible (too few airborne frames)')
        xs = [t[0] for t in trace]
        self.assertTrue(all(b >= a - 1e-6 for a, b in zip(xs, xs[1:])), 'flight must travel toward the target')
        self.assertGreater(xs[-1] - xs[0], 300)

    def test_late_block_cannot_prevent_hit(self):
        self.setup_fight()
        self.check_hit(*self.run_confirmed(after=A(S.BLOCK)))

    def test_late_jump_cannot_prevent_hit(self):
        self.setup_fight()
        cmd, before = self.cast(after=A(S.UP, jump=True))
        y = self.other().y
        self.frame(n=20)
        self.assertEqual(self.other().y, y)
        while cmd.hit_at is None:
            self.frame()
        self.finish()
        self.assertEqual(self.damage_to_other(before), ATTENTION_PROFILE.damage)

    def test_running_away_and_attacking_cannot_escape(self):
        self.setup_fight()
        cmd, before = self.cast(after=A(S.RIGHT))
        x = self.other().x
        self.frame(n=30)
        self.assertEqual(self.other().x, x)
        self.opponent_control = A(S.RIGHT, punch=True, skill=True)
        while cmd.hit_at is None:
            self.frame()
        self.finish()
        self.assertEqual(self.damage_to_other(before), ATTENTION_PROFILE.damage)

    def test_far_side_and_both_edges(self):
        # Balance update (2026-11-24): ATTENTION reaches ATTENTION_RANGE in front (2x Junho's prison
        # range).  Inside it the kick is still guaranteed, including both arena edges.
        reach = ATTENTION_RANGE - 10
        for a_x, b_x in ((60, 60 + reach), (1220, 1220 - reach), (60, 160)):
            with self.subTest(a=a_x, b=b_x):
                self.setup_fight()
                self.check_hit(*self.run_confirmed(a_x=a_x, b_x=b_x))

    def test_beyond_range_is_whistle_only(self):
        for a_x, b_x in ((60, 1220), (1220, 60)):
            with self.subTest(a=a_x, b=b_x):
                self.setup_fight()
                cmd, before = self.cast(a_x, b_x)
                self.assertEqual(cmd.outcome, 'out_of_range')
                self.finish()
                self.assertEqual(self.damage_to_other(before), 0)
                self.assertIsNone(cmd.hit_at)

    def test_airborne_target(self):
        self.setup_fight()
        self.place(300, 900)
        self.opponent_control = A(S.UP, jump=True)
        self.frame(n=12)
        self.assertFalse(self.other().grounded)
        before = self.hp
        self.press(skill=True)
        cmd = self.command(AttentionCommand)
        self.assertEqual(cmd.outcome, 'confirmed')
        while cmd.hit_at is None:
            self.frame()
        self.finish()
        self.assertEqual(self.damage_to_other(before), ATTENTION_PROFILE.damage)

    def test_knocked_down_target(self):
        self.setup_fight()
        self.place(300, 900)
        o = self.other()
        o.reaction, o.reaction_age, o.invulnerable = 'down', 0.0, 0.0
        before = self.hp
        self.press(skill=True)
        cmd = self.command(AttentionCommand)
        self.assertEqual(cmd.outcome, 'confirmed')
        while cmd.hit_at is None:
            self.frame()
        self.finish()
        self.assertEqual(self.damage_to_other(before), ATTENTION_PROFILE.damage)

    def test_slot_order_independent_guard_check(self):
        """Deokho as player 2: the guard state of player 1 is read from before its own update."""
        for block in (True, False):
            with self.subTest(block=block):
                self.setup_fight(player=BY_ID['professor_benoit'], opponent=DEO)
                self.place(300, 900)
                if block:
                    self.frame(A(S.BLOCK), n=6)
                before = self.hp
                # Player 1 releases the block on the very step Deokho presses the skill.
                self.opponent_control = A(skill=True)
                self.frame(A())
                cmd = self.command(AttentionCommand)
                self.assertEqual(cmd.outcome, 'blocked' if block else 'confirmed')
                self.finish()
                self.assertEqual(before[0] - self.hp[0], 0 if block else ATTENTION_PROFILE.damage)

    def test_cooldown_is_previous_skill_cooldown(self):
        self.setup_fight()
        self.cast()
        self.assertEqual(self.deokho().skill_spec.cooldown, 9.0)
        self.finish()
        self.press(skill=True)
        self.assertEqual(len([e for e in self.arena.ability_objects if isinstance(e, AttentionCommand)]), 0)

    def test_frames_used(self):
        """The new airborne kick frames and the original landing / stance frames are selected."""
        if pg is None:
            self.skipTest('pygame unavailable')
        from game1.deokho_command_visuals import DeokhoCommandVisuals
        self.setup_fight()
        visuals = DeokhoCommandVisuals(self.session_ui())
        visuals._arena = self.arena
        cmd, _ = self.cast()
        d = self.deokho()
        seen = []
        while d.ability:
            seen.append(visuals.command_frame(d)[1])
            self.frame()
        order = [s for i, s in enumerate(seen) if i == 0 or s != seen[i - 1]]
        for name in ('whistle_raise', 'whistle_blow', 'kick_tuck', 'kick_extended'):
            self.assertIn(name, order)
        self.assertLess(order.index('whistle_blow'), order.index('kick_extended'))
        self.assertEqual(visuals.command_frame(d), None)          # back to the original frames

    def session_ui(self):
        from common.ui import UI
        pg.display.init(); pg.font.init()
        pg.display.set_mode((1, 1))
        return UI()


# ==== WRONG ANSWER! ================================================================================
class WrongAnswerTests(Harness):
    def ultimate(self, a_x=380, b_x=900):
        self.place(a_x, b_x)
        d = self.deokho()
        d.special_gauge = 100
        self.press(special=True)
        cmd = self.command(WrongAnswerCommand)
        self.assertIsNotNone(cmd, 'WRONG ANSWER did not start')
        return cmd

    def until(self, cmd, t, control=None):
        while cmd.time < t - 1e-9:
            self.frame(control)

    def defender(self, control):
        """Set the DEFENDER's control for the next step (player 2 unless slots were swapped)."""
        if self.other() is self.b:
            self.opponent_control = control
            self.frame()
        else:
            self.frame(control)

    def complete(self, cmd):
        before = self.hp
        self.finish(limit=5000)
        return before

    def test_question_is_shown_for_two_seconds_before_choices(self):
        self.setup_fight()
        cmd = self.ultimate()
        self.assertEqual(QUESTION, 2.0)
        self.until(cmd, QUESTION - .1)
        self.assertEqual(cmd.phase(), 'question')
        self.defender(A(S.LEFT, punch=True))
        self.assertIsNone(cmd.answer)
        self.assertIsNone(cmd.selected)
        self.until(cmd, QUESTION)
        self.assertEqual(cmd.phase(), 'answer')
        self.assertTrue(cmd.interactive)

    def test_bubble_selection_and_confirm(self):
        self.setup_fight()
        cmd = self.ultimate()
        self.assertEqual(cmd.phase(), 'question')
        self.assertFalse(cmd.interactive)
        self.until(cmd, QUESTION)
        self.assertTrue(cmd.interactive)
        self.assertIs(cmd.target, self.other())
        self.defender(A(S.LEFT))
        self.assertEqual(cmd.selected, 'yes')
        self.defender(A(S.RIGHT))
        self.assertEqual(cmd.selected, 'no')
        self.assertIsNone(cmd.answer, 'a highlight is not an answer')
        self.defender(A(S.RIGHT, punch=True))
        self.assertEqual(cmd.answer, 'no')

    def test_attacker_cannot_answer(self):
        self.setup_fight()
        cmd = self.ultimate()
        self.until(cmd, QUESTION + .1)
        self.frame(A(S.LEFT, punch=True), n=10)           # Deokho's own controls
        self.assertIsNone(cmd.selected)
        self.assertIsNone(cmd.answer)

    def test_punch_without_selection_does_nothing(self):
        self.setup_fight()
        cmd = self.ultimate()
        self.until(cmd, QUESTION + .1)
        self.defender(A(punch=True))
        self.assertIsNone(cmd.answer)

    def test_timer_is_exactly_three_seconds(self):
        self.setup_fight()
        cmd = self.ultimate()
        self.until(cmd, QUESTION)
        self.defender(A(S.LEFT))                         # highlighted, never confirmed
        while cmd.answer is None:
            self.assertLess(cmd.time, QUESTION + ANSWER_WINDOW + 1e-6)
            self.frame()
        self.assertEqual(cmd.answer, 'timeout')
        self.assertAlmostEqual(cmd.answered_at - QUESTION, 3.0, places=9)

    def test_confirm_just_before_deadline_counts(self):
        self.setup_fight()
        cmd = self.ultimate()
        self.until(cmd, QUESTION + ANSWER_WINDOW - .02)
        self.defender(A(S.LEFT, punch=True))
        self.assertEqual(cmd.answer, 'yes')

    def test_captions(self):
        self.assertEqual(CAPTIONS, {'yes': 'WEAK!', 'no': 'THEN DO 100 PUSH-UPS!', 'timeout': 'ANSWER ME!'})

    def test_no_branch_plays_pushups_without_damage(self):
        self.setup_fight()
        cmd = self.ultimate()
        self.until(cmd, QUESTION)
        self.defender(A(S.RIGHT, punch=True))
        before = self.hp
        frames = []
        while cmd.impact_at is None:
            if cmd.pushing_up:
                frames.append(pushup_frame(cmd.pushup_time()))
                self.assertEqual(self.hp, before, 'push-ups must deal no damage')
            self.frame()
        changes = [f for i, f in enumerate(frames) if i == 0 or f != frames[i - 1]]
        self.assertEqual(changes[0], 0)
        self.assertGreaterEqual(changes.count(3), 3, 'three full push-ups reach the bottom')
        self.assertGreaterEqual(changes.count(1), 3)
        self.assertGreaterEqual(len(frames) * S.STEP, PUSHUP_SECONDS - .05)

    def run_branch(self, opponent, branch):
        self.setup_fight(opponent=opponent)
        cmd = self.ultimate()
        self.until(cmd, QUESTION + .2)
        if branch != 'timeout':
            self.defender(A(S.LEFT if branch == 'yes' else S.RIGHT, punch=True))
        else:
            self.until(cmd, QUESTION + ANSWER_WINDOW + .01)
        self.assertEqual(cmd.answer, branch)
        start = self.hp
        while cmd.impact_at is None:
            self.assertEqual(self.hp, start)
            self.frame()
        o = self.other()
        self.assertEqual(o.reaction, 'fall', 'the stamp knocks the opponent down')
        self.finish(limit=5000)
        self.assertEqual(cmd.damage_events, 1)
        self.assertIsNone(o.command_hold)
        self.assertIsNone(o.combo_lock)
        return start[1] - self.hp[1]

    def test_every_branch_every_opponent_same_damage(self):
        for opponent in OPPONENTS:
            for branch in ('yes', 'no', 'timeout'):
                with self.subTest(opponent=opponent.id, branch=branch):
                    self.assertEqual(self.run_branch(opponent, branch), STAMP_PROFILE.damage)

    def test_branch_lengths_identical(self):
        lengths = {}
        for branch in ('yes', 'no', 'timeout'):
            self.setup_fight()
            cmd = self.ultimate()
            self.until(cmd, QUESTION + .5)
            if branch != 'timeout':
                self.defender(A(S.LEFT if branch == 'yes' else S.RIGHT, punch=True))
            while cmd.answer is None:
                self.frame()
            while cmd.impact_at is None:
                self.frame()
            lengths[branch] = round(cmd.impact_at - cmd.answered_at, 6)
        self.assertEqual(len(set(lengths.values())), 1, lengths)

    def test_held_defender_cannot_move_or_attack(self):
        self.setup_fight()
        cmd = self.ultimate()
        o = self.other()
        x = o.x
        self.until(cmd, QUESTION + .1)
        self.opponent_control = A(S.RIGHT, punch=True, jump=True)
        self.frame(n=40)
        self.assertEqual(o.x, x)
        self.assertTrue(o.grounded)
        self.assertEqual(o.attack, '')

    def test_cpu_defender_all_answers(self):
        for choice in ('yes', 'no', 'timeout'):
            with self.subTest(choice=choice):
                self.setup_fight(real_cpu=True)
                cmd = self.ultimate()
                cmd.cpu_choice = choice
                while cmd.answer is None:
                    self.frame()
                self.assertEqual(cmd.answer, choice)
                self.finish(limit=5000)
                self.assertEqual(cmd.damage_events, 1)

    def test_cpu_no_answer_plays_pushups(self):
        self.setup_fight(real_cpu=True)
        cmd = self.ultimate()
        cmd.cpu_choice = 'no'
        saw = False
        while cmd.impact_at is None:
            saw = saw or cmd.pushing_up
            self.frame()
        self.assertTrue(saw)

    def test_deokho_as_player_two_human_defender(self):
        self.setup_fight(player=BY_ID['junho'], opponent=DEO)
        d = self.deokho()
        self.place(300, 900)
        d.special_gauge = 100
        self.opponent_control = A(special=True)
        self.frame()
        cmd = self.command(WrongAnswerCommand)
        self.until(cmd, QUESTION + .1)
        self.frame(A(S.LEFT, punch=True))                 # player 1 is the defender now
        self.assertEqual(cmd.answer, 'yes')

    def test_refused_into_protected_cast(self):
        self.setup_fight(opponent=BY_ID['professor_habtamu'])
        self.place(380, 900)
        o = self.other()
        o.special_gauge = 100
        self.opponent_control = A(special=True)
        self.frame()
        self.assertTrue(o.protected_casting)
        d = self.deokho()
        d.special_gauge = 100
        self.frame(A(special=True))
        self.assertIsNone(self.command(WrongAnswerCommand))
        self.assertEqual(d.special_gauge, 100)

    def test_cleanup_on_round_reset(self):
        self.setup_fight()
        cmd = self.ultimate()
        self.until(cmd, QUESTION + .3)
        o = self.other()
        self.assertIs(o.command_hold, cmd)
        self.arena.clear_abilities()
        self.assertIsNone(o.command_hold)
        self.assertIsNone(o.combo_lock)


class TrainingTests(unittest.TestCase):
    def test_training_dummy_attention_and_wrong_answer(self):
        from game1.training import TrainingArena, TRAINING_SNAPSHOT
        arena = TrainingArena(DEO)
        d = arena.fighters[0]
        d.special_gauge = 100
        damage = []
        for i in range(int(14 / S.STEP)):
            if arena.presentation_paused:
                arena.advance_presentation(S.STEP); continue
            c = A(special=True) if i == 0 else A(skill=True) if i == int(11 / S.STEP) else A()
            arena.step(S.STEP, [c, A()], TRAINING_SNAPSHOT)
            damage += [e.hp2 for e in arena.extra_hits if hasattr(e, 'hp2')]
        self.assertIn(STAMP_PROFILE.damage, damage)          # the dummy never answers: timeout -> stamp
        self.assertIn(ATTENTION_PROFILE.damage, damage)
        self.assertFalse(d.ability)
        self.assertTrue(d.grounded)


@unittest.skipIf(pg is None, 'pygame unavailable')
class RenderTests(Harness):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init(); pg.display.set_mode((S.WIDTH, S.HEIGHT))
        from game1.renderer import Renderer
        cls.renderer = Renderer()
        cls.canvas = pg.Surface((S.WIDTH, S.HEIGHT))
        cls.clock = 0.0

    def draw(self):
        RenderTests.clock += S.STEP
        self.renderer.draw(self.canvas, self.arena, self.session.authority.snapshot, self.clock, 'keyboard', '', False)

    def test_pushups_drawn_for_every_opponent_both_facings(self):
        for opponent in OPPONENTS:
            for a_x, b_x in ((380, 860), (900, 300)):
                with self.subTest(opponent=opponent.id, facing=-1 if a_x < b_x else 1):
                    self.renderer.set_characters((DEO, opponent))
                    self.setup_fight(opponent=opponent)
                    self.place(a_x, b_x)
                    d = self.deokho(); d.special_gauge = 100
                    self.frame(A(special=True))
                    cmd = self.command(WrongAnswerCommand)
                    while cmd.time < QUESTION + .1:
                        self.frame(); self.draw()
                    self.opponent_control = A(S.RIGHT, punch=True)
                    visual = self.renderer.visuals['deokho_kim']
                    frames = set()
                    while d.ability:
                        self.frame(); self.draw()
                        if cmd.pushing_up:
                            self.assertTrue(visual.claims_fighter(self.arena, self.b))
                            frames.add(pushup_frame(cmd.pushup_time()))
                    self.assertEqual(frames, {0, 1, 2, 3})
                    self.assertFalse(visual.claims_fighter(self.arena, self.b))

    def test_all_command_phases_render(self):
        self.renderer.set_characters((DEO, BY_ID['professor_fatemeh']))
        self.setup_fight(opponent=BY_ID['professor_fatemeh'])
        self.place(200, 1100)
        self.frame(A(skill=True))
        while self.deokho().ability:
            self.frame(); self.draw()
        for branch in ('yes', 'timeout'):
            self.setup_fight(opponent=BY_ID['professor_fatemeh'])
            d = self.deokho(); d.special_gauge = 100
            self.frame(A(special=True))
            cmd = self.command(WrongAnswerCommand)
            if branch == 'yes':
                self.opponent_control = A(S.LEFT)
            while d.ability:
                if branch == 'yes' and cmd.interactive and cmd.time > QUESTION + .3:
                    self.opponent_control = A(S.LEFT, punch=True)
                self.frame(); self.draw()
            self.assertEqual(cmd.answer, branch)


# ==== assets and preservation ======================================================================
class AssetTests(unittest.TestCase):
    MANIFEST = ROOT / 'assets' / 'deokho_commands' / 'animation_manifest.json'
    PUSHUP_KEYS = {'professor_bhutta': 'bhutta', 'professor_benoit': 'benoit', 'professor_habtamu': 'habtamu',
                   'professor_bellows': 'bellows', 'professor_fatemeh': 'fatemeh', 'junho': 'junho'}

    def test_every_opponent_has_pushup_frames(self):
        manifest = json.loads(self.MANIFEST.read_text(encoding='utf-8'))
        self.assertEqual(sorted(self.PUSHUP_KEYS), sorted(c.id for c in OPPONENTS))
        for key in list(self.PUSHUP_KEYS.values()) + ['habtamu_muscular']:
            frames = manifest['pushups'][key]['frames']
            self.assertEqual(len(frames), 4)
            for fr in frames:
                self.assertTrue((ROOT / 'assets' / 'deokho_commands' / fr['path']).is_file(), fr['path'])

    def test_pushup_frames_move_vertically(self):
        if pg is None:
            self.skipTest('pygame unavailable')
        for key in list(self.PUSHUP_KEYS.values()) + ['habtamu_muscular']:
            tops = []
            for i in (1, 2, 3):
                image = pg.image.load(str(ROOT / 'assets' / 'deokho_commands' / 'pushups' / key / f'frame_{i:03d}.png'))
                tops.append(image.get_bounding_rect(min_alpha=128).top)
            with self.subTest(key=key):
                self.assertLess(tops[0], tops[1])
                self.assertLess(tops[1], tops[2])

    def test_original_deokho_art_and_visuals_unchanged(self):
        source = (ROOT / 'deokho_visuals.py').read_bytes()       # parachute / shield / attacks renderer
        self.assertEqual(hashlib.sha256(source).hexdigest()[:16], '828097b72fa955c8')
        # deokho_portrait.png: earbud removed 2026-12-01 (original kept in ../_backup_original_art/)
        expected = {'deokho_fighter_6x6.png': 'ce4409c2dacf', 'deokho_parachute_3x2.png': 'eb6c69a10d27',
                    'deokho_shield_2x2.png': 'b3cd5473ea56', 'deokho_abilities_4x4.png': '09431c2b6715',
                    'deokho_portrait.png': '0b4180cac35d'}
        for name, digest in expected.items():
            data = (ROOT / 'assets' / 'deokho' / name).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest()[:12], digest, name)


if __name__ == '__main__':
    unittest.main()
