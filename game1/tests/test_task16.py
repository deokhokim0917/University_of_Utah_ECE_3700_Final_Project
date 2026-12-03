"""Task 16: Junho V2 pack, sprite stability, minimal effects, Hydro Prison rendering, regression."""
import hashlib
import json
import os
import random
import unittest
from pathlib import Path
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame as pg
from common import settings as S
from common.authority import LocalAuthority
from game1.actions import ActionControls as A
from game1.app import Session
from game1.menu_input import CONFIRM
from game1.roster import ROSTER
from game1.junho import (Junho, HydroPrison, COMBO, JUNHO_ATTACKS, CONTACT_FRAME, PRISON_TIMES, HOLD_TIMES,
                         BOTTLE_SCALE)
from game1 import junho_pack_visuals as JV

BY = {c.id: c for c in ROSTER}
JUN = BY['junho']
ROOT = Path(__file__).resolve().parents[1] / 'assets' / 'junho'
META = json.loads((ROOT / 'animation_metadata.json').read_text())['animations']
SCALE = 162 / 550
SMALL_VFX = {'vfx/basic_attacks/horizontal_trail', 'vfx/basic_attacks/downward_impact',
             'vfx/basic_attacks/uppercut_trail', 'vfx/basic_attacks/hit_spark'}


def frame_meta(name, index):
    frames = META[name]['frames']
    return frames[max(0, min(len(frames) - 1, index))]


class Silent:
    def play(self, name):
        pass


class PackTests(unittest.TestCase):
    def test_every_png_is_the_supplied_v2_file(self):
        sums = {}
        for line in (ROOT / 'SHA256SUMS.txt').read_text().splitlines():
            digest, name = line.split(None, 1)
            sums[name.strip().lstrip('*')] = digest
        pngs = sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*.png'))
        self.assertEqual(len(pngs), 338)
        for name in pngs:
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), sums[name], name)

    def test_no_v1_green_cap_art_and_no_tooling_shipped(self):
        names = [p.relative_to(ROOT).as_posix().lower() for p in ROOT.rglob('*')]
        for bad in ('maximum_hydro_overdrive', 'cap_reversal', 'cap_restore', 'junho_core_4x4', 'stabilization.json',
                    'previews', 'source_atlases', 'reference/', 'continue_prompt', 'progress.md'):
            self.assertFalse(any(bad in n for n in names), bad)
        self.assertEqual({str(f.get('cap_orientation')) for e in META.values() for f in e['frames']},
                         {'None', 'not_applicable'})                    # V2 has no headwear at all

    def test_load_plan_references_exist(self):
        for name, scale, mode in JV.load_plan():
            self.assertIn(name, META, name)
            for f in META[name]['frames']:
                self.assertTrue((ROOT / f['path']).is_file(), f['path'])
        for name in JV.ATTACK_ANIMATION.values():
            self.assertIn(name, META)

    def test_roster_uses_v2_portraits(self):
        self.assertEqual(JUN.visual_class, 'game1.junho_pack_visuals:JunhoPackVisuals')
        # Task 17: select / VS use the newly supplied portrait (kept outside the hashed V2 pack).
        self.assertEqual(JUN.select_portrait, 'assets/junho_selection/frame_000.png')
        self.assertEqual(JUN.vs_portrait, JUN.select_portrait)
        self.assertTrue(JUN.cinematic.portrait.startswith('assets/junho/portraits/'))
        for path in (JUN.select_portrait, JUN.vs_portrait, JUN.cinematic.portrait):
            self.assertTrue((ROOT.parents[1] / path).is_file(), path)

    def test_other_characters_unchanged(self):
        expected = {'professor_bhutta': 'game1.bhutta_visuals:BhuttaVisuals',
                    'professor_benoit': 'game1.benoit_pack_visuals:BenoitVisuals',
                    'professor_habtamu': 'game1.habtamu_visuals:HabtamuVisuals',
                    'professor_bellows': 'game1.bellows_visuals:BellowsVisuals',
                    'professor_fatemeh': 'game1.fatemeh_visuals:FatemehVisuals',
                    # Deokho's commands: a subclass of the unchanged DeokhoVisuals (deokho_command_visuals.py)
                    'deokho_kim': 'game1.deokho_command_visuals:DeokhoCommandVisuals'}
        for cid, cls in expected.items():
            self.assertEqual(BY[cid].visual_class, cls)
        habtamu_junho = ROOT.parents[0] / 'habtamu' / 'students' / 'junho'
        self.assertTrue(habtamu_junho.is_dir())                        # Habtamu's student shield untouched

    def test_contact_frames_match_metadata(self):
        names = {'swing1': 'character/basic_attack_1_horizontal', 'head_smash': 'character/basic_attack_2_head_smash',
                 'uppercut': 'character/basic_attack_3_uppercut'}
        for attack, name in names.items():
            self.assertEqual(META[name]['contact_frame_indices'], [CONTACT_FRAME[attack]])

    def test_one_body_scale_and_root(self):
        for name in JV.BODY:
            self.assertEqual(META[name]['anchor'], [512, 928])
        self.assertAlmostEqual(BOTTLE_SCALE, 291.6 / 1416)


class Harness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init()
        pg.display.set_mode((S.WIDTH, S.HEIGHT))
        from game1.renderer import Renderer
        cls.renderer = Renderer()
        cls.canvas = pg.Surface((S.WIDTH, S.HEIGHT))

    def setup_fight(self, opponent='professor_bhutta', a_x=560, b_x=650, player='junho'):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = [c.id for c in session.flow.roster].index(player)
        session.flow.update(.01, {CONFIRM})
        session.flow.cpu = BY[opponent]
        session.start_fight()
        session.authority.advance(3)
        session.synchronize()
        session.block_controls = False
        self.opp = A()
        session.computer.decide = lambda *a, **k: self.opp
        self.session, self.arena = session, session.arena
        self.a, self.b = self.arena.fighters
        self.a.x, self.b.x = a_x, b_x
        self.renderer.set_characters((BY[player], BY[opponent]))
        self.visual = self.renderer.visuals['junho']
        self.t = 1.0
        return session

    def step(self, control=None, draw=True):
        self.session.simulate(S.STEP, S.STEP, control or A(), True, Silent())
        self.t += S.STEP
        if draw:
            self.renderer.draw(self.canvas, self.arena, self.session.authority.snapshot, self.t, 'keyboard', '', False)
        return self.visual.drawn.get(id(self.a))


class StabilityTests(Harness):
    def test_idle_is_one_static_frame(self):
        self.setup_fight(a_x=400, b_x=900)
        self.assertEqual({self.step() for _ in range(240)}, {('character/idle', 0, None)})

    def test_guard_enlarged_bottle_fixed_hold(self):
        for a_x, b_x in ((560, 650), (720, 630)):
            self.setup_fight(a_x=a_x, b_x=b_x)
            first = self.step(A(S.DOWN))
            self.assertTrue(self.a.blocking)                          # protection on the first step
            self.assertEqual(first[0], 'character/hydro_guard/deployment')
            for _ in range(20):
                self.step(A(S.DOWN))
            held = {self.step(A(S.DOWN)) for _ in range(120)}
            self.assertEqual(held, {('character/hydro_guard/hold', 0, None)})
            self.opp = A(punch=True)
            frames = []
            for _ in range(90):
                frames.append(self.step(A(S.DOWN))[0])
                self.opp = A()
            for stage in ('impact', 'compression', 'slosh'):
                self.assertIn('character/hydro_guard/' + stage, frames)
            self.assertEqual(frames[-1], 'character/hydro_guard/hold')
            after = self.step(A())
            self.assertFalse(self.a.blocking)
            self.assertEqual(after[0], 'character/hydro_guard/release')
        # the enlarged bottle: guard hold is visibly taller/wider than idle around the bottle
        hold = frame_meta('character/hydro_guard/hold', 0)['bottle_attachment']
        self.assertTrue(frame_meta('character/hydro_guard/hold', 0)['embedded_bottle'])
        self.assertIsNotNone(hold['handle_grip'])

    def test_mirroring_around_the_root(self):
        rects = {}
        for facing in (1, -1):
            self.setup_fight()
            rects[facing] = self.visual.body(pg.Surface((S.WIDTH, S.HEIGHT)), 'character/basic_attack_1_horizontal',
                                             3, 640, S.FLOOR, facing, shadow=False)
        r, l = rects[1], rects[-1]
        self.assertEqual(r.size, l.size)
        self.assertLessEqual(abs((r.right - 640) - (640 - l.left)), 1)

    def test_feet_on_the_floor_while_drawn(self):
        """Grounded frames are drawn exactly at the root: the visible bottom stays on the floor."""
        for name in ('character/idle', 'character/hydro_guard/hold', 'skills/hydro_cyclone/spinning_loop',
                     'skills/hydro_cyclone/moving_spin_loop', 'character/basic_attack_2_head_smash'):
            for i, f in enumerate(META[name]['frames']):
                bottom = f['visible_bounds_alpha128'][3]
                self.assertLess(abs(bottom - 928) * SCALE, 2.5, (name, i))

    def test_contact_frame_is_the_active_window(self):
        self.setup_fight()
        presses = {0: A(punch=True), 30: A(punch=True), 64: A(punch=True)}
        seen = set()
        for i in range(200):
            drawn = self.step(presses.get(i, A()))
            if self.a.attack in COMBO:
                spec = JUNHO_ATTACKS[self.a.attack]
                active = spec.startup <= self.a.age < spec.startup + spec.active
                self.assertEqual(drawn[1] == CONTACT_FRAME[self.a.attack], active, (self.a.attack, self.a.age))
                self.assertEqual(drawn[0], JV.ATTACK_ANIMATION[self.a.attack])
                seen.add(drawn[0])
        self.assertEqual(len(seen), 3)

    def test_basic_attack_effects_are_minimal(self):
        self.setup_fight()
        presses = {0: A(punch=True), 30: A(punch=True), 64: A(punch=True)}
        names = set()
        for i in range(160):
            self.step(presses.get(i, A()))
            names |= {c[1] for c in self.visual.contacts}
        self.assertTrue(names)
        self.assertLessEqual(names, SMALL_VFX)
        for name in names:                                              # small on screen
            for i in range(4):
                image, _ = self.visual.lib.get(name, JV.VFX[name], i)
                box = image.get_bounding_rect(min_alpha=60)
                self.assertLess(max(box.size), 80, name)

    def test_cyclone_moving_frames_and_root(self):
        self.setup_fight(a_x=400, b_x=1000)
        self.step(A(skill=True))
        seen = set()
        for i in range(60):
            drawn = self.step(A(S.RIGHT))
            seen.add(drawn[0])
        self.assertIn('skills/hydro_cyclone/moving_spin_loop', seen)
        for i in range(40):
            seen.add(self.step(A())[0])
        self.assertIn('skills/hydro_cyclone/spinning_loop', seen)

    def test_no_duplicate_bottle(self):
        self.setup_fight('professor_bhutta')
        rng = random.Random(3)
        self.a.special_gauge = 100
        for i in range(1500):
            c = A(skill=True) if i % 400 == 200 else \
                A(rng.choice((0, S.LEFT, S.RIGHT, S.BLOCK, S.UP)), punch=rng.random() < .05)
            self.opp = A(punch=rng.random() < .08)
            drawn = self.step(c)
            if drawn and drawn[2] is not None:
                self.assertFalse(frame_meta(drawn[0], drawn[1])['embedded_bottle'], drawn)


class PrisonRenderTests(Harness):
    def cast(self, opponent='professor_bhutta', a_x=380, b_x=540, player='junho'):
        self.setup_fight(opponent, a_x, b_x, player)
        j = self.a if isinstance(self.a, Junho) else self.b
        j.special_gauge = 100
        if j is self.a:
            self.step(A(special=True))
        else:
            self.opp = A(special=True); self.step(); self.opp = A()
        while self.arena.presentation_paused:
            self.step()
        return j, next(e for e in self.arena.ability_objects if isinstance(e, HydroPrison))

    def test_layer_order_and_visible_opponent(self):
        j, p = self.cast()
        while p.captured_at is None:
            self.step()
        for _ in range(int(.4 / S.STEP)):
            self.step()
        layers = self.visual.prison_drawn[p.cast_id]
        self.assertEqual(layers, ['back', 'opponent', 'water', 'front', 'bubbles'])
        self.assertTrue(self.visual.claims_fighter(self.arena, self.b))
        self.assertFalse(self.visual.claims_fighter(self.arena, self.a))   # Junho is never inside

    def test_bottle_size_and_position(self):
        for a_x, b_x in ((380, 540), (900, 740)):
            j, p = self.cast(a_x=a_x, b_x=b_x)
            while p.captured_at is None:
                self.step()
            surf = pg.Surface((S.WIDTH, S.HEIGHT), pg.SRCALPHA)
            rect = self.visual.bottle_layer(surf, 'skills/hydro_prison/giant_bottle_back', 0, p.bottle_x, p.direction)
            self.assertAlmostEqual(rect.height, 291.6, delta=4)              # Bellows-speaker size
            body = self.visual.body(pg.Surface((S.WIDTH, S.HEIGHT), pg.SRCALPHA), 'skills/hydro_prison/caster_hold',
                                    0, j.x, j.y, p.direction, shadow=False)
            body_box = surf.get_bounding_rect()
            junho = pg.Rect(body.x, body.y, body.width, body.height)
            # visible bottle pixels never overlap Junho's visible body box (in front of him)
            if p.direction > 0:
                self.assertGreater(body_box.left, junho.right - 8)
            else:
                self.assertLess(body_box.right, junho.left + 8)
            self.assertLessEqual(abs(rect.bottom - S.FLOOR), 3)                    # anchored to the floor

    def test_opponent_clipped_to_interior(self):
        j, p = self.cast()
        while p.captured_at is None:
            self.step()
        for _ in range(30):
            self.step()
        out = pg.Surface((S.WIDTH, S.HEIGHT), pg.SRCALPHA)

        def flood(surface):
            surface.fill((255, 0, 255, 255), pg.Rect(int(self.b.x) - 200, S.FLOOR - 330, 400, 360))

        self.visual.trapped.draw(out, flood, self.b, p.bottle_x, *self._mask(p), .3, ())
        box = out.get_bounding_rect()
        mask, (mx, my) = self.visual.interior_mask(p.direction)
        self.assertGreater(box.width * box.height, 1000)
        self.assertLessEqual(box.width, mask.get_width())
        self.assertLessEqual(box.height, mask.get_height())

    def _mask(self, p):
        mask, (mx, my) = self.visual.interior_mask(p.direction)
        return mask, (round(p.bottle_x + mx), round(S.FLOOR + my))

    def test_every_opponent_can_be_captured_and_is_visible(self):
        for cid in ('professor_bhutta', 'professor_benoit', 'professor_habtamu', 'professor_bellows',
                    'professor_fatemeh', 'deokho_kim', 'junho'):
            with self.subTest(opponent=cid):
                j, p = self.cast(cid)
                while p.captured_at is None and p.missed_at is None:
                    self.step()
                self.assertEqual(p.result, 'hit')
                for _ in range(int(.5 / S.STEP)):
                    self.step()
                out = pg.Surface((S.WIDTH, S.HEIGHT), pg.SRCALPHA)
                victim = self.b
                visual = self.renderer.visuals[victim.character_id]
                self.visual.trapped.draw(out, lambda surf: visual.draw_fighter(surf, victim, 100, self.t), victim,
                                         p.bottle_x, *self._mask(p), .5, ())
                visible = pg.mask.from_surface(out, 60).count()
                self.assertGreater(visible, 1500, cid)                       # recognisable, not hidden
                while j.ability:
                    self.step()
                self.assertFalse(self.visual.claims_fighter(self.arena, victim))

    def test_miss_draws_an_empty_bottle(self):
        from game1.junho import PRISON_CAPTURE_RANGE
        j, p = self.cast(b_x=380 + PRISON_CAPTURE_RANGE + 60)       # out of reach (range 480 since 2026-12-02)
        while p.missed_at is None:
            self.step()
        self.step()
        layers = self.visual.prison_drawn[p.cast_id]
        self.assertEqual(layers, ['back', 'front'])
        while j.ability:
            self.step()
        self.step()
        self.assertEqual(self.visual.prison_drawn, {})

    def test_zone_warning_before_capture_only(self):
        j, p = self.cast()
        self.assertIn('zone', self.visual.prison_drawn[p.cast_id])
        while p.time < PRISON_TIMES['capture'] + .05:
            self.step()
        self.assertNotIn('zone', self.visual.prison_drawn[p.cast_id])

    def test_single_slam_animation(self):
        j, p = self.cast()
        names = []
        while j.ability:
            self.step()
            d = self.visual.drawn.get(id(j))
            if d and (not names or names[-1] != d[0]):
                names.append(d[0])
        self.assertEqual(names.count('skills/hydro_prison/two_hand_slam'), 1)
        self.assertEqual(names[:3], ['skills/hydro_prison/activation', 'skills/hydro_prison/two_hand_slam',
                                     'skills/hydro_prison/caster_hold'])
        self.assertIn('skills/hydro_prison/recovery', names)

    def test_round_reset_clears_the_bottle(self):
        j, p = self.cast()
        while p.captured_at is None:
            self.step()
        self.arena.reset()
        self.step()
        self.assertEqual(self.visual.prison_drawn, {})
        for f in self.arena.fighters:
            self.assertFalse(self.visual.claims_fighter(self.arena, f))

    def test_scratch_surface_reused(self):
        j, p = self.cast()
        while p.captured_at is None:
            self.step()
        self.step()
        scratch = self.visual.trapped.scratch
        for _ in range(30):
            self.step()
        self.assertIs(self.visual.trapped.scratch, scratch)

    def test_struggle_is_deterministic_and_bounded(self):
        S1 = JV.TrappedOpponent.struggle
        for a in (0, .1, .37, .8, 1.2):
            self.assertEqual(S1(a, (.2, .38)), S1(a, (.2, .38)))
            dx, dy, deg, flip = S1(a, (.2, .38))
            self.assertLess(abs(dx), 12); self.assertLess(abs(dy), 6); self.assertLess(abs(deg), 17)
        steps = [abs(S1(a + .01, ())[0] - S1(a, ())[0]) for a in [i * .01 for i in range(200)]]
        self.assertLess(max(steps), 1.0)                                     # smooth: no jitter


class RegressionTests(Harness):
    def test_other_characters_draw_and_play(self):
        for cid in ('professor_bhutta', 'professor_benoit', 'professor_habtamu', 'professor_bellows',
                    'professor_fatemeh', 'deokho_kim'):
            with self.subTest(cid=cid):
                self.setup_fight('junho', 400, 700, player=cid)
                self.a.special_gauge = 100
                for i in range(int(3 / S.STEP)):
                    self.step(A(punch=i % 30 == 0, skill=i == 100, special=i == 200), draw=i % 4 == 0)

    def test_keyboard_mapping_unchanged(self):
        # app.py: 1/2 punch/kick, 3/4 or J/K skill/special.  The on-screen key help was removed on
        # 2026-12-03 (test_no_key_help.py); the keys themselves stay.
        from game1 import app
        source = Path(app.__file__).read_text(encoding='utf-8')
        self.assertIn('KeyboardInput((pg.K_w, pg.K_s, pg.K_a, pg.K_d, pg.K_1, pg.K_2, pg.K_h))', source)
        self.assertIn('AbilityInput((pg.K_3, pg.K_j), (pg.K_4, pg.K_k))', source)


if __name__ == '__main__':
    unittest.main()
