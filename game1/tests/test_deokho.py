"""Task 7: Deokho Kim (BLACK DRAGON COMMANDO) - the prompt's 15 validation items and more."""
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
from common.protocol import Snapshot
from game1.actions import ActionControls as A
from game1.app import Session
from game1.benoit import Benoit
from game1.bhutta import Bhutta
from game1.bellows import Bellows
from game1.cinematics import profile_for, SEQUENCE_MAX_SECONDS
from game1.combat_rules import NORMAL_ATTACKS
from game1.deokho import (Deokho, CHARACTER_ID, TITLE, CHAIN, DEOKHO_ATTACKS, EMPGrenade, BlackDragon,
                          EMP_COOLDOWN, EMP_RADIUS, EMP_PROFILE, EMP_RELEASE, ENTRANCE_SECONDS,
                          DRAGON_WARNING, LANE_TOP, CONTACT_PROFILE, COIL_PROFILE, SLAM_PROFILE,
                          COIL_HITS, ACTIVATION_SECONDS, CAPTURE_TIMES)
from game1.fatemeh import Fatemeh
from game1.habtamu import Habtamu
from game1.menu_input import CONFIRM
from game1.roster import ROSTER, SelectedArena

DEO = next(c for c in ROSTER if c.factory is Deokho)
BEN = next(c for c in ROSTER if c.factory is Benoit)
BHU = next(c for c in ROSTER if c.factory is Bhutta)
FAT = next(c for c in ROSTER if c.factory is Fatemeh)
HAB = next(c for c in ROSTER if c.factory is Habtamu)
BEL = next(c for c in ROSTER if c.factory is Bellows)
ASSETS = Path(__file__).resolve().parents[1] / 'assets' / 'deokho'
FULL_DRAGON = CONTACT_PROFILE.damage + len(COIL_HITS) * COIL_PROFILE.damage + SLAM_PROFILE.damage


class RecordingAudio:
    def __init__(self):
        self.played = []

    def play(self, name):
        self.played.append(name)


class Harness(unittest.TestCase):
    """A real Session (fixed step, presentation hold, health ledger) with a scripted opponent."""

    def setup_fight(self, player=DEO, opponent=BEN, countdown=False):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = next(i for i, c in enumerate(session.flow.roster) if c is player)
        session.flow.update(.01, {'confirm'})
        session.flow.cpu = opponent
        session.start_fight()
        self.audio = RecordingAudio()
        if not countdown:
            session.authority.advance(3)
        session.synchronize()
        session.block_controls = False
        self.opponent_control = A()
        session.computer.decide = lambda *args, **kw: self.opponent_control
        self.session, self.arena = session, session.arena
        self.a, self.b = self.arena.fighters
        return session

    def frame(self, control=None, n=1):
        for _ in range(n):
            self.session.simulate(S.STEP, S.STEP, control or A(), True, self.audio)

    @property
    def hp1(self):
        return self.session.snapshot.hp1

    @property
    def hp2(self):
        return self.session.snapshot.hp2

    def place(self, a_x, b_x):
        self.a.x, self.b.x = a_x, b_x
        self.frame(n=2)

    def wait(self, condition, limit=3000, control=None):
        for _ in range(limit):
            if condition():
                return
            self.frame(control() if control else None)
        self.fail('condition never became true')

    def objects(self, kind):
        return [e for e in self.arena.ability_objects if isinstance(e, kind) and not e.expired]

    def deokho(self):
        return self.a if isinstance(self.a, Deokho) else self.b


# ---- 1. character selection ---------------------------------------------------------------------
class SelectionTests(unittest.TestCase):
    def test_added_not_replacing(self):
        ids = [c.id for c in ROSTER]
        self.assertEqual(ids[:5], ['professor_bhutta', 'professor_benoit', 'professor_habtamu',
                                   'professor_bellows', 'professor_fatemeh'])
        self.assertEqual(ids[5], CHARACTER_ID)
        self.assertTrue(DEO.enabled)
        self.assertEqual(DEO.name, 'DEOKHO KIM')
        self.assertEqual(DEO.title, TITLE)
        self.assertEqual(TITLE, 'BLACK DRAGON COMMANDO')
        self.assertTrue(all(c.title == '' for c in ROSTER if c is not DEO))

    def test_select_and_confirm_in_flow(self):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = [c.id for c in session.flow.roster].index(CHARACTER_ID)
        self.assertIs(session.flow.highlighted, DEO)
        session.flow.update(.01, {CONFIRM})
        self.assertIs(session.flow.player, DEO)
        self.assertIsNot(session.flow.cpu, DEO)                     # no mirror match
        session.start_fight()
        self.assertIsInstance(session.arena.fighters[0], Deokho)

    def test_cpu_pool_can_pick_deokho(self):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = 0
        seen = set()
        for _ in range(60):
            session.flow.to_selection(); session.flow.index = 0
            session.flow.update(.01, {CONFIRM})
            seen.add(session.flow.cpu.id)
        self.assertIn(CHARACTER_ID, seen)

    def test_supplied_assets_only(self):
        names = sorted(p.name for p in ASSETS.glob('*.png'))
        self.assertEqual(names, ['deokho_abilities_4x4.png', 'deokho_combat_fx_4x3.png',
                                 'deokho_dragon_capture_4x2.png', 'deokho_dragon_charge_2x2.png',
                                 'deokho_dragon_summon_2x2.png', 'deokho_emp_device_3x2.png',
                                 'deokho_emp_fx_4x2.png', 'deokho_fighter_6x6.png', 'deokho_parachute_3x2.png',
                                 'deokho_portrait.png', 'deokho_shield_2x2.png', 'deokho_slam_fx_4x2.png'])

    def test_cinematic_profile(self):
        # WRONG ANSWER! opens with the shared portrait cut-in (original portrait), then plays in-world.
        profile = profile_for(CHARACTER_ID)
        self.assertEqual(profile.kind, 'cutin')
        self.assertEqual(profile.ability_title, 'WRONG ANSWER!')
        self.assertEqual(profile.portrait, 'assets/deokho/deokho_portrait.png')
        self.assertLessEqual(profile.duration, SEQUENCE_MAX_SECONDS)


# ---- 2-3. airborne insertion entrance --------------------------------------------------------------
class EntranceTests(Harness):
    def test_entrance_plays_inside_countdown_then_round_begins(self):
        for player, opponent in ((DEO, BEN), (FAT, DEO)):            # P1 and P2
            with self.subTest(player=player.id):
                self.setup_fight(player, opponent, countdown=True)
                self.assertEqual(self.session.authority.snapshot.state, S.COUNTDOWN)
                self.assertFalse(self.arena.entrance_done)
                d = self.deokho()
                start = (d.x, d.y)
                attack = A(punch=True, skill=True, special=True)
                seen_states = set()
                for _ in range(int(2.0 / S.STEP)):
                    self.frame(attack)
                    seen_states.add(self.session.authority.snapshot.state)
                # Neither player acted: the simulation does not run during the countdown.
                self.assertEqual(seen_states, {S.COUNTDOWN})
                self.assertEqual((d.x, d.y), start)
                self.assertFalse(d.attack or d.ability or self.a.attack or self.b.attack)
                self.assertAlmostEqual(self.arena.entrance_time, 2.0, delta=.02)
                self.assertIn('chute', self.audio.played)
                self.assertIn('landing', self.audio.played)
                self.assertEqual(self.audio.played.count('chute'), 1)
                # The entrance finishes before the existing 3 s countdown does.
                self.assertLess(ENTRANCE_SECONDS, S.COUNTDOWN_SECONDS)
                self.wait(lambda: self.session.authority.snapshot.state == S.FIGHT)
                self.assertGreaterEqual(self.arena.entrance_time, ENTRANCE_SECONDS)
                self.frame()
                self.assertTrue(self.arena.entrance_done)
                # Round begins normally: Deokho can act.
                self.frame(A(punch=True)); self.frame()
                self.assertTrue(d.attack in CHAIN if d is self.a else True)

    def test_entrance_not_retriggered_until_a_real_round_restart(self):
        self.setup_fight(DEO, BEN, countdown=True)
        self.wait(lambda: self.session.authority.snapshot.state == S.FIGHT)
        self.frame(n=5)
        played = self.audio.played.count('chute')
        self.frame(n=400)
        self.assertTrue(self.arena.entrance_done)
        self.assertEqual(self.audio.played.count('chute'), played)
        # Next round (new round_id): a fresh arena -> one new entrance.
        auth = self.session.authority
        auth.snapshot = auth.snapshot.__class__(**{**auth.snapshot.__dict__, 'hp2': 0})
        auth.finish_round()
        self.session.synchronize()
        auth.start(); self.session.synchronize()
        self.assertFalse(self.session.arena.entrance_done)
        self.assertEqual(self.session.arena.entrance_time, 0.0)

    def test_training_has_no_entrance(self):
        from game1.training import TrainingArena
        arena = TrainingArena(DEO)
        self.assertTrue(arena.entrance_done)

    def test_entrance_never_changes_round_timer_or_hp(self):
        self.setup_fight(DEO, BEN, countdown=True)
        before = self.session.authority.snapshot
        self.frame(n=int(1.5 / S.STEP))
        after = self.session.authority.snapshot
        self.assertEqual((before.hp1, before.hp2, before.seconds, before.round_id),
                         (after.hp1, after.hp2, after.seconds, after.round_id))


# ---- 4. basic attacks ------------------------------------------------------------------------------
class ComboTests(Harness):
    def chain(self, presses, n=260):
        attacks = []
        for i in range(n):
            self.frame(presses.get(i, A()))
            if self.a.attack and (not attacks or attacks[-1][0] != self.a.attack_id):
                attacks.append((self.a.attack_id, self.a.attack))
        return [name for _, name in attacks]

    def test_specs_faster_shorter_and_damage_moderate(self):
        punch, kick = NORMAL_ATTACKS['punch'], NORMAL_ATTACKS['kick']
        for name in CHAIN:
            spec = DEOKHO_ATTACKS[name]
            # Balance 2026-12-02: the kick is as slow as the other fighters' kicks (its knockdown stays).
            self.assertLessEqual(spec.startup, kick.startup if name == 'roundhouse' else punch.startup)
            self.assertLessEqual(spec.reach, kick.reach)
            self.assertLessEqual(spec.profile.damage, kick.profile.damage)
            # Balance update (2026-11-24, test_deokho_balance_update.py): the roundhouse kick knocks
            # down; every other link stays an ordinary hit.
            self.assertEqual(spec.profile.reaction.value, 'knockdown' if name == 'roundhouse' else 'hit')
        self.assertEqual(max(CHAIN, key=lambda n: DEOKHO_ATTACKS[n].profile.push_speed), 'elbow')
        self.assertEqual(DEOKHO_ATTACKS['jab'].frames, (12, 13, 14))
        self.assertEqual(DEOKHO_ATTACKS['elbow'].frames, (21, 22, 23))

    def test_full_chain_both_directions(self):
        for a_x, b_x in ((560, 640), (720, 640)):
            with self.subTest(facing=1 if b_x > a_x else -1):
                self.setup_fight(DEO, BHU)
                self.place(a_x, b_x)
                facing = self.a.facing
                hp = self.hp2
                names = self.chain({0: A(punch=True), 20: A(punch=True), 42: A(kick=True), 70: A(punch=True)})
                self.assertEqual(names, list(CHAIN))
                # The roundhouse now knocks down, so the final elbow passes over the fallen opponent.
                total = sum(DEOKHO_ATTACKS[n].profile.damage for n in ('jab', 'straight', 'roundhouse'))
                self.assertEqual(hp - self.hp2, total)
                self.assertEqual(self.a.facing, facing)                 # no tracking mid-string
                self.assertEqual((self.b.x - a_x) * facing > 0, True)   # knocked away from Deokho

    def test_chain_links_at_every_mashing_speed(self):
        # 2026-12-02: fast presses used to swing the next link through the opponent's hitstun (18 damage).
        total = sum(DEOKHO_ATTACKS[n].profile.damage for n in ('jab', 'straight', 'roundhouse'))
        for gap in (4, 6, 8, 10, 12, 16, 20, 24, 30, 36):
            with self.subTest(press_every=gap):
                self.setup_fight(DEO, BHU)
                self.place(560, 650)
                hp = self.hp2
                self.chain({i: A(punch=True) for i in range(0, 120, gap)}, 120)
                self.assertEqual(hp - self.hp2, total)

    def test_whiff_does_not_chain(self):
        self.setup_fight(DEO, BHU)
        self.place(300, 900)
        names = self.chain({0: A(punch=True), 20: A(punch=True), 42: A(kick=True)}, 120)
        self.assertEqual(names, ['jab', 'roundhouse'])                  # press during the whiff is dropped

    def test_kick_starts_roundhouse_and_chain_ends_at_elbow(self):
        self.setup_fight(DEO, BHU)
        self.place(560, 640)
        names = self.chain({0: A(kick=True), 30: A(punch=True), 60: A(punch=True), 110: A(punch=True)})
        self.assertEqual(names[:2], ['roundhouse', 'elbow'])
        self.assertEqual(names[2], 'jab')                               # elbow is the final link

    def test_blocked_chain_counterplay(self):
        self.setup_fight(DEO, BHU)
        self.place(560, 640)
        self.opponent_control = A(S.BLOCK)
        self.frame(n=3)
        hp = self.hp2
        self.chain({0: A(punch=True), 20: A(punch=True), 42: A(kick=True), 70: A(punch=True)})
        self.assertEqual(hp - self.hp2, sum(DEOKHO_ATTACKS[n].profile.chip for n in CHAIN))
        self.assertFalse(self.b.reaction)


# ---- 5-8. shield ----------------------------------------------------------------------------------------
# The EMP grenade skill was replaced by ATTENTION! (game1/deokho_commands.py); its tests now live in
# test_deokho_commands.py.  The legacy EMPGrenade class is no longer reachable from any input.
class ShieldTests(Harness):
    def test_guard_blocks_and_recoils(self):
        for a_x, b_x in ((560, 640), (720, 640)):
            with self.subTest(a_x=a_x):
                self.setup_fight(DEO, BHU)
                self.place(a_x, b_x)
                hp = self.hp1
                for i in range(40):
                    self.opponent_control = A(punch=True) if i == 2 else A()
                    self.frame(A(S.BLOCK))
                    if self.a.guard_stun > 0:
                        break
                self.assertTrue(self.a.blocking or self.a.guard_stun > 0)
                self.assertGreater(self.a.guard_stun, 0)
                self.assertFalse(self.a.reaction)
                self.assertLessEqual(hp - self.hp1, 2)
                self.frame(A(), 30)
                self.assertFalse(self.a.blocking)                    # never permanently active


# ---- 9-14. ultimate ------------------------------------------------------------------------------
# Black Dragon was replaced by WRONG ANSWER! (game1/deokho_commands.py); see test_deokho_commands.py.


# ---- 15. existing characters and modes ---------------------------------------------------------------
class CompatibilityTests(Harness):
    def test_every_existing_opponent_vs_deokho_cpu(self):
        for other in (BHU, BEN, HAB, BEL, FAT):
            for player, opponent in ((other, DEO), (DEO, other)):
                with self.subTest(player=player.id, opponent=opponent.id):
                    session = Session(LocalAuthority(round_timer=False))
                    session.flow.index = next(i for i, c in enumerate(session.flow.roster) if c is player)
                    session.flow.update(.01, {CONFIRM})
                    session.flow.cpu = opponent
                    session.start_fight()
                    session.authority.advance(3); session.synchronize()
                    session.block_controls = False
                    audio = RecordingAudio()
                    for i in range(int(12 / S.STEP)):
                        session.simulate(S.STEP, S.STEP, A(punch=i % 37 == 0, skill=i % 300 == 5), True, audio)
                        if session.authority.snapshot.state != S.FIGHT:
                            break
                    for f in session.arena.fighters:
                        self.assertTrue(f.ability == '' or f.ability_spec is not None)

    def test_training_mode(self):
        from game1.training import TrainingArena, TRAINING_SNAPSHOT
        arena = TrainingArena(DEO)
        d = arena.fighters[0]
        d.special_gauge = 100
        hits = 0
        for i in range(int(11 / S.STEP)):          # WRONG ANSWER includes the 3 s answer window
            if arena.presentation_paused:
                arena.advance_presentation(S.STEP); continue
            c = A(special=True) if i == 0 else A(skill=True) if i == 600 else A(punch=True) if i % 50 == 0 else A()
            arena.step(S.STEP, [c, A()], TRAINING_SNAPSHOT)
            hits += len(arena.extra_hits)
        self.assertGreater(hits, 0)
        self.assertFalse(arena.fighters[0].ability)

    def test_cpu_uses_deokho_abilities(self):
        self.setup_fight(BEN, DEO)
        from game1.combat import AbilityCPU
        cpu = AbilityCPU()
        self.b.special_gauge = 100
        self.place(300, 700)
        decision = cpu.decide(self.arena, self.session.authority.snapshot)
        self.assertTrue(decision.special)


@unittest.skipIf(pg is None, 'pygame not installed')
class VisualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init()
        pg.display.set_mode((S.WIDTH, S.HEIGHT))
        from game1.renderer import Renderer
        cls.renderer = Renderer()
        cls.renderer.set_characters((DEO, BHU))
        cls.visual = cls.renderer.visuals[CHARACTER_ID]
        cls.canvas = pg.Surface((S.WIDTH, S.HEIGHT))

    def arena(self, state=S.FIGHT):
        arena = SelectedArena((DEO, BHU))
        snap = Snapshot(state=state, round_id=1, hp1=100, hp2=100, countdown=3)
        arena.synchronize(snap)
        return arena, snap

    def test_body_scale_matches_other_fighters(self):
        image, _ = self.visual.sheets['body'][0]
        box = image.get_bounding_rect(min_alpha=128)
        self.assertAlmostEqual(box.height, 162, delta=3)
        image, _ = self.visual.sheets['ability'][12]
        self.assertAlmostEqual(image.get_bounding_rect(min_alpha=128).height, 162, delta=3)

    def test_feet_on_floor_every_grounded_frame(self):
        airborne = {6, 7, 26, 27}
        for i, (image, anchor) in enumerate(self.visual.sheets['body']):
            if i in airborne:
                continue
            bottom = image.get_bounding_rect(min_alpha=128).bottom
            self.assertAlmostEqual(bottom, anchor[1], delta=2, msg=f'frame {i}')

    def test_entrance_frames_and_no_chute_after(self):
        arena, snap = self.arena(S.COUNTDOWN)
        d = arena.fighters[0]
        self.renderer.draw(self.canvas, arena, snap, 0.0, 'keyboard', '', False)
        for t, frame in ((.3, 0), (.9, 1), (1.2, 2), (1.4, 3), (1.7, 4), (2.2, 5)):
            arena.entrance_time = t
            self.assertEqual(self.visual.entrance_time(arena, d), t)
            self.assertEqual(self.visual.entrance_frame(t), frame)
            self.renderer.draw(self.canvas, arena, snap, t, 'keyboard', '', False)
        arena.entrance_time = ENTRANCE_SECONDS + .1
        self.assertIsNone(self.visual.entrance_time(arena, d))
        arena.complete_entrance()
        arena.entrance_time = 1.0
        self.assertIsNone(self.visual.entrance_time(arena, d))     # FIGHT: never a chute again

    def test_draws_all_states_both_directions(self):
        for facing in (1, -1):
            arena, snap = self.arena()
            d, o = arena.fighters
            d.x, o.x = (380, 800) if facing > 0 else (900, 450)
            d.special_gauge = 100
            elapsed = 0.0
            for i in range(int(9 / S.STEP)):
                elapsed += S.STEP
                if arena.presentation_paused:
                    arena.advance_presentation(S.STEP)
                else:
                    c = A(special=True) if i == 0 else A(skill=True) if i == 700 else \
                        A(S.BLOCK) if 900 < i < 930 else A(punch=True) if i % 40 == 0 else A()
                    arena.step(S.STEP, [c, A(punch=True) if i == 905 else A()], snap)
                    arena.fx.advance(S.STEP)
                if i % 7 == 0:
                    self.renderer.draw(self.canvas, arena, snap, elapsed, 'keyboard', '', False)

    def test_shield_is_not_mirrored(self):
        left = self.visual.frame('shield', 0, 1)[0]
        self.assertIs(left, self.visual.frame('shield', 0, 1)[0])
        arena, snap = self.arena()
        d, o = arena.fighters
        d.x, o.x = 700, 600
        for _ in range(5):
            arena.step(S.STEP, [A(S.BLOCK), A()], snap)
        self.assertTrue(d.blocking)
        self.assertEqual(d.facing, -1)
        self.renderer.draw(self.canvas, arena, snap, 1.0, 'keyboard', '', False)
        self.assertNotIn(('shield', 0, -1), self.visual.flip_cache)

    def test_alpha_blits_keep_per_pixel_alpha(self):
        image, _ = self.visual.frame('chute', 5, 1)
        self.visual.blit(self.canvas, 'chute', 5, 300, 500, 1, 128)
        self.assertTrue(image.get_flags() & pg.SRCALPHA)
        corner = pg.Surface((4, 4)); corner.fill((255, 0, 0))
        corner.blit(image, (0, 0))
        self.assertEqual(corner.get_at((0, 0))[:3], (255, 0, 0))    # transparent corner stays clear

    def test_screens_show_title(self):
        from game1.screens import Screens
        from game1.flow import Flow
        screens = Screens(ROSTER, self.renderer)
        flow = Flow()
        flow.index = [c.id for c in flow.roster].index(CHARACTER_ID)
        screens.select(self.canvas, flow, 1.0)
        flow.player, flow.cpu, flow.elapsed_ms = DEO, BHU, 1200
        screens.vs(self.canvas, flow, 1.0)


if __name__ == '__main__':
    unittest.main()
