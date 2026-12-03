"""Task 2: reusable special-ability cut-ins and the presentation pause (items 8-15)."""
import unittest
from common import settings as S
from common.authority import LocalAuthority
from game1.actions import ActionControls
from game1.app import Session
from game1.benoit import Benoit, BENOIT_LASER_TOTAL_SECONDS
from game1.bhutta import Bhutta, SHADOW_SPAWN
from game1.cinematics import (CinematicProfile, CinematicDirector, MIN_SECONDS, MAX_SECONDS,
                              PAUSE, OVERLAY, profile_for, register)
from game1.combat import deliver_events
from game1.roster import ROSTER, SelectedArena

BEN = next(c for c in ROSTER if c.factory is Benoit)
BHU = next(c for c in ROSTER if c.factory is Bhutta)


class SilentAudio:
    def play(self, name): pass


def fight_session(player):
    session = Session(LocalAuthority(round_timer=False))
    session.flow.index = next(i for i, c in enumerate(session.flow.roster) if c is player)
    session.flow.update(.01, {'confirm'})
    session.start_fight()
    session.authority.advance(3); session.synchronize()
    session.block_controls = False
    session.computer.decide = lambda *args, **kw: ActionControls()   # deterministic opponent
    return session


def frame(session, control=None, n=1):
    for _ in range(n):
        session.simulate(S.STEP, S.STEP, control or ActionControls(), True, SilentAudio())


class ProfileTests(unittest.TestCase):
    def test_roster_profiles(self):                                   # items 8, 9
        ben, bhu = profile_for('professor_benoit'), profile_for('professor_bhutta')
        self.assertEqual((ben.display_name, ben.ability_title, ben.theme), ('PROFESSOR BENOIT', 'TRIPLE ORBITAL STRIKE', 'satellite'))
        self.assertEqual((bhu.display_name, bhu.ability_title, bhu.theme), ('PROFESSOR BHUTTA', 'SHADOW CLONES', 'shadow'))
        for p in (ben, bhu):
            self.assertTrue(MIN_SECONDS <= p.duration <= MAX_SECONDS)
            self.assertEqual(p.policy, PAUSE)
            self.assertTrue(p.portrait.endswith('.png'))              # existing VS portrait reused

    def test_profile_validation(self):
        with self.assertRaises(ValueError):
            CinematicProfile('x', 'X', 'T', duration=1.5)
        with self.assertRaises(ValueError):
            CinematicProfile('x', 'X', 'T', face_box=(.8, 0, .5, .5))
        with self.assertRaises(ValueError):
            CinematicProfile('x', 'X', '')


class ActivationTests(unittest.TestCase):
    def arena(self, pair=(BEN, BHU)):
        auth = LocalAuthority(round_timer=False); auth.start(); auth.advance(3)
        arena = SelectedArena(pair); arena.synchronize(auth.snapshot)
        return auth, arena

    def test_cutin_only_on_validated_special(self):                  # item 10
        auth, arena = self.arena()
        a, b = arena.fighters
        arena.step(S.STEP, [ActionControls(special=True), ActionControls()], auth.snapshot)
        self.assertIsNone(arena.cinematics.active)                     # no gauge: rejected
        arena.step(S.STEP, [ActionControls(skill=True), ActionControls()], auth.snapshot)
        self.assertEqual(a.ability, 'bicycle')
        self.assertIsNone(arena.cinematics.active)                     # skills never get a cut-in
        auth, arena = self.arena(); a, b = arena.fighters
        a.special_gauge = 100; a.stun = .5                            # cannot act: rejected
        arena.step(S.STEP, [ActionControls(special=True), ActionControls()], auth.snapshot)
        self.assertFalse(a.ability); self.assertIsNone(arena.cinematics.active)

    def test_cutin_never_duplicates(self):                            # item 11
        auth, arena = self.arena()
        a, b = arena.fighters; a.special_gauge = 100
        arena.step(S.STEP, [ActionControls(special=True), ActionControls()], auth.snapshot)
        for _ in range(30):
            arena.step(S.STEP, [ActionControls(special=True), ActionControls()], auth.snapshot)
        self.assertEqual(arena.cinematics.played, 1)
        self.assertLessEqual(len(arena.cinematics.queue), 1)

    def test_both_professors_and_cpu_cast_get_cutins(self):
        for pair, owner in (((BEN, BHU), 0), ((BHU, BEN), 0), ((BEN, BHU), 1)):
            auth, arena = self.arena(pair)
            caster = arena.fighters[owner]; caster.special_gauge = 100
            controls = [ActionControls(), ActionControls()]; controls[owner] = ActionControls(special=True)
            arena.step(S.STEP, controls, auth.snapshot)
            cut = arena.cinematics.active
            self.assertEqual((cut.owner, cut.profile.character_id), (owner, caster.character_id))

    def test_overlay_policy_does_not_block(self):
        director = CinematicDirector()
        fighter = Benoit(300, 1)
        register(CinematicProfile('overlay_test', 'O', 'T', policy=OVERLAY))
        fighter.character_id = 'overlay_test'; fighter.special_gauge = 100
        fighter.begin_ability(fighter.special_spec, Bhutta(900, -1))
        cut = director.observe(0, fighter)
        self.assertFalse(director.blocking)
        director.advance(cut.duration)
        self.assertIsNone(director.active)


class PresentationPauseTests(unittest.TestCase):
    def run_cutin(self, session, control=None):
        arena = session.arena
        held = 0
        while arena.cinematics.active is not None:
            frame(session, control); held += 1
            self.assertLess(held, 200)
        return held

    def test_benoit_cutin_pauses_without_cancelling_or_desyncing(self):   # items 8, 12-15
        session = fight_session(BEN)
        arena = session.arena; a, b = arena.fighters
        a.special_gauge = 100; b.skill_cooldown = 2.0
        frame(session, ActionControls(special=True))
        cut = arena.cinematics.active
        self.assertIsNotNone(cut)
        self.assertEqual(cut.profile.ability_title, 'TRIPLE ORBITAL STRIKE')
        self.assertTrue(a.protected_casting)
        snapshot = (a.ability, a.ability_age, b.skill_cooldown, b.x, a.x, arena.orbitals[0].age)
        # Mash attacks during the cut-in: discarded, never buffered.
        held = 0
        while arena.cinematics.active is not None:
            frame(session, ActionControls(S.RIGHT, punch=True, kick=True, skill=True)); held += 1
            self.assertEqual((a.ability, a.ability_age, b.skill_cooldown, b.x, a.x, arena.orbitals[0].age), snapshot)
            self.assertTrue(a.protected_casting)
        self.assertAlmostEqual(held * S.STEP, cut.duration, delta=S.STEP * 1.5)
        self.assertFalse(session.pending.punch or session.pending.kick or session.pending.skill)
        # Task 14: no manual aim - a held direction never moves a strike or Benoit.
        x = a.x
        frame(session, ActionControls(S.RIGHT), 20)
        self.assertEqual(a.x, x)
        self.assertEqual(a.ability, 'orbital')
        for _ in range(600):
            if not a.ability: break
            frame(session)
        self.assertFalse(a.protected_casting)
        self.assertFalse(a.ability)
        self.assertTrue(a.can_act)
        frame(session, ActionControls(punch=True))
        self.assertEqual(a.attack, 'lpunch')                          # normal control returned (combo start)

    def test_protected_interval_unchanged_in_simulated_time(self):    # item 13, 14
        for character, spec_seconds in ((BEN, BENOIT_LASER_TOTAL_SECONDS), (BHU, Bhutta.special_spec.protected_until)):
            with self.subTest(character=character.id):
                session = fight_session(character)
                arena = session.arena; a, b = arena.fighters
                b.x = 1200 if character is BEN else b.x
                a.special_gauge = 100
                frame(session, ActionControls(special=True))
                self.run_cutin(session)
                simulated = 0
                while a.protected_casting:
                    before = a.ability_age
                    frame(session)
                    if a.ability_age != before or not a.ability:
                        simulated += 1
                    self.assertLess(simulated, 1000)
                self.assertAlmostEqual(simulated * S.STEP, spec_seconds, delta=S.STEP * 1.01)

    def test_bhutta_cutin_then_transformation_completes(self):        # items 9, 12, 15
        session = fight_session(BHU)
        arena = session.arena; a, b = arena.fighters
        a.special_gauge = 100
        frame(session, ActionControls(special=True))
        self.assertEqual(arena.cinematics.active.profile.ability_title, 'SHADOW CLONES')
        self.assertEqual(a.ability_age, 0)
        self.run_cutin(session)
        self.assertEqual(a.ability, 'shadow')
        frame(session, n=int(SHADOW_SPAWN / S.STEP) + 2)
        self.assertIn(0, arena.clone_managers)
        self.assertEqual(len(arena.clone_managers[0].clones), 4)
        # The shadow sequence (2026-11-26) adds presentation hit-stops (combat is paused, not
        # shortened), so wait for the cast to end instead of counting a fixed number of steps.
        for _ in range(int(3 / S.STEP)):
            frame(session)
            if not a.ability: break
        self.assertFalse(a.ability)
        self.assertFalse(a.protected_casting)                          # not invincible for the clone duration
        self.assertTrue(a.hittable)
        self.assertIn(0, arena.clone_managers)

    def test_round_end_clears_pending_cutin(self):
        session = fight_session(BEN)
        arena = session.arena; a = arena.fighters[0]; a.special_gauge = 100
        frame(session, ActionControls(special=True))
        self.assertIsNotNone(arena.cinematics.active)
        session.authority.finish_round(); session.synchronize()
        self.assertIsNone(arena.cinematics.active)
        self.assertFalse(arena.presentation_paused)


if __name__ == '__main__':
    unittest.main()
