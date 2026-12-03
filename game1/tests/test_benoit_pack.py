"""Professor Benoit - named animation pack, combo, orange bicycle shield, rolling bicycle,
TRIPLE ORBITAL STRIKE (auto-lock I, auto-lock II, wide-area finisher)."""
import json
import os
import unittest
from dataclasses import replace
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
try:
    import pygame as pg
except ImportError:          # pragma: no cover
    pg = None

from common import settings as S
from common.authority import LocalAuthority
from game1.actions import ActionControls as A
from game1.app import Session
from game1.combat import AbilityCPU
from game1.roster import ROSTER
from game1 import benoit as BN
from game1.tests.test_habtamu import Harness
from game1.tests.test_bugfix_balance import head_and_torso

BY = {c.id: c for c in ROSTER}
BEN, BHU, BEL, FAT, HAB, JUN, DEO = (BY[i] for i in ('professor_benoit', 'professor_bhutta', 'professor_bellows',
                                                    'professor_fatemeh', 'professor_habtamu', 'junho', 'deokho_kim'))
ASSETS = Path(__file__).resolve().parents[1] / 'assets' / 'benoit'


class AssetTests(unittest.TestCase):
    def test_pack_installed_and_complete(self):
        meta = json.loads((ASSETS / 'animation_metadata.json').read_text())['animations']
        missing = [f['file'] for e in meta.values() for f in e['frames'] if not (ASSETS / f['file']).is_file()]
        self.assertEqual(missing, [])
        self.assertEqual(len(meta), 70)
        for name in ('character/idle', 'character/attack_1_left_punch', 'character/attack_2_right_punch',
                     'character/attack_3_kick', 'character/bicycle_shield_hold', 'bicycle/skill_rolling',
                     'satellite/appearance', 'portraits/ultimate_cut_in'):
            self.assertIn(name, meta)
        self.assertEqual(meta['bicycle/skill_rolling']['frame_count'], 8)
        self.assertEqual(meta['character/bicycle_shield_hold']['frame_count'], 1)
        self.assertTrue((ASSETS / 'stabilization.json').is_file())

    def test_roster_uses_the_pack_and_new_ultimate_title(self):
        self.assertEqual(BEN.visual_class, 'game1.benoit_pack_visuals:BenoitVisuals')
        self.assertIsNone(BEN.sprite_sheet)
        self.assertEqual(BEN.cinematic.ability_title, 'TRIPLE ORBITAL STRIKE')
        self.assertTrue((Path(__file__).resolve().parents[1] / BEN.cinematic.portrait).is_file())


class ComboTests(Harness):
    def test_left_right_kick_combo_knocks_down_only_on_the_third_hit(self):
        self.setup_arena((BEN, BHU)); self.b.x = self.a.x + 100
        seen, reactions = [], []
        presses = {0: A(punch=True), 20: A(punch=True), 44: A(kick=True)}
        for i in range(120):
            self.tick(presses.get(i))
            if self.a.attack and (not seen or seen[-1] != self.a.attack):
                seen.append(self.a.attack)
            reactions.append(self.b.reaction)
        self.assertEqual(seen, ['lpunch', 'rpunch', 'kick_finisher'])
        self.assertEqual(self.auth.snapshot.hp2, 100 - 6 - 7 - 11)              # each hit once
        self.assertIn('fall', reactions)
        self.assertEqual(self.a.combo_completed, 1)

    def test_single_punch_never_knocks_down_and_miss_or_block_resets(self):
        self.setup_arena((BEN, BHU)); self.b.x = self.a.x + 100
        self.tick(A(punch=True)); reactions = set()
        for _ in range(90):
            self.tick(); reactions.add(self.b.reaction)
        self.assertNotIn('fall', reactions)
        self.assertEqual(self.a.combo_stage, 0)                                 # window expired
        self.setup_arena((BEN, BHU)); self.b.x = self.a.x + 400                 # miss
        self.tick(A(punch=True)); self.tick(n=40)
        self.assertEqual(self.a.combo_stage, 0)
        self.setup_arena((BEN, BHU)); self.b.x = self.a.x + 100                 # blocked
        self.tick(A(punch=True), A(S.BLOCK)); self.tick(None, A(S.BLOCK), n=40)
        self.assertEqual(self.a.combo_stage, 0)
        self.assertEqual(self.auth.snapshot.hp2, 98)                            # chip only


class ShieldGameplayTests(Harness):
    def test_down_blocks_on_the_first_step_and_release_ends_it_at_once(self):
        self.setup_arena((BEN, BHU)); self.b.x = self.a.x + 90
        self.tick(A(S.DOWN))
        self.assertTrue(self.a.blocking)                                        # before any animation
        self.tick(A(S.DOWN), A(punch=True)); self.tick(A(S.DOWN), n=30)
        self.assertEqual(self.auth.snapshot.hp1, 98)                            # chip only
        self.tick()
        self.assertFalse(self.a.blocking)                                       # released: guard ends
        self.tick(n=40)
        hp = self.auth.snapshot.hp1
        self.tick(None, A(punch=True)); self.tick(n=40)
        self.assertLess(self.auth.snapshot.hp1, hp)                             # no lingering protection


class BicycleSkillTests(Harness):
    def test_starts_on_press_rides_three_passes_and_returns_home(self):
        for flip in (False, True):
            with self.subTest(facing_left=flip):
                self.setup_arena((BEN, BHU))
                self.a.x, self.b.x = (900, 500) if flip else (380, 780)
                origin = self.a.x
                self.tick(A(skill=True))
                self.assertEqual(self.a.ability, 'bicycle')
                self.assertFalse(self.arena.bicycles)
                ride = self.a.ride
                self.assertIsNotNone(ride)
                damage, skids = [], 0
                for _ in range(int(BN.BICYCLE_SKILL_SECONDS / S.STEP) + 10):
                    before = self.auth.snapshot.hp2
                    self.tick()
                    skids += self.arena.sounds.count('benoit_skid')
                    if self.auth.snapshot.hp2 != before:
                        damage.append(before - self.auth.snapshot.hp2)
                    if not self.a.ability:
                        break
                self.assertEqual(damage, [6, 6, 8])
                self.assertEqual(sum(damage), BN.BICYCLE_DAMAGE)
                self.assertEqual(skids, 3)
                self.assertAlmostEqual(self.a.x, origin)
                self.assertIsNone(self.a.ride)
                self.assertGreater(self.a.skill_cooldown, 0)

    def test_route_stays_on_stage_and_round_reset_clears_it(self):
        self.setup_arena((BEN, BHU)); self.a.x, self.b.x = 60, 600
        self.tick(A(skill=True))
        self.assertTrue(all(48 <= x <= S.WIDTH - 48 for x in self.a.ride.points))
        self.arena.synchronize(replace(self.auth.snapshot, state=S.ROUND_OVER))
        self.assertFalse(self.arena.ability_objects)
        self.assertIsNone(self.a.ride)


class TripleOrbitalTests(Harness):
    def start(self, pair=(BEN, BHU)):
        self.setup_arena(pair); self.a.special_gauge = 100
        self.tick(A(special=True))
        self.assertEqual(self.a.ability, 'orbital')                              # immediate
        self.assertEqual(len(self.arena.orbitals), 1)
        return self.arena.orbitals[0]

    def run_until_done(self, right=None):
        for _ in range(int(BN.ORBITAL_SECONDS / S.STEP) + 10):
            self.tick(None, right(self) if right else None)
            if not self.arena.orbitals:
                return

    def test_constants(self):
        self.assertEqual((BN.STRIKE_1_WARNING, BN.STRIKE_2_WARNING), (.25, .25))
        self.assertGreaterEqual(BN.STRIKE_3_WARNING, .5)
        self.assertEqual(len(BN.STRIKE_TIMES), 3)
        self.assertEqual(BN.ULTIMATE_DAMAGE, 36)
        shares = [p.damage / BN.ULTIMATE_DAMAGE for p in BN.STRIKE_PROFILES]
        for got, want in zip(shares, (.25, .30, .45)):
            self.assertAlmostEqual(got, want, delta=.02)
        self.assertEqual(BN.STRIKE_PROFILES[2].reaction.value, 'knockdown')

    def test_each_strike_locks_the_current_position_without_prediction(self):
        o = self.start()
        self.b.x = 700
        positions = {}
        for _ in range(int(BN.ORBITAL_SECONDS / S.STEP)):
            before = [s.locked_x for s in o.strikes]
            self.tick(None, A(S.LEFT))                                           # constant velocity
            for s, b in zip(o.strikes, before):
                if b is None and s.locked_x is not None:
                    positions[s.index] = (s.locked_x, self.b.x)
            for s in o.strikes:                                                  # a lock never changes
                if s.index in positions:
                    self.assertEqual(s.locked_x, positions[s.index][0])
            if not self.arena.orbitals:
                break
        self.assertEqual(sorted(positions), [0, 1, 2])
        for locked, now in positions.values():                                    # the CURRENT x ...
            self.assertAlmostEqual(locked, now, delta=S.SPEED * S.STEP + .01)     # ... not x + v * warning
        self.assertNotEqual(positions[0][0], positions[1][0])                     # II re-acquires
        self.assertEqual(o.fired_count, 3)

    def test_opponent_moves_during_warnings_and_can_dodge_each_strike(self):
        o = self.start()
        dodged = []
        for index in range(3):
            st = o.strikes[index]
            while st.locked_x is None:
                self.tick()
            x0 = self.b.x
            while o.age < st.fire_time:                                          # walk out of the zone
                go = A(S.LEFT) if self.b.x < st.locked_x + (1 if index == 0 else 0) and self.b.x > 120 else A(S.RIGHT)
                self.tick(None, go)
            self.assertNotEqual(self.b.x, x0)                                    # NOT frozen
            self.tick(n=int(BN.BEAM_ACTIVE / S.STEP) + 2)
            dodged.append(st.result)
        self.run_until_done()
        self.assertEqual(self.auth.snapshot.hp2, 100 - sum(BN.STRIKE_PROFILES[i].damage
                                                           for i, r in enumerate(dodged) if r == 'hit'))
        self.assertIn(None, dodged[:2])                                         # a 0.25 s strike CAN be dodged
        self.assertIsNone(dodged[2])                                             # the finisher too

    def test_cpu_walks_out_of_locked_zones(self):
        o = self.start()
        cpu = AbilityCPU()
        self.b.x = self.a.x + 300
        away = []
        for _ in range(int(BN.ORBITAL_SECONDS / S.STEP) + 10):
            command = cpu.decide(self.arena, self.auth.snapshot)
            zone = o.threat()
            free = not (self.b.stun or self.b.ability or self.b.attack or self.b.reaction)
            if zone and zone[0] - 36 < self.b.x < zone[1] + 36 and free:
                centre = (zone[0] + zone[1]) / 2
                away.append(bool(command.mask & (S.LEFT if self.b.x < centre else S.RIGHT)))
            self.tick(None, command)
            if not self.arena.orbitals:
                break
        self.assertTrue(away)
        self.assertGreater(sum(away) / len(away), .9)                            # walks out, never in
        self.assertIn(None, [s.result for s in o.strikes])                        # dodged at least one

    def test_one_hit_per_strike_blocking_and_invulnerability(self):
        self.start(); self.run_until_done()
        self.assertEqual(self.auth.snapshot.hp2, 64)                             # 9 + 11 + 16, once each
        o = self.start(); self.run_until_done(lambda t: A(S.BLOCK))
        self.assertEqual(self.auth.snapshot.hp2, 64)                             # held guard: no effect (parry system)
        o = self.start()
        for _ in range(int(BN.ORBITAL_SECONDS / S.STEP) + 10):
            self.b.invulnerable = 1.0
            self.tick()
        self.assertEqual(self.auth.snapshot.hp2, 100)
        self.assertEqual([s.result for s in o.strikes], [None, None, None])

    def test_protected_cast_then_normal_play_and_no_restart(self):
        self.start()
        self.assertTrue(self.a.protected_casting)
        x = self.a.x
        self.tick(A(S.RIGHT, special=True, punch=True, skill=True), n=60)
        self.assertEqual(self.a.x, x)
        self.assertEqual(len(self.arena.orbitals), 1)                            # no second satellite
        self.tick(n=int(BN.ORBITAL_SECONDS / S.STEP))
        self.assertFalse(self.a.ability); self.assertFalse(self.a.protected_casting)
        self.assertTrue(self.a.hittable)                                         # not permanently invulnerable
        self.assertFalse(self.arena.orbitals)

    def test_ko_and_round_reset_clean_up(self):
        o = self.start()
        self.tick(n=int(1.0 / S.STEP))
        self.b.defeated = True
        self.tick(n=int(1.0 / S.STEP))
        self.assertFalse(self.arena.orbitals)
        self.assertFalse(self.a.ability)                                         # ended early, cleanly
        o = self.start()
        self.arena.synchronize(replace(self.auth.snapshot, state=S.ROUND_OVER))
        self.assertFalse(self.arena.orbitals)
        self.assertFalse(self.a.ability)


class SessionTests(unittest.TestCase):
    def test_cutin_pauses_both_then_the_opponent_is_free(self):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = [c.id for c in session.flow.roster].index('professor_benoit')
        from game1.flow import CONFIRM
        session.flow.update(.01, {CONFIRM}); session.flow.cpu = BHU; session.start_fight()
        session.authority.advance(3); session.synchronize(); session.block_controls = False
        a, b = session.arena.fighters
        b.x = a.x + 400
        session.computer.decide = lambda *args, **kw: A(S.RIGHT)

        class Silent:
            def play(self, n): pass
        step = lambda c=None: session.simulate(S.STEP, S.STEP, c or A(), True, Silent())
        a.special_gauge = 100
        step(A(special=True))
        self.assertIsNotNone(session.arena.cinematics.active)
        x = b.x
        while session.arena.cinematics.active is not None:
            step()
            self.assertEqual(b.x, x)                                             # paused during the cut-in
        for _ in range(int(BN.ORBITAL_INTRO / S.STEP) + 10):
            step()
        self.assertGreater(b.x, x)                                               # moving during the strikes


@unittest.skipIf(pg is None, 'pygame unavailable')
class RenderTests(Harness):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init(); pg.display.set_mode((S.WIDTH, S.HEIGHT))
        from game1.renderer import Renderer
        cls.renderer = Renderer()
        cls.renderer.set_characters((BEN, BHU))
        cls.v = cls.renderer.visuals['professor_benoit']

    def body(self, left=None, right=None):
        self.tick(left, right)
        self.t += S.STEP
        layer = pg.Surface((S.WIDTH, S.HEIGHT), pg.SRCALPHA)
        self.v.draw_fighter(layer, self.a, 100, self.t)
        return layer

    def begin(self, flip):
        self.setup_arena((BEN, BHU))
        if flip:
            self.a.x, self.b.x = 900, 400
        self.t = 10.0 + flip

    def test_idle_is_stationary_both_directions(self):
        for flip in (False, True):
            with self.subTest(facing_left=flip):
                self.begin(flip)
                heads, torsos = [], []
                for i in range(int(2.0 / S.STEP)):
                    layer = self.body()
                    if i % 6 == 0:
                        h, t = head_and_torso(layer)
                        heads.append(h); torsos.append(t)
                self.assertLessEqual(max(heads) - min(heads), 3, heads)
                self.assertLessEqual(max(torsos) - min(torsos), 3, torsos)

    def test_shield_appears_on_first_frame_and_holds_perfectly_still(self):
        for flip in (False, True):
            with self.subTest(facing_left=flip):
                self.begin(flip)
                self.body(A(S.DOWN))
                name, index, shield = self.v.drawn[id(self.a)]
                self.assertEqual(name, 'character/bicycle_shield_raise')
                self.assertTrue(self.v.shield_table[shield[0]][shield[1]]['attached'])   # bike already in hand
                for _ in range(int(.3 / S.STEP)):
                    self.body(A(S.DOWN))
                frames = set()
                for i in range(int(1.0 / S.STEP)):
                    layer = self.body(A(S.DOWN))
                    if i % 10 == 0:
                        frames.add(pg.image.tobytes(layer.subsurface(pg.Rect(self.a.x - 160, 300, 320, 290)), 'RGBA'))
                self.assertEqual(len(frames), 1)                                  # pixel-identical hold
                box = layer.get_bounding_rect(min_alpha=128)
                facing = self.a.facing
                self.assertGreater((box.centerx - self.a.x) * facing, 0)          # bike out in front
                self.assertGreater(box.width, 180)                                # the full bicycle

    def test_shield_impact_then_back_to_hold_and_release_then_idle(self):
        self.begin(False); self.b.x = self.a.x + 90
        for _ in range(30):
            self.body(A(S.DOWN))
        self.body(A(S.DOWN), A(punch=True))
        seen = []
        for _ in range(60):
            self.body(A(S.DOWN)); seen.append(self.v.drawn[id(self.a)][0])
        self.assertIn('character/bicycle_shield_impact', seen)
        self.assertEqual(seen[-1], 'character/bicycle_shield_hold')
        seen = []
        for _ in range(60):
            self.body(); seen.append(self.v.drawn[id(self.a)][0])
        self.assertFalse(self.a.blocking)
        self.assertIn('character/bicycle_shield_release', seen)
        self.assertEqual(seen[-1], 'character/idle')

    def test_shield_bike_is_the_skill_bike_design(self):
        meta = self.v.lib.meta
        hold = meta['bicycle/shield_hold']['frames'][0]['visible_size']
        roll = meta['bicycle/skill_rolling']['frames'][0]['visible_size']
        self.assertEqual(hold, roll)                                             # same 718 x 442 raster

    def test_attacks_keep_feet_planted(self):
        from game1.tests.test_habtamu_pack import measure
        for flip in (False, True):
            with self.subTest(facing_left=flip):
                self.begin(flip); self.b.x = self.a.x + (-90 if flip else 90)
                lib, seen = self.v.lib, []
                original = lib.blit

                def spy(s, name, sx, sy, index, x, y, facing=1, alpha=None):
                    if name.startswith('character/'):
                        seen.append((name, index, x, y, facing))
                    return original(s, name, sx, sy, index, x, y, facing, alpha)
                lib.blit = spy
                try:
                    presses = {0: A(punch=True), 20: A(punch=True), 44: A(kick=True)}
                    for i in range(100):
                        self.body(presses.get(i))
                finally:
                    lib.blit = original
                heels = []
                for name, index, x, y, facing in seen:
                    if '/attack_' in name or name.endswith('/idle'):
                        image, anchor = lib.get(name, 162 / 550, 162 / 550, index, facing)
                        heels.append(measure(image, anchor, x, y, facing)[0])
                self.assertLessEqual(max(heels) - min(heels), 4, sorted(set(heels)))

    def test_warning_rings_match_the_damaging_width(self):
        from game1.benoit_pack_visuals import VFX, S1, S3
        lib = self.v.lib
        for key, width in ((S1 + 'ground_warning', BN.STRIKE_WIDTHS[0]), (S1 + 'ground_warning@2', BN.STRIKE_WIDTHS[1]),
                           (S3 + 'wide_area_warning', BN.STRIKE_WIDTHS[2])):
            sx, sy = VFX[key]
            name = key.split('@')[0]
            image, _ = lib.get(name, sx, sy, 3)
            self.assertLessEqual(abs(image.get_bounding_rect(min_alpha=1).width - width), 4)

    def test_whole_ultimate_draws_and_leaves_nothing_behind(self):
        self.setup_arena((BEN, BHU)); self.a.special_gauge = 100
        self.tick(A(special=True))
        canvas = pg.Surface((S.WIDTH, S.HEIGHT))
        snap = self.auth.snapshot
        drawn = 0
        for i in range(int(BN.ORBITAL_SECONDS / S.STEP) + 5):
            self.tick()
            if i % 15 == 0:
                self.renderer.draw(canvas, self.arena, self.auth.snapshot, 20 + i * S.STEP, 'keyboard', '', False)
                drawn += 1
        self.assertGreater(drawn, 20)
        self.assertFalse(self.arena.orbitals)
        layer = pg.Surface((S.WIDTH, S.HEIGHT), pg.SRCALPHA)
        self.v.draw_effects(layer, self.arena, 99)
        self.assertEqual(layer.get_bounding_rect().width, 0)                     # no lingering effects

    def test_bike_wheels_follow_distance(self):
        bike = BN.Bicycle(0, 640, 1, 1, age=1.0)
        from game1.benoit_pack_visuals import WHEEL_STEP
        phases = {int(d / WHEEL_STEP) % 8 for d in range(0, 400, 10)}
        self.assertEqual(len(phases), 8)
        canvas = pg.Surface((S.WIDTH, S.HEIGHT))
        for d in (0, WHEEL_STEP * 3):
            bike.distance = d
            self.v.draw_bicycle(canvas, bike, 1.0)


class RegressionTests(Harness):
    def test_every_other_character_still_fights(self):
        for c in (BHU, BEL, FAT, HAB, JUN, DEO):
            with self.subTest(c=c.id):
                self.setup_arena((c, BEN)); self.b.x = self.a.x + 100
                self.tick(A(punch=True)); self.tick(n=40)
                self.assertLess(self.auth.snapshot.hp2, 100)
                self.a.special_gauge = 100
                self.b.x = self.a.x + 420
                self.tick(n=40)
                if c is BEL:      # his ultimate needs an eligible turret: check his skill here
                    self.tick(A(skill=True))                                     # (test_bellows covers the rest)
                    self.assertTrue(self.a.ability or self.a.turrets)
                    continue
                self.tick(A(special=True))
                self.assertTrue(self.a.ability)

    def test_hardware_damage_values_are_representable(self):
        from game1.combat import hardware_damage_packets
        for p in BN.STRIKE_PROFILES + tuple(s.profile for s in BN.BENOIT_ATTACKS.values()):
            for amount in (p.damage, p.chip):
                if amount:
                    self.assertTrue(hardware_damage_packets(amount))


if __name__ == '__main__':
    unittest.main()
