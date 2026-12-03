"""Task 2: Training Mode flow, dummy and session isolation (items 16-29, 35)."""
import random
import unittest
from dataclasses import replace
from common import settings as S
from common.authority import LocalAuthority
from common.input_manager import Controls
from common.protocol import Snapshot
from game1 import flow as F
from game1.actions import ActionControls
from game1.app import Session
from game1.benoit import Benoit
from game1.bhutta import Bhutta
from game1.cinematics import profile_for
from game1.combat_rules import AbilitySpec
from game1.menu_input import CONFIRM, BACK, MENU_DOWN, MENU_UP
from game1.professor import ProfessorFighter
from game1.roster import ROSTER, Character, SelectedArena, register_cinematics
from game1.training import (TrainingArena, TrainingDummy, TRAINING_SNAPSHOT, DUMMY_X, HoldChord,
                            MaskEdges, PAUSE_HOLD_SECONDS)
from game1.impact_fx import NORMAL, SKILL, SPECIAL

BEN = next(c for c in ROSTER if c.factory is Benoit)
BHU = next(c for c in ROSTER if c.factory is Bhutta)


class SilentAudio:
    def play(self, name): pass


def menu_to_training(session, character):
    flow = session.flow
    assert flow.state == F.MAIN_MENU
    flow.update(.01, {MENU_DOWN})
    assert flow.update(.01, {CONFIRM}) == 'selection'
    session.selection()
    flow.index = next(i for i, c in enumerate(flow.roster) if c.id == character.id)
    assert flow.update(.01, {CONFIRM}) == 'confirm'
    intent = None
    for _ in range(10):
        intent = flow.update(.1, set())
        if intent: break
    assert intent == 'training', intent
    session.start_training()


def training_session(character=BEN):
    session = Session(LocalAuthority(round_timer=False), main_menu=True)
    menu_to_training(session, character)
    session.block_controls = False
    return session


def frame(session, control=None, n=1):
    for _ in range(n):
        session.simulate(S.STEP, S.STEP, control or ActionControls(), True, SilentAudio())


def skip_presentation(session):
    for _ in range(400):
        if not session.arena.presentation_paused: return
        frame(session)


class MenuFlowTests(unittest.TestCase):
    def test_main_menu_reaches_training_and_versus(self):               # items 16, 17
        flow = F.Flow(main_menu=True)
        self.assertEqual(flow.state, F.MAIN_MENU)
        self.assertEqual(flow.update(.01, {MENU_DOWN}), 'navigate')
        self.assertEqual(flow.update(.01, {CONFIRM}), 'selection')
        self.assertEqual((flow.state, flow.mode), (F.CHARACTER_SELECT, F.TRAINING_MODE))
        flow.update(.01, {CONFIRM})
        self.assertIsNone(flow.cpu)                                      # no CPU opponent roll
        self.assertEqual(flow.update(.5, set()), 'training')
        self.assertEqual(flow.state, F.TRAINING)
        flow = F.Flow(main_menu=True)
        self.assertEqual(flow.update(.01, {CONFIRM}), 'selection')
        self.assertEqual(flow.mode, F.VERSUS_MODE)
        flow.update(.01, {CONFIRM}); self.assertEqual(flow.update(.7, set()), 'vs')

    def test_back_and_exit_prompt(self):
        flow = F.Flow(main_menu=True)
        flow.update(.01, {CONFIRM})
        self.assertEqual(flow.update(.01, {BACK}), 'menu')             # select -> main menu
        flow.to_main_menu()
        flow.update(.01, {BACK}); self.assertTrue(flow.exit_prompt)
        self.assertEqual(flow.update(.01, {BACK}), 'cancel'); self.assertFalse(flow.exit_prompt)
        flow.update(.01, {MENU_UP}); self.assertEqual(F.MENU_ITEMS[flow.menu_index][1], 'exit')
        flow.update(.01, {CONFIRM}); self.assertEqual(flow.update(.01, {CONFIRM}), 'exit')

    def test_legacy_flow_without_menu_is_unchanged(self):
        flow = F.Flow()
        self.assertEqual(flow.state, F.CHARACTER_SELECT)
        flow.update(.01, {BACK}); self.assertTrue(flow.exit_prompt)

    def test_pause_menu_items(self):
        flow = F.Flow(main_menu=True); flow.mode = F.TRAINING_MODE; flow.enter_training()
        self.assertIsNone(flow.update(.01, {CONFIRM}))                  # gameplay buttons ignored
        self.assertTrue(flow.open_pause()); self.assertFalse(flow.open_pause())
        self.assertEqual(flow.update(.01, {BACK}), 'resume'); self.assertFalse(flow.paused)
        flow.open_pause(); flow.update(.01, {MENU_DOWN})
        self.assertEqual(flow.update(.01, {CONFIRM}), 'selection')
        self.assertEqual((flow.state, flow.mode), (F.CHARACTER_SELECT, F.TRAINING_MODE))
        flow.enter_training(); flow.open_pause(); flow.update(.01, {MENU_UP})
        self.assertEqual(flow.update(.01, {CONFIRM}), 'menu')
        self.assertEqual(flow.state, F.MAIN_MENU)

    def test_every_enabled_roster_character_can_train(self):              # item 18
        for character in [c for c in ROSTER if c.enabled]:
            with self.subTest(character=character.id):
                session = training_session(character)
                self.assertIsInstance(session.arena, TrainingArena)
                self.assertIsInstance(session.arena.fighters[0], character.factory)
                self.assertIsInstance(session.arena.fighters[1], TrainingDummy)


class DummyTests(unittest.TestCase):
    def test_normal_skill_special_reach_dummy(self):                     # items 19-22, 27
        session = training_session(BEN)
        arena = session.arena; player, dummy = arena.fighters
        self.assertAlmostEqual(dummy.x, S.WIDTH * 2 / 3)
        player.x = dummy.x - 100
        frame(session, ActionControls(punch=True)); frame(session, n=100)        # past the 0.5 s combo window
        self.assertEqual((arena.stats.last_damage, arena.stats.last_tier), (6, NORMAL))   # Task 14: left punch
        frame(session, ActionControls(kick=True)); frame(session, n=80)
        self.assertEqual(arena.stats.last_damage, 10)                         # ordinary kick (combo convention)
        self.assertFalse(dummy.reaction)                                  # never knocked down
        player.x = dummy.x - 400
        frame(session, ActionControls(skill=True)); frame(session, n=400)
        # BICYCLE RUSH (2026-11-26): passes 6 + 6 + 8; the third pass is the skill-tier knockdown.
        self.assertEqual((arena.stats.last_damage, arena.stats.last_tier), (8, SKILL))
        player.special_gauge = 100
        frame(session, ActionControls(special=True))
        self.assertEqual(arena.cinematics.active.profile.ability_title, 'TRIPLE ORBITAL STRIKE')
        skip_presentation(session)
        damages = []
        for _ in range(600):                                              # three auto-locked strikes
            frame(session)
            if arena.stats.last_tier == SPECIAL and (not damages or arena.stats.total != damages[-1][1]):
                damages.append((arena.stats.last_damage, arena.stats.total))
            if not player.ability: break
        self.assertEqual([d for d, _ in damages], [9, 11, 16])
        self.assertEqual((dummy.x, dummy.y), (DUMMY_X, S.FLOOR))         # anchored
        self.assertTrue(dummy.reacting)
        frame(session, n=300)
        self.assertFalse(player.ability); self.assertTrue(player.can_act)

    def test_dummy_never_attacks_moves_or_dies(self):                     # items 22-24
        session = training_session(BHU)
        arena = session.arena; player, dummy = arena.fighters
        rng = random.Random(4)
        before = session.authority.snapshot
        for i in range(120 * 30):
            mask = rng.choice((0, S.LEFT, S.RIGHT, S.BLOCK, S.DOWN))
            control = ActionControls(mask, i % 90 == 0, i % 13 == 0, i % 29 == 0, i % 240 == 0, i % 61 == 0)
            frame(session, control)
            self.assertEqual((dummy.x, dummy.y, dummy.attack, dummy.active), (DUMMY_X, S.FLOOR, '', False))
            self.assertFalse(player.reaction)                              # the player is never hit
            self.assertTrue(dummy.alive)
        self.assertGreater(arena.stats.total, 0)
        self.assertEqual(session.authority.snapshot, before)               # no HP/round/winner change
        self.assertEqual(session.flow.state, F.TRAINING)

    def test_bhutta_clone_transformation_and_clone_hits(self):           # item 28
        session = training_session(BHU)
        arena = session.arena; player, dummy = arena.fighters
        player.x = 600; player.special_gauge = 100
        frame(session, ActionControls(special=True))
        self.assertEqual(arena.cinematics.active.profile.ability_title, 'SHADOW CLONES')
        skip_presentation(session)
        # The shadow sequence (2026-11-26) adds presentation hit-stops, so wait for the protected
        # activation to end instead of counting a fixed 1.0 s of steps.
        for _ in range(int(3 / S.STEP)):
            frame(session)
            if not player.protected_casting: break
        self.assertEqual(len(arena.clone_managers[0].clones), 4)
        self.assertFalse(player.protected_casting)
        hits = dummy.hits_taken
        for _ in range(int(4 / S.STEP)):                                   # the clones run in and strike
            frame(session)
            if 0 not in arena.clone_managers: break
        self.assertGreater(dummy.hits_taken, hits)                         # independent clones hit the dummy
        from game1.bhutta import CLONE_PROFILE
        self.assertEqual(arena.stats.last_damage, CLONE_PROFILE.damage)    # one clone strike
        self.assertNotIn(0, arena.clone_managers)                          # every clone dissolved

    def test_training_never_sends_hits_to_fpga(self):
        class Board:
            def __init__(self): self.session = 3; self.snapshot = Snapshot(linked=True); self.sent = []
            def close(self): pass
            def hits(self, a, b): self.sent.append((a, b))
        session = Session(Board(), 'fpga', Board, main_menu=True)
        menu_to_training(session, BEN)
        session.block_controls = False
        arena = session.arena; arena.fighters[0].x = DUMMY_X - 100
        for i in range(600):
            frame(session, ActionControls(punch=i % 30 == 0))
        self.assertGreater(arena.stats.hits, 5)
        self.assertEqual(session.authority.sent, [])
        self.assertFalse(session.synchronize())


class SessionIsolationTests(unittest.TestCase):
    def test_exit_to_menu_and_back_to_versus_is_clean(self):            # items 25, 26
        session = training_session(BEN)
        arena = session.arena
        arena.fighters[0].special_gauge = 100
        frame(session, ActionControls(special=True))
        self.assertTrue(arena.cinematics.active)
        session.flow.open_pause(); frame(session, ActionControls(punch=True))
        self.assertEqual(session.flow.update(.01, {MENU_UP}), 'navigate')
        self.assertEqual(session.flow.update(.01, {CONFIRM}), 'menu')
        session.main_menu()
        self.assertIsNone(session.arena)
        self.assertEqual(session.flow.state, F.MAIN_MENU)
        self.assertFalse(any((session.pending.mask, session.pending.punch, session.pending.special)))
        session.flow.menu_index = 0                                       # VERSUS
        session.flow.update(.01, {CONFIRM}); session.selection()
        self.assertEqual(session.flow.mode, F.VERSUS_MODE)
        session.flow.update(.01, {CONFIRM}); session.flow.update(.7, set())
        session.start_fight()
        self.assertIsInstance(session.arena, SelectedArena)
        self.assertNotIsInstance(session.arena, TrainingArena)
        self.assertFalse(session.arena.fx.bursts or session.arena.cinematics.queue)
        self.assertEqual(session.arena.fighters[0].special_gauge, 0)
        session.authority.advance(3); session.block_controls = False
        for _ in range(120 * 6): frame(session)
        self.assertIn(session.flow.state, (F.FIGHT, F.ROUND_OVER, F.MATCH_OVER))
        self.assertLess(session.authority.snapshot.hp1, 100)               # versus damage still delivered

    def test_pause_freezes_training(self):
        session = training_session(BEN)
        player = session.arena.fighters[0]
        session.flow.open_pause()
        x = player.x
        frame(session, ActionControls(S.RIGHT), 60)
        self.assertEqual(player.x, x)
        self.assertEqual(session.flow.update(.01, {BACK}), 'resume')
        for _ in range(60):                             # barrier: held input ignored until released
            session.simulate(S.STEP, S.STEP, ActionControls(S.RIGHT), False, SilentAudio())
        self.assertEqual(player.x, x)
        frame(session, ActionControls(), 1)             # neutral release
        frame(session, ActionControls(S.RIGHT), 60)
        self.assertGreater(player.x, x)


class HardwareInputTests(unittest.TestCase):
    def test_hold_chord_requires_hold_and_release(self):
        chord = HoldChord()
        steps = int(PAUSE_HOLD_SECONDS / S.STEP)
        fired = [chord.update(S.BLOCK | S.UP, S.STEP) for _ in range(steps + 5)]
        self.assertEqual(fired.count(True), 1)
        self.assertFalse(chord.update(S.BLOCK | S.UP, S.STEP))
        self.assertFalse(any(chord.update(S.BLOCK, S.STEP) for _ in range(200)))   # block alone: never
        chord.update(0, S.STEP)
        self.assertEqual([chord.update(S.BLOCK | S.UP, S.STEP) for _ in range(steps + 2)].count(True), 1)

    def test_mask_edges_from_idle_board_bitmap(self):
        edges = MaskEdges()
        c = edges.apply(Controls(S.PUNCH))
        self.assertTrue(c.punch)
        self.assertFalse(edges.apply(Controls(S.PUNCH)).punch)               # held, no repeat
        c = edges.apply(Controls(S.UP | S.KICK))
        self.assertTrue(c.jump and c.kick and not c.punch)
        self.assertEqual(c.mask, S.UP | S.KICK)


class FutureCharacterTests(unittest.TestCase):                          # item 29
    def test_new_roster_entry_needs_no_menu_or_cutin_engine_changes(self):
        class Newcomer(ProfessorFighter):
            character_id = 'future_professor'
            skill_label = 'TEST'
            special_spec = AbilitySpec('future_special', .6, category='special', gauge_cost=100,
                                       protected_until=.6, anchor_body=True)
        newcomer = Character('future_professor', 'PROFESSOR FUTURE', '', '', factory=Newcomer,
                             accent=(120, 255, 140))
        register_cinematics((newcomer,))
        profile = profile_for('future_professor')
        self.assertEqual((profile.display_name, profile.ability_title), ('PROFESSOR FUTURE', 'FUTURE SPECIAL'))
        roster = tuple(ROSTER) + (newcomer,)
        flow = F.Flow(characters=roster, main_menu=True)
        flow.update(.01, {MENU_DOWN}); flow.update(.01, {CONFIRM})
        flow.index = len(roster) - 1
        flow.update(.01, {CONFIRM}); self.assertEqual(flow.update(.5, set()), 'training')
        arena = TrainingArena(flow.player)
        arena.fighters[0].special_gauge = 100
        arena.step(S.STEP, [ActionControls(special=True), ActionControls()])
        self.assertEqual(arena.cinematics.active.profile.character_id, 'future_professor')


from game1.deokho_commands import WRONG_ANSWER_MAX


class StuckStateTests(unittest.TestCase):                              # item 35
    def test_long_random_play_never_leaves_anyone_stuck(self):
        for player in (BEN, BHU):
            with self.subTest(player=player.id):
                session = Session(LocalAuthority(round_timer=False))
                session.flow.index = next(i for i, c in enumerate(session.flow.roster) if c is player)
                session.flow.update(.01, {CONFIRM}); session.start_fight()
                session.authority.advance(3); session.synchronize(); session.block_controls = False
                rng = random.Random(9)
                protected = reacting = held = 0
                long_hold = long_cast = False     # current run is Deokho's WRONG ANSWER
                cutins = set()
                for i in range(120 * 40):
                    if session.flow.state != F.FIGHT:
                        session.authority.start(); session.authority.advance(3); session.synchronize()
                        session.block_controls = False
                    a = session.arena.fighters[0]
                    a.special_gauge = max(a.special_gauge, 100 if i % 700 == 0 else 0)
                    mask = rng.choice((0, S.LEFT, S.RIGHT, S.BLOCK))
                    frame(session, ActionControls(mask, i % 77 == 0, i % 11 == 0, i % 23 == 0, i % 400 == 0, 1 <= i % 700 <= 60))
                    if session.arena.cinematics.active is not None:
                        cutins.add(id(session.arena.cinematics.active))
                    for f in session.arena.fighters:
                        self.assertFalse(f.protected_casting and not f.ability)
                    # Count simulated time only: presentation holds (cut-ins, sequences, hit-stop)
                    # freeze every timer, and two professors' protected casts may now overlap in
                    # the longer 200-HP rounds without anyone being stuck.
                    if not session.arena.presentation_paused:
                        casting = any(f.protected_casting for f in session.arena.fighters)
                        protected = protected + 1 if casting else 0
                        asking = any(getattr(f, 'ability', '') == 'wrong_answer' for f in session.arena.fighters)
                        long_cast = (long_cast or asking) if casting else False
                    # Task 17: time spent inside an opponent's scripted hold (a carry: Bellows'
                    # sonic pin, Deokho's dragon, Junho's Hydro Prison) is bounded separately -
                    # a normal hit right before such a hold no longer counts as being "stuck".
                    # Like `protected`, a reaction frozen by a presentation hold (an opponent's
                    # cut-in / frozen-world sequence starting mid-stagger) is not simulated time.
                    if not session.arena.presentation_paused:
                        scripted = getattr(a, 'carry', None) is not None or getattr(a, 'combo_lock', None) is not None
                        held = held + 1 if scripted else 0
                        lock = getattr(a, 'combo_lock', None)
                        interrogated = isinstance(lock, tuple) and lock[:1] == ('wrong_answer',)
                        long_hold = (long_hold or interrogated) if scripted else False
                        reacting = reacting + 1 if a.reaction and not scripted else 0
                    # Deokho's WRONG ANSWER holds the defender on purpose through the question,
                    # the 3 s answer window, the branch (push-ups) and the stamp: bounded by its
                    # own cast length.  Every other scripted hold stays under 4 s.  The kind is
                    # remembered for the whole run, because the stamp's hit-stop freezes the count
                    # on the very step the hold is released.
                    self.assertLess(held, int((WRONG_ANSWER_MAX if long_hold else 4.0) / S.STEP))
                    # Deokho is protected for his whole WRONG ANSWER (same bound as the hold above).
                    self.assertLess(protected, int((WRONG_ANSWER_MAX if long_cast else 4.0) / S.STEP))
                    self.assertLess(reacting, int(2.5 / S.STEP))
                self.assertGreaterEqual(len(cutins), 1)


if __name__ == '__main__':
    unittest.main()
