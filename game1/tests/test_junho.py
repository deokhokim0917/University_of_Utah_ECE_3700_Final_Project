"""Junho V2 gameplay (Task 16): selection, combo, mobile Hydro Cyclone, Hydro Guard, Hydro Prison."""
import os
import unittest
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
from common import settings as S
from common.authority import LocalAuthority
from game1.actions import ActionControls as A
from game1.app import Session
from game1.benoit import Benoit
from game1.bhutta import Bhutta
from game1.bellows import Bellows
from game1.cinematics import profile_for, CUTIN
from game1.combat_rules import NORMAL_ATTACKS
from game1.deokho import Deokho
from game1.fatemeh import Fatemeh
from game1.habtamu import Habtamu
from game1.junho import (Junho, CHARACTER_ID, COMBO, COMBO_WINDOW, JUNHO_ATTACKS, COMBO_DAMAGE, UPPERCUT_LAUNCH,
                         HydroCyclone, CYCLONE_SECONDS, CYCLONE_COOLDOWN, CYCLONE_HITS, CYCLONE_TIMES,
                         CYCLONE_HIT_PROFILE, CYCLONE_FINAL_PROFILE, CYCLONE_DAMAGE, CYCLONE_RADIUS,
                         CYCLONE_MOVE_SCALE, HydroPrison, PrisonCarry, PRISON_TIMES, HOLD_TIMES, EMPTY_TIMES,
                         TICKS, PRISON_NEAR, PRISON_FAR, CAPTURE_HALF_WIDTH, CAPTURE_PROFILE, TICK_PROFILE,
                         RELEASE_PROFILE, PRISON_DAMAGE, BOTTLE_EXTENT, bottle_root, ENTRANCE_SECONDS,
                         SPEED_SCALE, CPU_PRISON_RANGE, PRISON_CAPTURE_RANGE)
from game1.menu_input import CONFIRM
from game1.roster import ROSTER

JUN = next(c for c in ROSTER if c.factory is Junho)
BEN = next(c for c in ROSTER if c.factory is Benoit)
BHU = next(c for c in ROSTER if c.factory is Bhutta)
FAT = next(c for c in ROSTER if c.factory is Fatemeh)
HAB = next(c for c in ROSTER if c.factory is Habtamu)
BEL = next(c for c in ROSTER if c.factory is Bellows)
DEO = next(c for c in ROSTER if c.factory is Deokho)
OTHERS = (BHU, BEN, HAB, BEL, FAT, DEO)


class RecordingAudio:
    def __init__(self):
        self.played = []

    def play(self, name):
        self.played.append(name)


class Harness(unittest.TestCase):
    """A real Session (fixed step, presentation hold, health ledger) with a scripted opponent."""

    def setup_fight(self, player=JUN, opponent=BHU, countdown=False):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = next(i for i, c in enumerate(session.flow.roster) if c is player)
        session.flow.update(.01, {CONFIRM})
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
        return self.session.health.hp[0]

    @property
    def hp2(self):
        return self.session.health.hp[1]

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

    def junho(self):
        return self.a if isinstance(self.a, Junho) else self.b


# ---- selection and name ------------------------------------------------------------------------------------
class SelectionTests(unittest.TestCase):
    def test_name_and_roster_position(self):
        ids = [c.id for c in ROSTER]
        self.assertEqual(ids[:7], ['professor_bhutta', 'professor_benoit', 'professor_habtamu', 'professor_bellows',
                                   'professor_fatemeh', 'deokho_kim', CHARACTER_ID])
        self.assertTrue(JUN.enabled)
        self.assertEqual(JUN.name, 'Junho')                       # exactly "Junho", no nickname
        self.assertEqual(JUN.title, '')
        self.assertEqual(JUN.cinematic.display_name, 'Junho')
        self.assertEqual(JUN.cinematic.ability_title, 'HYDRO PRISON')
        self.assertEqual(JUN.cinematic.subtitle, '')

    def test_select_and_confirm_in_flow(self):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = [c.id for c in session.flow.roster].index(CHARACTER_ID)
        self.assertIs(session.flow.highlighted, JUN)
        session.flow.update(.01, {CONFIRM})
        self.assertIs(session.flow.player, JUN)
        session.start_fight()
        self.assertIsInstance(session.arena.fighters[0], Junho)

    def test_cinematic_is_the_shared_cutin(self):
        profile = profile_for(CHARACTER_ID)
        self.assertEqual(profile.kind, CUTIN)                     # opponent paused only for the cut-in
        self.assertFalse(profile.freezes_world)
        self.assertEqual(profile.theme, 'hydro')

    def test_speed_unchanged(self):
        self.assertEqual(SPEED_SCALE, 1.12)


class EntranceTests(Harness):
    def test_entrance_inside_countdown(self):
        for player, opponent in ((JUN, BEN), (FAT, JUN)):
            with self.subTest(player=player.id):
                self.setup_fight(player, opponent, countdown=True)
                j = self.junho()
                start = (j.x, j.y)
                for _ in range(int(2.2 / S.STEP)):
                    self.frame(A(punch=True, skill=True, special=True))
                    self.assertEqual(self.session.authority.snapshot.state, S.COUNTDOWN)
                self.assertEqual((j.x, j.y), start)
                self.assertFalse(self.a.attack or self.a.ability or self.b.attack or self.b.ability)
                self.assertIn('footsteps', self.audio.played)
                self.assertLess(ENTRANCE_SECONDS, S.COUNTDOWN_SECONDS)

    def test_training_has_no_entrance(self):
        from game1.training import TrainingArena
        self.assertTrue(TrainingArena(JUN).entrance_done)


# ---- THREE-HIT WATER BOTTLE COMBO --------------------------------------------------------------------------
class ComboTests(Harness):
    PRESSES = {0: A(punch=True), 30: A(punch=True), 64: A(punch=True)}

    def chain(self, presses, n=220, record=None):
        names = []
        for i in range(n):
            self.frame(presses.get(i, A()))
            if record is not None:
                record.append((self.a.attack, self.b.reaction, self.b.y, self.b.vy))
            if self.a.attack and (not names or names[-1][0] != self.a.attack_id):
                names.append((self.a.attack_id, self.a.attack))
        return [name for _, name in names]

    def test_sequence_is_horizontal_head_smash_uppercut(self):
        self.assertEqual(COMBO, ('swing1', 'head_smash', 'uppercut'))
        for old in ('swing2', 'smash_finisher', 'jab', 'straight', 'overdrive'):
            self.assertNotIn(old, JUNHO_ATTACKS)                        # the old moves are gone
        self.assertEqual(COMBO_WINDOW, .5)
        d = [JUNHO_ATTACKS[n].profile.damage for n in COMBO]
        self.assertEqual(d, [6, 8, 10])                                 # fast first, stronger second
        self.assertEqual(COMBO_DAMAGE, 24)
        self.assertLess(JUNHO_ATTACKS['swing1'].startup, JUNHO_ATTACKS['head_smash'].startup)
        for name in ('swing1', 'head_smash'):
            self.assertEqual(JUNHO_ATTACKS[name].profile.reaction.value, 'hit')
        up = JUNHO_ATTACKS['uppercut'].profile
        self.assertEqual(up.reaction.value, 'knockdown')
        self.assertEqual(up.launch_speed, UPPERCUT_LAUNCH)
        for name in COMBO:
            self.assertLessEqual(JUNHO_ATTACKS[name].reach, NORMAL_ATTACKS['kick'].reach)

    def test_full_combo_both_directions_each_hit_once(self):
        for a_x, b_x in ((560, 650), (720, 630)):
            with self.subTest(facing=1 if b_x > a_x else -1):
                self.setup_fight(JUN, BHU)
                self.place(a_x, b_x)
                facing = self.a.facing
                before = self.hp2
                self.assertEqual(self.chain(self.PRESSES), list(COMBO))
                self.assertEqual(before - self.hp2, COMBO_DAMAGE)
                self.assertEqual(self.a.facing, facing)
                self.assertEqual(self.a.combo_completed, 1)

    def test_uppercut_launches_then_lands_naturally(self):
        self.setup_fight(JUN, BHU)
        self.place(560, 650)
        record = []
        self.chain(self.PRESSES, n=320, record=record)
        rising = [(r, y, vy) for a, r, y, vy in record if r == 'fall']
        self.assertTrue(rising)
        ys = [y for _, y, _ in rising]
        self.assertLess(min(ys), S.FLOOR - 90)                       # really goes up
        steps = [abs(b - a) for a, b in zip(ys, ys[1:])]
        self.assertLess(max(steps), 12)                              # no teleport: smooth per step
        self.assertEqual(sum(1 for a, b in zip(record, record[1:]) if a[1] != 'fall' and b[1] == 'fall'), 1)
        reactions = [r for _, r, _, _ in record]
        self.assertIn('down', reactions)                             # lands into the shared knockdown
        self.wait(lambda: not self.b.reaction)
        self.assertEqual(self.b.y, S.FLOOR)

    def test_only_the_uppercut_launches(self):
        self.setup_fight(JUN, BHU)
        self.place(560, 650)
        record = []
        self.chain(self.PRESSES, record=record)
        self.assertNotIn(('swing1', 'fall'), [(a, r) for a, r, _, _ in record])
        self.assertNotIn(('head_smash', 'fall'), [(a, r) for a, r, _, _ in record])

    def test_kick_button_also_swings_the_bottle(self):
        self.setup_fight(JUN, BHU)
        self.place(560, 650)
        self.assertEqual(self.chain({0: A(kick=True), 30: A(kick=True), 64: A(punch=True)}), list(COMBO))

    def test_miss_block_expiry_reset(self):
        spaced = {0: A(punch=True), 60: A(punch=True), 120: A(punch=True)}
        self.setup_fight(JUN, BHU)
        self.place(300, 900)
        self.assertEqual(self.chain(spaced), ['swing1', 'swing1', 'swing1'])
        self.setup_fight(JUN, BHU)
        self.place(560, 650)
        self.opponent_control = A(S.BLOCK)
        self.frame(n=3)
        self.assertEqual(self.chain(spaced), ['swing1', 'swing1', 'swing1'])
        self.setup_fight(JUN, BHU)
        self.place(560, 650)
        self.assertEqual(self.chain({0: A(punch=True), 130: A(punch=True)}), ['swing1', 'swing1'])

    def test_interruption_and_round_reset_clear_the_combo(self):
        self.setup_fight(JUN, BHU)
        self.place(560, 650)
        self.frame(A(punch=True))
        self.wait(lambda: self.a.combo_stage == 1)
        self.arena.reset()
        self.a = self.arena.fighters[0]
        self.assertEqual(self.a.combo_stage, 0)

    def test_no_sliding_while_attacking(self):
        self.setup_fight(JUN, BHU)
        self.place(300, 900)
        x = self.a.x
        for i in range(80):
            self.frame(self.PRESSES.get(i, A()))
            if self.a.attack:
                self.assertEqual(self.a.x, x)


# ---- MOBILE HYDRO CYCLONE ----------------------------------------------------------------------------------
class CycloneTests(Harness):
    def test_balance(self):
        self.assertEqual(CYCLONE_DAMAGE, 18)
        self.assertEqual(CYCLONE_COOLDOWN, 5.0)
        self.assertAlmostEqual(CYCLONE_MOVE_SCALE, .70)
        self.assertGreater(CYCLONE_FINAL_PROFILE.damage, CYCLONE_HIT_PROFILE.damage)
        self.assertEqual(CYCLONE_FINAL_PROFILE.reaction.value, 'knockdown')
        for a, b in zip(CYCLONE_HITS, CYCLONE_HITS[1:]):
            self.assertGreater(b - a, CYCLONE_HIT_PROFILE.hit_seconds)

    def test_immediate_multi_hit_final_strike(self):
        for a_x, b_x in ((560, 640), (720, 640)):
            with self.subTest(a_x=a_x):
                self.setup_fight(JUN, BHU)
                self.place(a_x, b_x)
                before = self.hp2
                self.frame(A(skill=True))
                self.assertEqual(self.a.ability, 'cyclone')
                self.assertAlmostEqual(self.a.skill_cooldown, CYCLONE_COOLDOWN, delta=.02)
                cyc = self.objects(HydroCyclone)[0]
                toward = S.RIGHT if self.b.x > self.a.x else S.LEFT
                while self.a.ability:
                    self.frame(A(toward))                               # keep chasing while spinning
                self.assertEqual(set(cyc.results), {0, 1, 2, 3, 4, 'final'})
                self.assertEqual(before - self.hp2, CYCLONE_DAMAGE)        # no duplicate hit events
                self.assertIn(self.b.reaction, ('fall', 'down'))

    def test_moves_left_right_and_changes_direction(self):
        self.setup_fight(JUN, BHU)
        self.place(500, 1100)
        self.frame(A(skill=True))
        speed = S.SPEED * SPEED_SCALE * CYCLONE_MOVE_SCALE
        x0 = self.a.x
        self.frame(A(S.RIGHT), 40)
        self.assertAlmostEqual(self.a.x - x0, speed * 40 * S.STEP, delta=2)
        self.assertEqual(self.a.ability, 'cyclone')
        self.assertEqual(self.a.cyclone_travel, 1)
        x1 = self.a.x
        self.frame(A(S.LEFT), 40)
        self.assertAlmostEqual(x1 - self.a.x, speed * 40 * S.STEP, delta=2)
        self.assertEqual(self.a.cyclone_travel, -1)
        x2 = self.a.x
        self.frame(A(), 10)
        self.assertEqual(self.a.x, x2)                                  # no input: stays put
        self.wait(lambda: not self.a.ability)
        self.assertEqual(self.a.cyclone_travel, 0)

    def test_hitbox_follows_junho(self):
        self.setup_fight(JUN, BHU)
        self.place(400, 1000)
        self.frame(A(skill=True))
        cyc = self.objects(HydroCyclone)[0]
        b0 = cyc.box()
        self.frame(A(S.RIGHT), 30)
        b1 = cyc.box()
        self.assertAlmostEqual(b1[0] - b0[0], self.a.x - 400, delta=3)
        self.assertEqual(b1[2], 2 * CYCLONE_RADIUS)

    def test_no_movement_after_final_strike_and_ends(self):
        self.setup_fight(JUN, BHU)
        self.place(400, 1000)
        self.frame(A(skill=True))
        self.wait(lambda: self.a.ability_age >= CYCLONE_TIMES['final'])
        x = self.a.x
        self.frame(A(S.RIGHT), 20)
        self.assertEqual(self.a.x, x)
        self.wait(lambda: not self.a.ability)
        self.frame(A(S.RIGHT), 10)
        self.assertGreater(self.a.x, x)                                # normal walking again

    def test_blocked_cyclone_chips_only(self):
        self.setup_fight(JUN, BHU)
        self.place(560, 650)
        self.opponent_control = A(S.BLOCK)
        self.frame(n=3)
        before = self.hp2
        self.frame(A(skill=True))
        self.wait(lambda: not self.a.ability, control=lambda: A(S.RIGHT))   # spin after the guard
        self.assertEqual(before - self.hp2, CYCLONE_FINAL_PROFILE.chip)
        self.assertFalse(self.b.reaction)

    def test_interrupted_cyclone_stops(self):
        self.setup_fight(JUN, BHU)
        self.place(560, 650)
        self.frame(A(skill=True))
        self.frame(n=3)
        self.a.cancel_ability()
        before = self.hp2
        self.frame(n=150)
        self.assertEqual(self.hp2, before)
        self.assertFalse(self.objects(HydroCyclone))


# ---- HYDRO GUARD ------------------------------------------------------------------------------------------
class GuardTests(Harness):
    def test_guard_same_step_chip_and_release(self):
        for a_x, b_x in ((560, 640), (720, 640)):
            with self.subTest(a_x=a_x):
                self.setup_fight(JUN, BHU)
                self.place(a_x, b_x)
                w, h = self.a.body[2], self.a.body[3]
                self.frame(A(S.DOWN))
                self.assertTrue(self.a.blocking)                             # first held step
                self.assertEqual((self.a.body[2], self.a.body[3]), (w, h))   # same collision box
                hp = self.hp1
                for i in range(40):
                    self.opponent_control = A(punch=True) if i == 2 else A()
                    self.frame(A(S.DOWN))
                    if self.a.guard_stun > 0:
                        break
                self.assertGreater(self.a.guard_stun, 0)
                self.assertFalse(self.a.reaction)
                self.assertLessEqual(hp - self.hp1, 2)
                self.frame(A(), 30)
                self.assertFalse(self.a.blocking)
                self.assertTrue(self.a.hittable)


# ---- HYDRO PRISON ------------------------------------------------------------------------------------------
class PrisonTests(Harness):
    def cast(self, a_x=380, b_x=540, player=JUN, opponent=BHU):
        self.setup_fight(player, opponent)
        self.place(a_x, b_x)
        j = self.junho()
        j.special_gauge = 100
        if j is self.a:
            self.frame(A(special=True))
        else:
            self.opponent_control = A(special=True); self.frame(); self.opponent_control = A()
        self.assertEqual(j.ability, 'prison')
        return j

    def run_prison(self, j, control=lambda p: A(), limit=6.0):
        self.wait(lambda: not self.arena.presentation_paused)
        p = self.objects(HydroPrison)[0]
        for _ in range(int(limit / S.STEP)):
            self.opponent_control = control(p)
            self.frame()
            if not j.ability:
                break
        self.opponent_control = A()
        return p

    def test_values(self):
        self.assertEqual(PRISON_DAMAGE, 32)
        self.assertLess(PRISON_DAMAGE, 200)                       # cannot defeat a full-HP opponent
        self.assertEqual((PRISON_NEAR, PRISON_FAR), (136, PRISON_CAPTURE_RANGE))
        self.assertEqual(PRISON_CAPTURE_RANGE, 480)                 # eight fighter widths ahead (2026-12-02)
        self.assertLess(PRISON_CAPTURE_RANGE, S.WIDTH / 2)          # long range, never full screen
        self.assertGreater(PRISON_NEAR - CAPTURE_HALF_WIDTH, 0)
        self.assertGreater(PRISON_NEAR + BOTTLE_EXTENT[0], 33)     # bottle starts beyond Junho's body
        self.assertTrue(all(a == 0 or a >= 2 for p in (CAPTURE_PROFILE, TICK_PROFILE, RELEASE_PROFILE)
                            for a in (p.damage, p.chip)))

    def test_requires_full_gauge_consumed_once(self):
        self.setup_fight(JUN, BHU)
        self.a.special_gauge = 99
        self.frame(A(special=True))
        self.assertFalse(self.a.ability)
        self.frame()
        self.a.special_gauge = 100
        self.frame(A(special=True))
        self.assertEqual(self.a.ability, 'prison')
        self.assertEqual(self.a.special_gauge, 0)
        for _ in range(30):
            self.frame(A(special=True))                            # repeated presses: still one cast
        self.assertEqual(len(self.objects(HydroPrison)), 1)

    def test_cutin_pauses_only_the_cutin(self):
        j = self.cast(380, 540)
        self.assertTrue(self.arena.presentation_paused)
        b = (self.b.x, self.b.anim_time)
        self.wait(lambda: not self.arena.presentation_paused)
        self.assertEqual((self.b.x, self.b.anim_time), b)
        self.assertFalse(j.hittable)                                # protected startup
        self.opponent_control = A(S.RIGHT)
        self.frame(n=20)
        self.assertAlmostEqual(self.b.x, b[0], delta=1)             # Task 17: pinned, capture is certain

    def test_medium_range_capture_both_directions(self):
        for a_x, b_x in ((380, 540), (900, 740), (380, 610), (900, 670)):
            with self.subTest(a_x=a_x, b_x=b_x):
                j = self.cast(a_x, b_x)
                hp = self.hp2
                p = self.run_prison(j)
                self.assertEqual(p.result, 'hit')
                self.assertEqual(hp - self.hp2, PRISON_DAMAGE)
                d = 1 if b_x > a_x else -1
                self.assertGreaterEqual((p.bottle_x - a_x) * d, PRISON_NEAR)   # in front of Junho
                self.assertLessEqual((p.bottle_x - a_x) * d, PRISON_FAR)
                self.assertEqual(j.x, a_x)                                    # Junho never moved
                self.assertIsNone(self.b.carry)

    def test_distant_opponent_not_captured_and_no_teleport(self):
        for a_x, b_x in ((380, 380 + PRISON_CAPTURE_RANGE + 60), (900, 900 - PRISON_CAPTURE_RANGE - 60)):
            with self.subTest(a_x=a_x):
                j = self.cast(a_x, b_x)
                hp = self.hp2
                p = self.run_prison(j)
                self.assertEqual(p.result, 'miss')
                self.assertEqual(self.hp2, hp)
                self.assertEqual(self.b.x, b_x)                               # never pulled across
                self.assertFalse(self.b.reaction)

    def test_walking_away_after_activation_cannot_escape(self):          # Task 17: decided at activation
        j = self.cast(380, 540)
        away = S.RIGHT
        p = self.run_prison(j, lambda p: A(away) if p.time < PRISON_TIMES['capture'] else A())
        self.assertEqual(p.result, 'hit')

    def test_outer_lock_on_pins_a_moving_opponent(self):
        """The wider range catches a retreating opponent before the bottle closes."""
        j = self.cast(380, 380 + PRISON_CAPTURE_RANGE - 8)
        p = self.run_prison(j, lambda p: A(S.RIGHT) if p.time < PRISON_TIMES['capture'] else A())
        self.assertEqual(p.result, 'hit')
        self.assertEqual(200 - self.hp2, PRISON_DAMAGE)

    def test_out_of_range_at_activation_misses_even_if_it_walks_in(self):  # Task 17
        j = self.cast(380, 380 + PRISON_CAPTURE_RANGE + 40)
        toward = S.LEFT
        p = self.run_prison(j, lambda p: A(toward) if p.time < PRISON_TIMES['capture'] else A())
        self.assertEqual(p.result, 'miss')
        self.assertEqual(self.hp2, 200)

    def test_single_capture_check(self):
        j = self.cast(380, 380 + PRISON_CAPTURE_RANGE + 60)
        p = self.run_prison(j, lambda p: A(S.LEFT) if p.time > PRISON_TIMES['capture'] else A())   # walks in late
        self.assertEqual(p.result, 'miss')
        self.assertEqual(self.hp2, 200)

    def test_guarding_opponent_is_still_captured(self):                  # Task 17: guaranteed
        j = self.cast(380, 540)
        p = self.run_prison(j, lambda p: A(S.BLOCK))
        self.assertEqual(p.result, 'hit')
        self.assertEqual(200 - self.hp2, PRISON_DAMAGE)

    def test_jumping_opponent_inside_is_still_captured(self):
        j = self.cast(380, 540)
        p = self.run_prison(j, lambda p: A(jump=True) if abs(p.time - (PRISON_TIMES['capture'] - .25)) < .005 else A())
        self.assertEqual(p.result, 'hit')

    def test_knocked_down_opponent_is_captured(self):                    # Task 17
        self.setup_fight()
        self.place(380, 540)
        self.b.reaction, self.b.reaction_age = 'down', 0.0
        self.a.special_gauge = 100
        self.frame(A(special=True))
        j = self.a
        p = self.run_prison(j)
        self.assertEqual(p.result, 'hit')

    def test_captured_opponent_is_held_and_cannot_act(self):
        j = self.cast(380, 540)
        self.wait(lambda: not self.arena.presentation_paused)
        p = self.objects(HydroPrison)[0]
        self.wait(lambda: p.captured_at is not None)
        self.frame(n=int(HOLD_TIMES['pull'] / S.STEP) + 2)
        x = self.b.x
        self.assertAlmostEqual(x, p.bottle_x, delta=1)
        self.assertIsInstance(self.b.carry, PrisonCarry)
        for i in range(int(.8 / S.STEP)):
            self.opponent_control = A(S.LEFT | S.BLOCK, punch=True, skill=i % 2 == 0, special=True, jump=True)
            self.frame()
            self.assertEqual(self.b.x, x)
            self.assertFalse(self.b.attack or self.b.ability or self.b.blocking)
        self.assertTrue(p.holding)

    def test_ticks_once_each_and_release(self):
        j = self.cast(380, 540)
        p = self.run_prison(j)
        hits = [k for k in self.arena.resolved_strikes if k[1][:3] == p.hit_id]
        self.assertEqual(len(hits), 1 + len(TICKS) + 1)            # capture + ticks + release, once each
        self.assertIn('release', p.fired)
        self.wait(lambda: not self.b.reaction)
        self.assertEqual(self.b.y, S.FLOOR)
        self.assertTrue(self.b.can_act)

    def test_miss_timeline_and_vulnerability(self):
        j = self.cast(380, 380 + PRISON_CAPTURE_RANGE + 60)
        self.wait(lambda: not self.arena.presentation_paused)
        p = self.objects(HydroPrison)[0]
        self.wait(lambda: p.missed_at is not None)
        self.assertTrue(j.protected_casting)                        # Task 17: protected through the miss
        steps = 0
        while j.ability:
            self.frame()
            steps += 1
        self.assertAlmostEqual(steps * S.STEP, EMPTY_TIMES['end'], delta=.05)

    def test_hold_never_exceeds_project_limit(self):
        self.assertLess(HOLD_TIMES['release'] + RELEASE_PROFILE.hit_seconds + .24, 2.5)

    def test_ko_during_capture(self):
        j = self.cast(380, 540)
        self.wait(lambda: not self.arena.presentation_paused)
        p = self.objects(HydroPrison)[0]
        self.wait(lambda: p.captured_at is not None)
        self.session.health.hp[1] = 6                               # the next ticks finish the round
        for _ in range(int(4 / S.STEP)):
            self.frame()
            if self.session.authority.snapshot.state != S.FIGHT:
                break
        self.assertNotEqual(self.session.authority.snapshot.state, S.FIGHT)
        self.assertIsNone(self.b.carry)
        self.assertEqual(self.b.y, S.FLOOR)

    def test_cleanup_on_reset_and_clear(self):
        for how in ('reset', 'clear', 'cancel'):
            with self.subTest(how=how):
                j = self.cast(380, 540)
                self.wait(lambda: not self.arena.presentation_paused)
                p = self.objects(HydroPrison)[0]
                self.wait(lambda: p.captured_at is not None)
                self.frame(n=20)
                if how == 'reset':
                    self.arena.reset()
                elif how == 'clear':
                    self.arena.clear_abilities()
                else:
                    j.cancel_ability()
                self.frame(n=2)
                a, b = self.arena.fighters
                self.assertFalse(a.ability)
                self.assertFalse(self.objects(HydroPrison))
                self.assertFalse(a.protected_casting)
                self.assertIsNone(b.carry)
                self.assertFalse(self.arena.presentation_paused)
                self.wait(lambda: not self.arena.fighters[1].reaction)

    def test_player_two_junho(self):
        j = self.cast(380, 540, player=BEN, opponent=JUN)
        self.assertIs(j, self.b)
        p = self.run_prison(j)
        self.assertEqual(p.result, 'hit')
        self.assertEqual(200 - self.hp1, PRISON_DAMAGE)

    def test_bottle_root_rules(self):
        for x, d, tx in ((380, 1, 540), (380, 1, 300), (900, -1, 740), (1150, 1, 1230), (130, -1, 60)):
            root = bottle_root(x, d, tx)
            self.assertGreaterEqual((root - x) * d, PRISON_NEAR - 1e-6)        # never over Junho
        self.assertEqual(bottle_root(380, 1, 2000), 380 + PRISON_FAR)
        self.assertLessEqual(bottle_root(1000, 1, 1230) + BOTTLE_EXTENT[1], S.WIDTH)   # fits when possible


class CompatibilityTests(Harness):
    def test_every_opponent_both_sides_including_prison(self):
        for other in OTHERS + (JUN,):
            for player, opponent in ((other, JUN), (JUN, other)):
                with self.subTest(player=player.id, opponent=opponent.id):
                    session = Session(LocalAuthority(round_timer=False))
                    session.flow.index = next(i for i, c in enumerate(session.flow.roster) if c is player)
                    session.flow.update(.01, {CONFIRM})
                    session.flow.cpu = opponent
                    session.start_fight()
                    session.authority.advance(3); session.synchronize()
                    session.block_controls = False
                    audio = RecordingAudio()
                    a, b = session.arena.fighters
                    a.x, b.x = 400, 560
                    for f in session.arena.fighters:
                        f.special_gauge = 100
                    for i in range(int(10 / S.STEP)):
                        session.simulate(S.STEP, S.STEP, A(punch=i % 37 == 0, skill=i % 300 == 5,
                                                           special=i == 1), True, audio)
                        if session.authority.snapshot.state != S.FIGHT:
                            break
                    for f in session.arena.fighters:
                        self.assertIsNone(f.carry if not f.reaction else None)

    def test_training_mode(self):
        from game1.training import TrainingArena, TRAINING_SNAPSHOT
        arena = TrainingArena(JUN)
        j, dummy = arena.fighters
        j.x = dummy.x - 150
        j.special_gauge = 100
        hits = 0
        prison = None
        for i in range(int(8 / S.STEP)):
            if arena.presentation_paused:
                arena.advance_presentation(S.STEP); continue
            c = A(special=True) if i == 0 else A(skill=True) if i == 600 else A(punch=True) if i % 50 == 0 else A()
            arena.step(S.STEP, [c, A()], TRAINING_SNAPSHOT)
            hits += len(arena.extra_hits)
            prison = prison or next((e for e in arena.ability_objects if isinstance(e, HydroPrison)), None)
        self.assertGreater(hits, 0)
        self.assertEqual(prison.result, 'hit')                      # the anchored dummy is captured
        self.assertFalse(j.ability)
        arena.reset()
        self.assertFalse(arena.ability_objects)

    def test_cpu_uses_prison_only_in_range(self):
        from game1.combat import AbilityCPU
        self.setup_fight(BEN, JUN)
        cpu = AbilityCPU()
        self.b.special_gauge = 100
        self.place(100, 700)
        decision = cpu.decide(self.arena, self.session.authority.snapshot)
        self.assertFalse(decision.special)                           # too far: walks in instead
        self.assertTrue(decision.mask & S.LEFT)
        self.place(560, 700)
        self.assertTrue(cpu.decide(self.arena, self.session.authority.snapshot).special)
        self.assertEqual(CPU_PRISON_RANGE, (0, PRISON_CAPTURE_RANGE - 18))     # 2026-11-27: edge buffer

    def test_special_button_architecture_unchanged(self):
        # Junho has no separate Special Ability: the special input is his ultimate (as for everyone).
        self.assertEqual(Junho.special_spec.name, 'prison')
        self.assertEqual(Junho.skill_spec.name, 'cyclone')
        self.assertIsNot(Junho.special_spec, Junho.skill_spec)


if __name__ == '__main__':
    unittest.main()
