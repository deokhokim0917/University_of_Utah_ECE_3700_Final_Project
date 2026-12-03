"""Task 17: balance, bug-fix and performance update (all characters).

Fatemeh overload loading, Bhutta ultimate damage + invulnerable clones, Benoit's confirmed orbital
strikes, Habtamu's walking companions / instant shield return / longer, more reliable volleyball,
Junho's new selection portrait, Hydro Prison rework and Hydro Cyclone reach / interruption rules.
"""
import os
import unittest
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame as pg
from pathlib import Path
from common import settings as S
from common.authority import LocalAuthority
from game1.actions import ActionControls as A
from game1.combat import BASIC_MELEE
from game1 import bhutta as BH, benoit as BN, habtamu as HB, junho as JN
from game1 import fatemeh_visuals as FV
from game1.combat_rules import KNOCKDOWN_FLOOR_SECONDS, GET_UP_SECONDS
from game1.tests.test_junho import Harness, JUN, BEN, BHU, FAT, HAB, BEL, DEO

GAME1 = Path(__file__).resolve().parents[1]


def run_until(h, done, limit=6.0, control=lambda: A()):
    for _ in range(int(limit / S.STEP)):
        h.opponent_control = control()
        h.frame()
        if done():
            return True
    return False


# ---- Fatemeh ---------------------------------------------------------------------------------------
class FatemehPerformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init()
        if pg.display.get_surface() is None:
            pg.display.set_mode((S.WIDTH, S.HEIGHT))

    def test_every_drawn_scale_is_preloaded(self):
        plan = {(name, round(sx, 4), round(sy, 4)) for name, sx, sy in FV.load_plan(FV.load_metadata()['animations'])}
        for w in range(2, 171):                               # every tile width the overload can draw
            sx, sy = FV.plate_scales(w)
            for name in FV.PLATE_NAMES:
                self.assertTrue(any(n.endswith(name) and abs(a - sx) < 1e-4 for n, a, b in plan), (name, w))
        for w in range(2, FV.CIRCUIT_TILE + 1):                  # pillars stand on tiles <= 140 px
            sx, sy = FV.pillar_scales(w)
            for name in FV.PILLAR_NAMES:
                self.assertTrue(any(n.endswith(name) and abs(a - sx) < 1e-4 for n, a, b in plan), (name, w))
        self.assertTrue(any(n.endswith('massive_final_shockwave') for n, a, b in plan))

    def test_no_asset_loading_during_the_overload(self):
        from game1 import frame_cache
        from game1.renderer import Renderer
        h = Harness('setUp')
        h.setup_fight(FAT, BHU)
        r = Renderer(); r.set_characters((FAT, BHU))
        canvas = pg.Surface((S.WIDTH, S.HEIGHT))
        h.place(400, 640)
        r.draw(canvas, h.arena, h.session.authority.snapshot, 1.0, 'keyboard', '', False)
        loads = []
        original = frame_cache.scaled_frames

        def spy(*args, **kw):
            loads.append(args[1][0] if len(args) > 1 else '?')
            return original(*args, **kw)
        frame_cache.scaled_frames = spy
        FV.frame_cache.scaled_frames = spy
        try:
            h.a.special_gauge = 100
            h.frame(A(special=True))
            t = 1.0
            for _ in range(300):
                h.frame()
                t += S.STEP
                r.draw(canvas, h.arena, h.session.authority.snapshot, t, 'keyboard', '', False)
        finally:
            frame_cache.scaled_frames = original
            FV.frame_cache.scaled_frames = original
        self.assertEqual(loads, [])                            # was ~160 decode/scale jobs per cast


# ---- Bhutta ------------------------------------------------------------------------------------------
class BhuttaTests(Harness):
    def test_ultimate_damage_raised_25_to_35_percent(self):
        self.assertEqual(BH.BHUTTA_ULTIMATE_TOTAL_DAMAGE, 32)
        self.assertEqual(BH.SHADOW_MAX_DAMAGE, 32)
        self.assertTrue(1.25 <= BH.SHADOW_MAX_DAMAGE / 24 <= 1.35)
        self.assertTrue(BH.CLONE_PROFILE.damage >= 2 and BH.CLONE_PROFILE.chip >= 2)
        self.assertLess(BH.SHADOW_MAX_DAMAGE, 200)             # never an instant kill

    def test_full_ultimate_deals_the_new_total_once(self):
        self.setup_fight(BHU, BEN)
        self.place(300, 600)
        self.a.special_gauge = 100
        self.frame(A(special=True))
        run_until(self, lambda: 0 not in self.arena.clone_managers and not self.a.ability, limit=8)
        self.assertEqual(200 - self.hp2, BH.SHADOW_MAX_DAMAGE)

    def test_clones_take_no_damage_from_anything(self):
        self.setup_fight(BHU, BEN)
        self.place(300, 900)
        self.a.special_gauge = 100
        self.frame(A(special=True))
        self.wait(lambda: 0 in self.arena.clone_managers and any(c.alive for c in self.arena.clone_managers[0].clones))
        manager = self.arena.clone_managers[0]
        clone = next(c for c in manager.clones if c.alive)
        box = (clone.x - 40, S.FLOOR - 160, 80, 160)
        prof = BH.CLONE_PROFILE
        self.assertFalse(self.arena.strike(1, box, prof, clone.x, -1, ('t17', 'skill')))      # skill path
        self.assertIsNone(self.arena.zone_strike(1, box, prof, clone.x, ('t17', 'ult')))      # ultimate path
        self.arena.hit_clone(clone, manager, ('t17', 'direct'))
        self.assertEqual(sum(c.hits for c in manager.clones), 0)
        self.assertTrue(clone.alive)
        self.assertNotIn(('clone', clone, manager), self.arena.candidates(1, box, clone.x))

    def test_real_bhutta_is_still_hittable_behind_a_clone(self):
        self.setup_fight(BHU, BEN)
        self.place(600, 900)
        manager = BH.CloneManager(0, 99, self.a)
        for c in manager.clones:
            c.enter('idle'); c.x = self.a.x + 40
        self.arena.clone_managers[0] = manager
        box = (self.a.x - 80, S.FLOOR - 160, 160, 160)
        self.assertTrue(self.arena.strike(1, box, BN.STRIKE_PROFILES[0], self.a.x + 60, -1, ('t17', 'real')))
        self.assertEqual(self.a.reaction, 'hit')                 # the original took the hit
        self.assertTrue(any(getattr(e, 'hp1', 0) == BN.STRIKE_PROFILES[0].damage for e in self.arena.extra_hits))


# ---- Benoit ------------------------------------------------------------------------------------------
class BenoitTests(Harness):
    def cast(self, a_x=300, b_x=600):
        self.setup_fight(BEN, BHU)
        self.place(a_x, b_x)
        self.a.special_gauge = 100
        self.frame(A(special=True))
        self.assertEqual(self.a.ability, 'orbital')
        return self.arena.orbitals[0]

    def test_first_strike_is_wider(self):
        self.assertEqual(BN.STRIKE_WIDTHS[0], 92)
        self.assertGreater(BN.STRIKE_WIDTHS[0], 72)

    def test_confirmed_first_strike_guarantees_all_three(self):
        orbital = self.cast()
        escape = lambda: A(S.RIGHT, jump=True) if orbital.strikes[0].result else A()
        run_until(self, lambda: not self.arena.orbitals, limit=6, control=escape)
        self.assertTrue(orbital.confirmed)
        self.assertEqual([s.result for s in orbital.strikes], ['hit', 'hit', 'hit'])
        self.assertEqual(200 - self.hp2, BN.ULTIMATE_DAMAGE)
        self.assertIsNone(self.b.combo_lock)                    # lock released by the finisher

    def test_no_teleport_while_locked(self):
        orbital = self.cast()
        xs = []
        run_until(self, lambda: not self.arena.orbitals, limit=6,
                  control=lambda: (xs.append(self.b.x), A(S.LEFT))[1])
        steps = [abs(b - a) for a, b in zip(xs, xs[1:])]
        self.assertLess(max(steps), 12)                          # knockback drift only

    def test_moving_target_can_still_avoid_the_first_strike(self):
        self.setup_fight(BEN, BHU)
        self.place(100, 250)
        self.a.special_gauge = 100
        self.frame(A(special=True))
        orbital = self.arena.orbitals[0]
        run_until(self, lambda: not self.arena.orbitals, limit=6, control=lambda: A(S.RIGHT))
        self.assertFalse(orbital.confirmed)
        self.assertEqual([s.result for s in orbital.strikes], [None, None, None])

    def test_blocked_first_strike_gives_no_guarantee(self):
        # 2026-12-02: a PARRIED first strike (fresh timed press) gives no guarantee.
        orbital = self.cast()
        self.opponent_control = A()

        def parry():
            self.b.guard_press_age = 0.0
            return A()
        self.wait(lambda: orbital.strikes[0].result is not None, control=parry)
        self.assertEqual(orbital.strikes[0].result, 'blocked')
        self.assertFalse(orbital.confirmed)
        self.assertIsNone(self.b.combo_lock)

    def test_ko_and_round_reset_release_the_lock(self):
        orbital = self.cast()
        self.wait(lambda: orbital.confirmed)
        self.assertIsNotNone(self.b.combo_lock)
        self.b.clear_round_effects()
        self.assertIsNone(self.b.combo_lock)
        orbital = self.cast()
        self.wait(lambda: orbital.confirmed)
        self.a.cancel_ability()                                  # caster KO / reset
        self.wait(lambda: self.b.combo_lock is None, limit=120)  # (after any hit-stop hold)
        self.wait(lambda: not self.b.reaction, limit=200)


# ---- Habtamu -----------------------------------------------------------------------------------------
class HabtamuCompanionTests(Harness):
    def test_companions_walk_with_him_and_idle_when_he_stops(self):
        self.setup_fight(HAB, BEN)
        self.place(400, 1100)
        shield = self.a.shield
        frames = set()
        for _ in range(40):
            self.frame(A(S.RIGHT))
            for who in HB.STUDENTS:
                walking, index, facing = shield.walking(who)
                self.assertTrue(walking)
                self.assertEqual(facing, 1)                      # faces the way it moves
                frames.add(index)
        self.assertEqual(frames, {0, 1, 2})                      # a real stride cycle
        for _ in range(30):
            self.frame(A(S.LEFT))
        self.assertEqual(shield.walking('junho')[2], -1)
        self.frame(n=20)
        for who in HB.STUDENTS:
            self.assertFalse(shield.walking(who)[0])             # idle when stationary

    def test_walk_cycle_follows_distance_not_time(self):
        shield = HB.HumanShield(seed=1)
        class F: x = 400.0; facing = 1; alive = True; reaction = ''; grounded = True; blocking = False; guard_stun = 0
        f = F()
        shield.update(S.STEP, f)
        for _ in range(12):
            f.x += 2.0                                           # slow walk: 2 px per frame
            shield.update(S.STEP, f)
        slow = shield.walk_phase['junho']
        self.assertAlmostEqual(slow, 24.0, delta=1)              # one walk frame per 24 px travelled


class HabtamuShieldTests(Harness):
    def guard(self):
        self.setup_fight(HAB, BEN)
        self.place(400, 520)
        self.frame(A(S.DOWN), n=20)
        self.assertTrue(self.a.shield.active)
        self.assertIn(self.a.shield.selected, HB.STUDENTS)

    def assert_back(self):
        shield = self.a.shield
        self.assertFalse(shield.active)
        self.assertIsNone(shield.selected)
        self.assertEqual(shield.phase, 'idle')
        for who in HB.STUDENTS:
            self.assertAlmostEqual(shield.positions[who], shield.slot_x(self.a, who), delta=1)

    def test_release_snaps_back_on_the_next_frame(self):
        self.guard()
        self.frame()
        self.assert_back()

    def test_jump_hit_and_round_reset_also_clear_the_shield(self):
        self.guard()
        self.frame(A(jump=True)); self.frame()
        self.assert_back()
        self.guard()
        self.a.receive_hit(-1, profile=HB.LAUNCH_PROFILE)       # knocked out of the guard
        self.frame(A(S.DOWN))
        self.assert_back()
        self.guard()
        self.a.clear_round_effects()
        self.assertFalse(self.a.shield.active)

    def test_random_choice_is_kept(self):
        seen = set()
        shield = HB.HumanShield(seed=3)
        class F: x = 400.0; facing = 1; alive = True; reaction = ''; grounded = True; blocking = True; guard_stun = 0
        f = F()
        for _ in range(40):
            f.blocking = True; shield.update(S.STEP, f)
            seen.add(shield.selected)
            f.blocking = False; shield.update(S.STEP, f)
        self.assertEqual(seen, set(HB.STUDENTS))


class HabtamuSpikeTests(Harness):
    def spike(self, gap, flip=False, control=lambda: A(), prep=None):
        self.setup_fight(HAB, BEN)
        if flip:
            self.place(900, 900 - gap)
        else:
            self.place(400, 400 + gap)
        if prep:
            prep()
        self.frame(A(skill=True))
        started = self.a.ability == 'spike'
        run_until(self, lambda: not self.a.ability and not self.b.reaction, limit=4, control=control)
        return started

    def test_reach_numbers(self):
        kick = HB.HABTAMU_ATTACKS['kick_single'].reach + S.BODY_W        # 146 centre to centre
        self.assertEqual(HB.SPIKE_RANGE, 185)
        self.assertTrue(1.30 <= HB.SPIKE_RANGE / 135 <= 1.45)
        self.assertGreater(HB.SPIKE_RANGE, kick)
        self.assertLess(HB.SPIKE_RANGE, S.WIDTH / 4)

    def test_long_range_spike_completes_both_directions(self):
        for flip in (False, True):
            with self.subTest(flip=flip):
                self.assertTrue(self.spike(180, flip))
                self.assertEqual(200 - self.hp2, HB.LAUNCH_PROFILE.damage + HB.SPIKE_PROFILE.damage)
                wall = 48 if flip else S.WIDTH - 48
                self.assertLess(abs(self.b.x - wall), 40)        # carried to the wall
                self.assertEqual(self.b.y, S.FLOOR)

    def test_out_of_range_does_not_start(self):
        self.assertFalse(self.spike(HB.SPIKE_RANGE + 20))
        self.assertEqual(self.a.skill_cooldown, 0)
        self.assertEqual(self.hp2, 200)

    def test_whiff_has_normal_recovery_and_cooldown_no_damage(self):
        self.setup_fight(HAB, BEN)
        self.place(400, 575)
        self.frame(A(skill=True))
        self.assertEqual(self.a.ability, 'spike')
        run_until(self, lambda: not self.a.ability, limit=2, control=lambda: A(S.RIGHT))
        self.assertTrue(self.a.spike_missed)
        self.assertFalse(self.a.spike_jumped)
        self.assertEqual(self.hp2, 200)
        self.assertGreater(self.a.skill_cooldown, HB.HABTAMU_SKILL_COOLDOWN - 1)
        self.frame(n=int(HB.SPIKE_MISS_RECOVERY / S.STEP) + 2)
        self.assertTrue(self.a.can_act)

    def test_jumping_target_is_launched(self):
        def jump():
            self.opponent_control = A(jump=True); self.frame(); self.opponent_control = A(); self.frame(n=8)
        self.assertTrue(self.spike(150, prep=jump))
        self.assertEqual(200 - self.hp2, HB.LAUNCH_PROFILE.damage + HB.SPIKE_PROFILE.damage)

    def test_launch_box_is_front_only(self):
        self.setup_fight(HAB, BEN)
        self.place(600, 760)
        self.frame(A(skill=True))
        self.b.x = self.a.x - 90                                  # crosses behind before the contact
        run_until(self, lambda: not self.a.ability, limit=2)
        self.assertEqual(self.hp2, 200)

    def test_confirmed_launch_cannot_be_interrupted(self):
        self.setup_fight(HAB, BEN)
        self.place(400, 560)
        self.frame(A(skill=True))
        self.wait(lambda: self.a.spike_launched)
        self.assertFalse(self.a.hittable)                         # committed until the spike lands
        self.assertFalse(self.arena.strike(1, (self.a.x - 50, S.FLOOR - 400, 100, 400), BN.STRIKE_PROFILES[0],
                                           self.a.x, -1, ('t17', 'interrupt')))
        self.wait(lambda: self.a.spike_connected)
        self.assertEqual(200 - self.hp2, HB.LAUNCH_PROFILE.damage + HB.SPIKE_PROFILE.damage)


# ---- Junho -------------------------------------------------------------------------------------------
class JunhoPortraitTests(unittest.TestCase):
    def test_selection_portrait_is_the_supplied_image(self):
        self.assertEqual(JUN.select_portrait, 'assets/junho_selection/frame_000.png')
        self.assertEqual(JUN.vs_portrait, JUN.select_portrait)
        image = pg.image.load(str(GAME1 / JUN.select_portrait))
        self.assertEqual(image.get_size(), (512, 512))           # same frame as the old portrait
        box = image.get_bounding_rect(min_alpha=8)
        self.assertAlmostEqual(box.w / box.h, 947 / 1131, delta=.02)   # source aspect kept, no stretch
        self.assertEqual(image.get_at((0, 0)).a, 0)              # transparent: no white box / halo
        self.assertEqual(JUN.name, 'Junho')
        self.assertTrue((GAME1 / 'assets/junho/portraits/hud/frame_000.png').is_file())


class PrisonTests(Harness):
    def cast(self, a_x=380, b_x=540, prep=None, opponent=BHU):
        self.setup_fight(JUN, opponent)
        self.place(a_x, b_x)
        if prep:
            prep()
        self.a.special_gauge = 100
        self.frame(A(special=True))
        self.assertEqual(self.a.ability, 'prison')
        self.wait(lambda: not self.arena.presentation_paused)
        return self.objects(JN.HydroPrison)[0]

    def finish(self, p, control=lambda: A()):
        seq = []
        def done():
            r = self.b.reaction
            if not seq or seq[-1] != r:
                seq.append(r)
            return not self.a.ability and not self.b.reaction
        run_until(self, done, limit=7, control=control)
        return seq

    def test_range_constants(self):
        # Range 240 -> 360 (2026-11-27) -> 480 (2026-12-02; Deokho ATTENTION pinned at 720).
        self.assertEqual(JN.PRISON_CAPTURE_RANGE, 480)
        self.assertGreater(JN.PRISON_CAPTURE_RANGE, JN.CYCLONE_RADIUS + S.BODY_W / 2)
        self.assertLess(JN.PRISON_CAPTURE_RANGE, S.WIDTH / 2)

    def test_in_range_at_activation_is_always_captured_and_knocked_down(self):
        for dist in (40, 160, 240, 360):                              # up to the new range
            with self.subTest(dist=dist):
                p = self.cast(380, 380 + dist)
                seq = self.finish(p, control=lambda: A(S.RIGHT))
                self.assertEqual(p.result, 'hit')
                self.assertEqual(200 - self.hp2, JN.PRISON_DAMAGE)
                self.assertEqual(seq[-4:], ['fall', 'down', 'getup', ''])        # shared knockdown ending
                self.assertEqual(self.b.y, S.FLOOR)
                self.assertIsNone(self.b.carry); self.assertIsNone(self.b.combo_lock)

    def test_out_of_range_misses_without_damage_or_knockdown(self):
        p = self.cast(380, 380 + JN.PRISON_CAPTURE_RANGE + 15)
        seq = self.finish(p, control=lambda: A(S.LEFT))
        self.assertEqual(p.result, 'miss')
        self.assertEqual(self.hp2, 200)
        self.assertNotIn('down', seq)

    def test_every_opponent_state_is_capturable(self):
        def jumping():
            self.opponent_control = A(jump=True); self.frame(); self.opponent_control = A(); self.frame(n=10)
        def crouching():
            self.opponent_control = A(S.DOWN); self.frame(n=3)
        def hitstun():
            self.b.reaction, self.b.reaction_age, self.b.reaction_duration = 'hit', 0.0, .3
        def falling():
            self.b.reaction, self.b.vy, self.b.y = 'fall', -500.0, S.FLOOR - 1
        def lying():
            self.b.reaction, self.b.reaction_age = 'down', KNOCKDOWN_FLOOR_SECONDS - .02
        def getting_up():
            self.b.reaction, self.b.reaction_age = 'getup', GET_UP_SECONDS - .02
        def wake_invulnerable():
            self.b.invulnerable = .5
        for name, prep in (('jumping', jumping), ('crouching', crouching), ('hitstun', hitstun),
                           ('falling', falling), ('lying', lying), ('getting_up', getting_up),
                           ('wake_invulnerable', wake_invulnerable)):
            with self.subTest(state=name):
                p = self.cast(380, 560, prep=prep)
                self.finish(p)
                self.assertEqual(p.result, 'hit')

    def test_combo_uppercut_knockdown_then_prison(self):
        self.setup_fight(JUN, BEN)
        self.place(400, 470)
        for press in range(3):
            self.frame(A(punch=True))
            self.frame(n=22)
        self.wait(lambda: self.b.reaction in ('down', 'getup'), limit=200)
        self.a.special_gauge = 100
        self.frame(A(special=True))
        self.wait(lambda: not self.arena.presentation_paused)
        p = self.objects(JN.HydroPrison)[0]
        self.finish(p)
        self.assertEqual(p.result, 'hit')

    def test_pending_opponent_cannot_act_or_escape(self):
        p = self.cast(380, 560)
        x, y = self.b.x, self.b.y
        for control in (A(S.RIGHT), A(punch=True), A(jump=True), A(skill=True), A(S.BLOCK)):
            self.opponent_control = control
            self.frame(n=4)
        self.assertIsNone(p.captured_at)
        self.assertEqual((self.b.x, self.b.y), (x, y))
        self.assertFalse(self.b.attack); self.assertFalse(self.b.ability)

    def test_junho_is_protected_for_the_whole_cast(self):
        for b_x in (560, 900):                                   # capture and miss
            with self.subTest(b_x=b_x):
                p = self.cast(380, b_x)
                while self.a.ability == 'prison':
                    self.assertFalse(self.a.hittable)
                    self.frame()

    def test_bottle_in_front_and_junho_outside(self):
        for a_x, b_x in ((380, 420), (380, 620), (900, 700), (1050, 1232), (230, 48)):
            with self.subTest(a=a_x, b=b_x):
                p = self.cast(a_x, b_x)
                self.wait(lambda: p.bottle_x is not None)
                d = p.direction
                near = p.bottle_x + (JN.BOTTLE_EXTENT[0] if d > 0 else -JN.BOTTLE_EXTENT[0])
                self.assertGreater((near - self.a.x) * d, S.BODY_W / 2)          # Junho outside the bottle
                left, right = JN.BOTTLE_EXTENT if d > 0 else (-JN.BOTTLE_EXTENT[1], -JN.BOTTLE_EXTENT[0])
                overflow = max(0.0, -(p.bottle_x + left), p.bottle_x + right - S.WIDTH)
                if overflow:
                    # The 35%-wider bottle (2026-11-26) cannot fit between Junho and a near wall:
                    # bottle_root keeps it clear of Junho (PRISON_NEAR) and lets it pass the edge a
                    # little instead (kept by decision on 2026-11-28).
                    self.assertAlmostEqual((p.bottle_x - p.origin) * d, JN.PRISON_NEAR, delta=1)
                    self.assertLess(overflow, 60)

    def test_no_capture_of_a_defeated_opponent(self):
        self.setup_fight(JUN, BHU)
        self.place(380, 540)
        self.assertFalse(JN.prison_capturable(self.a, type('T', (), {'x': 540, 'alive': False})(), 1))
        self.assertFalse(JN.prison_capturable(self.a, type('T', (), {'x': 540, 'alive': True, 'defeated': True})(), 1))

    def test_deeper_water_is_cached_and_translucent(self):
        from game1.junho_pack_visuals import JunhoPackVisuals, WATER_BODY, HP
        v = JunhoPackVisuals(None)
        s = pg.Surface((S.WIDTH, S.HEIGHT), pg.SRCALPHA)
        v.deep_water(s, HP + 'interior_water/current_loop', 0, 600, 1)
        v.deep_water(s, HP + 'interior_water/current_loop', 0, 600, 1)
        self.assertEqual(len(v.deep), 1)
        image = v.deep[(HP + 'interior_water/current_loop', 0, 1)][0]
        box = image.get_bounding_rect(min_alpha=8)
        c = image.get_at(box.center)
        self.assertLess(c.a, 200)                                  # translucent: the opponent shows
        self.assertGreater(c.b, c.r + 60)                          # deep, saturated blue
        self.assertLess(WATER_BODY[3], 128)


class CycloneTests(Harness):
    def spin(self, opponent, b_x):
        self.setup_fight(JUN, opponent)
        self.place(400, b_x)
        self.frame(A(skill=True))
        self.assertEqual(self.a.ability, 'cyclone')
        return self.objects(JN.HydroCyclone)[0]

    def test_reach_is_20_to_35_percent_beyond_basic_melee(self):
        basic = JN.JUNHO_ATTACKS['swing1'].reach                    # beyond his body edge
        reach = JN.CYCLONE_RADIUS - S.BODY_W / 2
        self.assertTrue(1.20 <= reach / basic <= 1.35, reach / basic)
        self.assertLess(JN.CYCLONE_RADIUS, S.WIDTH / 4)

    def test_hits_at_the_new_distance(self):
        cyclone = self.spin(BEN, 400 + JN.CYCLONE_RADIUS + 25)
        self.wait(lambda: cyclone.results, limit=120)
        self.assertLess(self.hp2, 200)

    def test_basic_melee_does_not_cancel_but_deals_damage(self):
        self.spin(BEN, 470)
        hp = self.hp1
        self.b.facing = -1
        self.b.attack, self.b.age, self.b.struck, self.b.attack_id = 'lpunch', 0.0, False, self.b.attack_id + 1
        self.b.reaction = ''
        self.b.stun = 0
        landed = self.arena.apply_impact(1, self.a, BN.BENOIT_ATTACKS['lpunch'].profile, self.a.x + 30, -1,
                                         category=BASIC_MELEE)
        self.assertTrue(landed)
        self.assertEqual(self.a.ability, 'cyclone')                # still spinning
        self.assertEqual(self.a.reaction, '')
        self.assertEqual(self.a.cyclone_armor_hits, 1)

    def test_projectile_skill_interrupts_and_cleans_up(self):
        cyclone = self.spin(FAT, 820)
        self.frame(n=2)
        cooldown = self.a.skill_cooldown
        self.opponent_control = A(skill=True)
        self.wait(lambda: self.a.ability != 'cyclone', limit=200)
        self.opponent_control = A()
        self.assertIn(self.a.reaction, ('hit', 'fall'))
        self.wait(lambda: cyclone not in self.arena.ability_objects, limit=120)   # after any hit-stop hold
        self.assertFalse(self.objects(JN.HydroCyclone))           # no invisible hitbox left
        self.assertFalse(cyclone.source_active())
        self.assertGreater(self.a.skill_cooldown, 0)
        self.assertLessEqual(self.a.skill_cooldown, cooldown)       # cooldown kept, not refunded

    def test_ultimate_still_interrupts(self):
        self.spin(BEN, 700)
        hp = self.hp1
        self.arena.zone_strike(1, (self.a.x - 50, 0, 100, S.FLOOR), BN.STRIKE_PROFILES[0], self.a.x, ('t17', 'u'))
        self.assertNotEqual(self.a.ability, 'cyclone')


if __name__ == '__main__':
    unittest.main()
