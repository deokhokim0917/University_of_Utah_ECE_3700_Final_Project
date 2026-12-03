"""Professor Bhutta (complete rework): animations, three-hit combo, SYNTAX ERROR, shadow clones."""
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
from common.protocol import Snapshot
from game1.actions import ActionControls as A
from game1.app import Session
from game1.benoit import Benoit
from game1.bhutta import (Bhutta, SyntaxErrorBlast, BHUTTA_ATTACKS, COMBO, COMBO_WINDOW, SYNTAX_PROFILE,
                          SYNTAX_PROTECTED, SHADOW_SPAWN, CLONE_COUNT, CLONE_PROFILE, SHADOW_MAX_DAMAGE,
                          BHUTTA_SKILL_COOLDOWN_MS)
from game1.combat_rules import Reaction
from game1.menu_input import CONFIRM
from game1.professor import STANDING_HEIGHT
from game1.roster import ROSTER, SelectedArena

BHU = next(c for c in ROSTER if c.id == 'professor_bhutta')
BEN = next(c for c in ROSTER if c.id == 'professor_benoit')
OTHERS = [c for c in ROSTER if c is not BHU]
ASSETS = Path(__file__).resolve().parents[1] / 'assets' / 'bhutta'
SHADOW = ('Bhutta shadow sequence redesigned (SPECIAL_PRESENTATION.md, 2026-11-26): clones appear beside '
          'the opponent and strike in sequence; a missed/blocked first strike cancels the rest. '
          'Covered by test_bhutta_shadow_sequence.py')



class RecordingAudio:
    def __init__(self):
        self.played = []

    def play(self, name):
        self.played.append(name)


class Harness(unittest.TestCase):
    """A real Session (fixed step, presentation hold, health ledger) with a scripted opponent."""

    def setup_fight(self, player=BHU, opponent=BEN):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = next(i for i, c in enumerate(session.flow.roster) if c is player)
        session.flow.update(.01, {CONFIRM})
        session.flow.cpu = opponent
        session.start_fight()
        self.audio = RecordingAudio()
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

    def chain(self, presses, n=200):
        names, reactions = [], set()
        for i in range(n):
            self.frame(presses.get(i, A()))
            reactions.add(self.b.reaction)
            if self.a.attack and (not names or names[-1][0] != self.a.attack_id):
                names.append((self.a.attack_id, self.a.attack))
        return [name for _, name in names], reactions


# ---- 3. three-hit combo --------------------------------------------------------------------------
class ComboTests(Harness):
    FAST = {0: A(punch=True), 20: A(punch=True), 44: A(punch=True)}

    def test_specs_and_animations(self):
        self.assertEqual(COMBO, ('lpunch', 'rpunch', 'kick_finisher'))
        self.assertEqual(COMBO_WINDOW, .5)
        for name in ('lpunch', 'rpunch', 'kick_single'):
            self.assertEqual(BHUTTA_ATTACKS[name].profile.reaction, Reaction.HIT)        # no knockdown
        self.assertEqual(BHUTTA_ATTACKS['kick_finisher'].profile.reaction, Reaction.KNOCKDOWN)
        self.assertGreater(BHUTTA_ATTACKS['kick_finisher'].profile.push_speed, 200)    # backward + down

    def test_full_combo_knocks_down_both_directions(self):
        for a_x, b_x in ((560, 640), (720, 640)):
            with self.subTest(facing=1 if b_x > a_x else -1):
                self.setup_fight()
                self.place(a_x, b_x)
                facing, hp, bx = self.a.facing, self.hp2, self.b.x
                names, reactions = self.chain(self.FAST)
                self.assertEqual(names, list(COMBO))
                self.assertEqual(hp - self.hp2, sum(BHUTTA_ATTACKS[n].profile.damage for n in COMBO))
                self.assertIn('fall', reactions)
                self.assertIn('down', reactions)
                self.assertGreater((self.b.x - bx) * facing, 40)                         # knocked backward
                self.assertEqual(self.a.combo_completed, 1)
                self.assertEqual(self.a.combo_stage, 0)

    def test_single_punch_and_kick_never_knock_down(self):
        for presses in ({0: A(punch=True)}, {0: A(kick=True)}, {0: A(punch=True), 20: A(punch=True)}):
            with self.subTest(presses=sorted(presses)):
                self.setup_fight()
                self.place(560, 640)
                names, reactions = self.chain(presses, 120)
                self.assertNotIn('fall', reactions)
                self.assertNotIn('down', reactions)
                self.assertEqual(self.b.y, S.FLOOR)

    def test_window_expiry_resets(self):
        self.setup_fight()
        self.place(560, 640)
        late = int((BHUTTA_ATTACKS['lpunch'].startup + COMBO_WINDOW) / S.STEP) + 12
        names, _ = self.chain({0: A(punch=True), late: A(punch=True)}, late + 40)
        self.assertEqual(names, ['lpunch', 'lpunch'])

    def test_miss_resets(self):
        self.setup_fight()
        self.place(300, 900)
        hp = self.hp2
        names, _ = self.chain({0: A(punch=True), 50: A(punch=True), 100: A(punch=True)}, 150)
        self.assertEqual(names, ['lpunch', 'lpunch', 'lpunch'])                   # never advances
        self.assertEqual(self.hp2, hp)

    def test_block_resets_and_chips(self):
        self.setup_fight()
        self.place(560, 640)
        self.opponent_control = A(S.DOWN)                    # joystick / keyboard DOWN blocks
        self.frame(n=3)
        hp = self.hp2
        names, reactions = self.chain({0: A(punch=True), 50: A(punch=True), 100: A(punch=True)}, 150)
        self.assertEqual(names, ['lpunch', 'lpunch', 'lpunch'])
        self.assertEqual(hp - self.hp2, 3 * BHUTTA_ATTACKS['lpunch'].profile.chip)
        self.assertEqual(reactions, {''})

    def test_interruption_resets(self):
        self.setup_fight()
        self.place(560, 640)
        self.chain({0: A(punch=True)}, 18)
        self.assertEqual(self.a.combo_stage, 1)
        self.a.receive_hit(1, 'punch')
        self.frame()
        self.assertEqual(self.a.combo_stage, 0)

    def test_one_damage_per_attack(self):
        self.setup_fight()
        self.place(560, 640)
        hp = self.hp2
        self.chain({0: A(punch=True)}, 60)
        self.assertEqual(hp - self.hp2, BHUTTA_ATTACKS['lpunch'].profile.damage)

    def test_kick_button_finishes_inside_window(self):
        self.setup_fight()
        self.place(560, 640)
        names, reactions = self.chain({0: A(punch=True), 20: A(kick=True), 44: A(kick=True)})
        self.assertEqual(names, list(COMBO))
        self.assertIn('down', reactions)


# ---- 4. SYNTAX ERROR ------------------------------------------------------------------------------
class SyntaxTests(Harness):
    def cast(self, a_x=300, b_x=800):
        self.setup_fight()
        self.place(a_x, b_x)
        self.frame(A(skill=True))
        self.assertEqual(self.a.ability, 'syntax')
        return [e for e in self.arena.ability_objects if isinstance(e, SyntaxErrorBlast)][0]

    def test_sequence_hit_and_cooldown(self):
        for a_x, b_x in ((300, 800), (950, 450)):
            with self.subTest(a_x=a_x):
                effect = self.cast(a_x, b_x)
                self.assertAlmostEqual(self.a.skill_cooldown, BHUTTA_SKILL_COOLDOWN_MS / 1000, delta=.02)
                hp = self.hp2
                self.wait(lambda: effect.lock_x is not None)
                self.assertEqual(effect.lock_x, self.b.x)                      # warning near the opponent
                self.assertIn('syntax_alarm', self.audio.played)
                self.wait(lambda: effect.expired)
                self.assertEqual(effect.result, 'hit')
                self.assertEqual(hp - self.hp2, SYNTAX_PROFILE.damage)            # exactly once
                self.assertIn(self.b.reaction, ('fall', 'down', 'getup'))
                self.assertFalse([e for e in self.arena.ability_objects if isinstance(e, SyntaxErrorBlast)])
                self.assertFalse(self.a.ability)                               # back to the stance

    def test_dodge_by_walking_out(self):
        effect = self.cast(300, 800)
        hp = self.hp2
        self.wait(lambda: effect.lock_x is not None)
        self.frame(n=int(.1 / S.STEP))                                         # human reaction time
        self.opponent_control = A(S.RIGHT)
        self.wait(lambda: effect.expired)
        self.assertIsNone(effect.result)
        self.assertEqual(self.hp2, hp)

    def test_block_chips(self):
        effect = self.cast(300, 800)
        hp = self.hp2
        self.opponent_control = A(S.DOWN)
        self.wait(lambda: effect.expired)
        self.assertEqual(effect.result, 'blocked')
        self.assertEqual(hp - self.hp2, SYNTAX_PROFILE.chip)

    def test_protected_cast_then_open_recovery(self):
        self.cast(300, 800)
        self.assertFalse(self.a.hittable)
        self.assertFalse(self.a.receive_hit(1, 'punch'))                     # not cancelled by hits
        self.wait(lambda: self.a.ability_age >= SYNTAX_PROTECTED)
        self.assertFalse(self.a.protected_casting)
        x = self.a.x
        self.frame(A(S.RIGHT, punch=True), 10)
        self.assertEqual(self.a.x, x)                                          # no moving while casting
        self.assertFalse(self.a.attack)

    def test_ko_cancels_before_detonation_and_cleans_up(self):
        effect = self.cast(300, 800)
        self.frame(n=10)
        self.arena.reset()
        self.assertFalse(self.arena.ability_objects)
        self.assertTrue(effect.expired or effect not in self.arena.ability_objects)

    def test_warning_never_out_of_range(self):
        effect = self.cast(60, 1220)
        self.wait(lambda: effect.lock_x is not None)
        self.assertLessEqual(abs(effect.lock_x - self.a.x), 720)


# ---- 5. SHADOW CLONES ------------------------------------------------------------------------------
class CloneTests(Harness):
    def cast(self, a_x=300, b_x=800, player=BHU, opponent=BEN):
        self.setup_fight(player, opponent)
        self.place(a_x, b_x)
        bhutta = self.a if isinstance(self.a, Bhutta) else self.b
        bhutta.special_gauge = 100
        if bhutta is self.a:
            self.frame(A(special=True))
        else:
            self.opponent_control = A(special=True); self.frame(); self.opponent_control = A()
        self.assertEqual(bhutta.ability, 'shadow')
        return bhutta

    def test_requires_full_gauge(self):
        self.setup_fight()
        self.a.special_gauge = 99
        self.frame(A(special=True))
        self.assertFalse(self.a.ability)

    def test_cutin_freezes_opponent_then_clones_spawn(self):
        self.cast()
        self.assertTrue(self.arena.presentation_paused)
        b = (self.b.x, self.b.anim_time)
        self.opponent_control = A(S.LEFT, punch=True)
        self.frame(n=40)
        self.assertEqual((self.b.x, self.b.anim_time), b)                      # paused during the cut-in
        self.assertFalse(self.a.hittable)
        self.opponent_control = A()
        self.wait(lambda: not self.arena.presentation_paused)
        self.assertNotIn(0, self.arena.clone_managers)
        self.wait(lambda: 0 in self.arena.clone_managers)
        self.assertAlmostEqual(self.a.ability_age, SHADOW_SPAWN, delta=2 * S.STEP)
        self.assertEqual(len(self.arena.clone_managers[0].clones), CLONE_COUNT)

    @unittest.skip(SHADOW)
    def test_clones_are_independent_entities(self):
        bhutta = self.cast(300, 800)
        self.wait(lambda: 0 in self.arena.clone_managers)
        manager = self.arena.clone_managers[0]
        clones = manager.clones
        self.assertEqual(len({id(c) for c in clones}), CLONE_COUNT)
        self.assertEqual(len({round(c.x) for c in clones}), CLONE_COUNT)       # own positions
        self.assertEqual(len({c.delay for c in clones}), CLONE_COUNT)          # staggered starts
        self.wait(lambda: not bhutta.ability)
        start = bhutta.x
        positions, states = {c.slot: [] for c in clones}, {c.slot: [] for c in clones}
        attack_times = {}
        for i in range(int(4 / S.STEP)):
            self.frame(A(S.LEFT) if i < 40 else A())                            # the original walks away
            for c in clones:
                positions[c.slot].append(c.x)
                if not states[c.slot] or states[c.slot][-1] != c.state:
                    states[c.slot].append(c.state)
                if c.state == 'attack' and c.slot not in attack_times:
                    attack_times[c.slot] = i
            if 0 not in self.arena.clone_managers:
                break
        self.assertLess(bhutta.x, start - 40)                                   # Bhutta moves freely
        for slot in positions:
            self.assertGreater(positions[slot][-1], positions[slot][0] + 100)   # each ran to the target
            self.assertEqual(states[slot][-3:], ['recovery', 'disappear', 'gone'])
            self.assertIn('run', states[slot])
        self.assertEqual(len(set(attack_times.values())), CLONE_COUNT)         # staggered attacks
        self.assertNotIn(0, self.arena.clone_managers)                         # removed when done
        self.assertFalse(bhutta.special_locked)

    def test_each_clone_attacks_once_and_damage_is_capped(self):
        self.cast(300, 800)
        hp = self.hp2
        self.wait(lambda: 0 in self.arena.clone_managers)
        clones = self.arena.clone_managers[0].clones
        self.wait(lambda: 0 not in self.arena.clone_managers)
        self.assertTrue(all(c.attempted for c in clones))
        self.assertLessEqual(hp - self.hp2, SHADOW_MAX_DAMAGE)
        self.assertGreater(hp - self.hp2, 0)
        self.assertEqual((hp - self.hp2) % CLONE_PROFILE.damage, 0)

    @unittest.skip(SHADOW)
    def test_clones_chase_a_moving_target(self):
        self.cast(300, 700)
        self.wait(lambda: 0 in self.arena.clone_managers)
        self.wait(lambda: not self.arena.fighters[0].ability)
        self.opponent_control = A(S.RIGHT)
        clone = self.arena.clone_managers[0].clones[0]
        self.wait(lambda: clone.state in ('startup', 'attack', 'disappear', 'gone'))
        self.assertGreater(clone.x, 700)                                        # followed it right

    def test_clones_cannot_be_destroyed(self):                             # Task 17
        self.cast(300, 800)
        self.wait(lambda: 0 in self.arena.clone_managers)
        manager = self.arena.clone_managers[0]
        clone = manager.clones[0]
        self.wait(lambda: clone.alive)
        state = clone.state
        self.assertFalse(manager.hit(clone, ('test', 1)))
        self.assertFalse(manager.hit(clone, ('test', 2)))
        self.assertEqual(clone.hits, 0)
        self.assertEqual(clone.state, state)
        self.assertTrue(clone.alive)

    def test_walking_away_or_jumping_does_not_dodge(self):
        # 2026-12-02: the opening clone now tracks a moving target like the others did; before,
        # walking away or jumping made it whiff and cancelled the whole cast.
        for label, control in (('away', A(S.RIGHT)), ('jump', A(jump=True))):
            with self.subTest(label):
                self.cast(300, 640)
                hp = self.hp2
                self.opponent_control = control
                self.wait(lambda: 0 in self.arena.clone_managers)
                self.wait(lambda: 0 not in self.arena.clone_managers)
                self.assertEqual(hp - self.hp2, SHADOW_MAX_DAMAGE)

    def test_blocking_the_clones(self):
        # 2026-12-02 parry system: every clone strike must be parried with its own timed press.
        self.cast(300, 800)
        hp = self.hp2
        self.opponent_control = A(S.DOWN)                 # held guard: the clones get through
        self.wait(lambda: 0 in self.arena.clone_managers)
        self.wait(lambda: 0 not in self.arena.clone_managers)
        self.assertGreater(hp - self.hp2, CLONE_COUNT * CLONE_PROFILE.chip)

    def test_parrying_every_clone_strike(self):
        self.cast(300, 800)
        hp = self.hp2
        self.opponent_control = A()
        self.wait(lambda: 0 in self.arena.clone_managers)
        for _ in range(4000):
            if 0 not in self.arena.clone_managers:
                break
            self.b.guard_press_age = 0.0                 # a perfectly timed fresh press every hit
            self.frame()
        self.assertEqual(self.hp2, hp)

    def test_no_second_squad_and_round_reset_clears(self):
        bhutta = self.cast(300, 800)
        self.wait(lambda: not bhutta.ability)
        bhutta.special_gauge = 100
        self.frame(); self.frame(A(special=True))
        self.assertFalse(bhutta.ability)                                       # squad still active
        self.arena.reset()
        self.assertFalse(self.arena.clone_managers)
        self.assertFalse(self.arena.ability_objects)

    def test_bhutta_ko_removes_clones(self):
        bhutta = self.cast(300, 800)
        self.wait(lambda: 0 in self.arena.clone_managers)
        bhutta.alive = False
        self.arena.advance_clones(S.STEP)
        self.assertFalse(self.arena.clone_managers)

    def test_clone_ko_waits_for_clones(self):
        self.cast(300, 800)
        self.wait(lambda: 0 in self.arena.clone_managers)
        self.assertFalse(self.arena.ko_settled((False, True)))

    def test_player_two_and_no_frozen_fighters(self):
        bhutta = self.cast(450, 900, player=BEN, opponent=BHU)
        self.assertIs(bhutta, self.b)
        hp = self.hp1
        self.wait(lambda: 1 in self.arena.clone_managers)
        self.wait(lambda: 1 not in self.arena.clone_managers)
        self.assertGreater(hp - self.hp1, 0)
        self.assertLessEqual(hp - self.hp1, SHADOW_MAX_DAMAGE)
        self.wait(lambda: not self.a.reaction)
        self.assertFalse(self.arena.presentation_paused)
        x = self.a.x
        self.frame(A(S.LEFT), 10)
        self.assertNotEqual(self.a.x, x)
        self.assertFalse(bhutta.ability)


# ---- generic reactions (kept from the original suite) -------------------------------------------
class ReactionTests(unittest.TestCase):
    def test_both_professors_fall_lie_get_up(self):
        for factory in (Bhutta, Benoit):
            f = factory(600, 1); opponent = Benoit(900, -1)
            self.assertTrue(f.receive_hit(-1, 'special'))
            seen = set()
            for _ in range(160):
                seen.add(f.reaction)
                f.update(S.STEP, A(), opponent)
            self.assertTrue({'fall', 'down', 'getup', ''} <= seen)
            self.assertEqual(f.y, S.FLOOR)

    def test_block_remains_standing(self):
        for factory in (Bhutta, Benoit):
            f = factory(600, 1); f.receive_hit(-1, 'kick', blocked=True)
            self.assertFalse(f.reaction)
            self.assertEqual(f.y, S.FLOOR)

    def test_simultaneous_punches_trade(self):
        authority = LocalAuthority(round_timer=False); authority.start(); authority.advance(3)
        arena = SelectedArena((BHU, BEN)); arena.synchronize(authority.snapshot)
        a, b = arena.fighters; a.x = 600; b.x = 680
        arena.step(S.STEP, [A(punch=True), A(punch=True)], authority.snapshot)
        for _ in range(20):
            arena.step(S.STEP, [A(), A()], authority.snapshot)
            if a.reaction and b.reaction:
                break
        self.assertTrue(a.reaction); self.assertTrue(b.reaction)


# ---- 2/8. assets, scale, alignment, flipping -------------------------------------------------------
class AssetTests(unittest.TestCase):
    def test_every_supplied_animation_present_and_old_atlas_retired(self):
        meta = json.loads((ASSETS / 'animation_metadata.json').read_text())
        self.assertEqual(len(meta['animations']), 43)
        for name, entry in meta['animations'].items():
            for frame in entry['frames']:
                self.assertTrue((ASSETS / frame['file']).is_file(), frame['file'])
        self.assertFalse((ASSETS / 'fighter.png').exists())
        self.assertFalse((ASSETS / 'animations.json').exists())
        self.assertIsNone(BHU.sprite_sheet)
        self.assertEqual(STANDING_HEIGHT, 162)


@unittest.skipIf(pg is None, 'pygame not installed')
class VisualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init()
        pg.display.set_mode((S.WIDTH, S.HEIGHT))
        from game1.renderer import Renderer
        cls.renderer = Renderer()
        cls.renderer.set_characters((BHU, BEN))
        cls.visual = cls.renderer.visuals['professor_bhutta']
        cls.canvas = pg.Surface((S.WIDTH, S.HEIGHT))

    def test_all_animations_loaded_with_common_scale_and_anchor(self):
        from game1.bhutta_visuals import CHARACTER, CLONES, SCALE
        lib = self.visual.lib
        for name in ['character/' + n for n in CHARACTER] + ['clones/' + n for n in CLONES]:
            frames, anchor = lib.frames[name]
            self.assertTrue(frames, name)
            self.assertAlmostEqual(anchor[0], 384 * SCALE, places=3)
            self.assertAlmostEqual(anchor[1], 600 * SCALE, places=3)
        image, anchor = lib.get('character/idle', 0)
        box = image.get_bounding_rect(min_alpha=128)
        self.assertAlmostEqual(box.height, 162, delta=4)                  # 550 px -> 162 px
        self.assertAlmostEqual(box.bottom, anchor[1], delta=2)            # feet on the ground line

    def test_flipping_mirrors_anchor_but_not_text(self):
        lib = self.visual.lib
        right, a1 = lib.get('character/attack_1_left_punch', 3, 1)
        left, a2 = lib.get('character/attack_1_left_punch', 3, -1)
        self.assertAlmostEqual(a1[0] + a2[0], right.get_width(), places=3)
        self.assertGreater(right.get_bounding_rect().right - a1[0], a1[0] - right.get_bounding_rect().left)
        self.assertIs(lib.get('vfx/syntax_error_warning', 1, -1)[0], lib.get('vfx/syntax_error_warning', 1, 1)[0])
        self.assertIs(lib.get('vfx/programming_code', 2, -1)[0], lib.get('vfx/programming_code', 2, 1)[0])

    def test_state_to_animation_mapping(self):
        f = Bhutta(600, 1)
        v = self.visual
        cases = []
        f.attack, f.age = 'lpunch', .12; cases.append(('character/attack_1_left_punch', 3))
        f.attack, f.age = 'rpunch', .12; cases.append(('character/attack_2_right_punch', 3))
        f.attack, f.age = 'kick_finisher', .18; cases.append(('character/attack_3_kick', 2))
        f.attack = ''
        for (name, index), attack, age in zip(cases, ('lpunch', 'rpunch', 'kick_finisher'), (.12, .12, .18)):
            f.attack, f.age = attack, age
            self.assertEqual(v.frame_index(f, 100, 1), (name, index))
        f.attack = ''
        f.ability, f.ability_age = 'syntax', .5
        self.assertEqual(v.frame_index(f, 100, 1), ('character/skill_syntax_error', 6))
        f.ability, f.ability_age = 'shadow', .25
        self.assertEqual(v.frame_index(f, 100, 1), ('character/ultimate_activation', 2))
        f.ability, f.ability_age = 'shadow', .8
        self.assertEqual(v.frame_index(f, 100, 1)[0], 'character/ultimate_recovery')
        f.ability = ''
        f.reaction, f.reaction_age, f.reaction_duration = 'hit', .05, .2
        self.assertEqual(v.frame_index(f, 100, 1)[0], 'character/hit_light')
        f.reaction_duration = .4
        self.assertEqual(v.frame_index(f, 100, 1)[0], 'character/hit_heavy')
        f.reaction = 'fall'
        self.assertEqual(v.frame_index(f, 100, 1)[0], 'character/knockback')
        f.reaction, f.reaction_age = 'down', .1
        self.assertEqual(v.frame_index(f, 100, 1)[0], 'character/knockdown')
        f.reaction_age = .5
        self.assertEqual(v.frame_index(f, 100, 1)[0], 'character/grounded')
        f.reaction = 'getup'
        self.assertEqual(v.frame_index(f, 100, 1)[0], 'character/getup')
        f.reaction = ''
        self.assertEqual(v.frame_index(f, 100, 1, True)[0], 'character/victory')
        self.assertEqual(v.frame_index(f, 0, 9)[0], 'character/defeat')
        f.moving = f.facing
        self.assertEqual(v.frame_index(f, 100, 2)[0], 'character/walk_forward')
        f.moving = -f.facing
        self.assertEqual(v.frame_index(f, 100, 2)[0], 'character/walk_backward')

    def test_full_fight_renders_every_phase_both_directions(self):
        for facing in (1, -1):
            arena = SelectedArena((BHU, BEN))
            snap = Snapshot(state=S.FIGHT, round_id=1, hp1=100, hp2=100)
            arena.synchronize(snap)
            a, b = arena.fighters
            a.x, b.x = (330, 800) if facing > 0 else (950, 450)
            a.special_gauge = 100
            elapsed = 0.0
            for i in range(int(8 / S.STEP)):
                elapsed += S.STEP
                if arena.presentation_paused:
                    arena.advance_presentation(S.STEP)
                else:
                    c = A(special=True) if i == 0 else A(skill=True) if i == 600 else \
                        A(jump=True) if i == 820 else A(S.DOWN) if 880 < i < 900 else \
                        A(punch=True) if i % 25 == 0 else A()
                    arena.step(S.STEP, [c, A()], snap)
                    arena.fx.advance(S.STEP)
                if i % 4 == 0:
                    self.renderer.draw(self.canvas, arena, snap, elapsed, 'keyboard', '', False)
            self.assertFalse(arena.clone_managers)


if __name__ == '__main__':
    unittest.main()
