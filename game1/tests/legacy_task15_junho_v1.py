"""Task 15: Junho complete integration - pack, animation stability, cap rule, cleanup, regression."""
# RETIRED (2026-11-28): Junho V1 (HydroOverdrive, green cap) was replaced by Junho V2 in Task 16,
# so this module's imports no longer exist. Renamed from test_task15.py so it is not collected;
# the current Junho is covered by test_task16.py, test_task17.py and test_junho.py.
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
from common.protocol import Snapshot
from game1.actions import ActionControls as A
from game1.app import Session
from game1.menu_input import CONFIRM
from game1.roster import ROSTER, SelectedArena
from game1.stabilization import FrameStabilizer
from game1.junho import (Junho, HydroOverdrive, HydroCyclone, JUNHO_ATTACKS, COMBO, OVERDRIVE_DAMAGE, CYCLONE_DAMAGE,
                         COMBO_DAMAGE, SEQUENCE_TIMES, ACTIVATION_SECONDS, RUSH_TIMES, MISS_TIMES, DASH_WARNING)
from game1 import junho_pack_visuals as JV

BY = {c.id: c for c in ROSTER}
JUN = BY['junho']
ROOT = Path(__file__).resolve().parents[1] / 'assets' / 'junho'
META = json.loads((ROOT / 'animation_metadata.json').read_text())['animations']
SCALE = 162 / 550


def frame_meta(name, index):
    frames = META[name]['frames']
    return frames[max(0, min(len(frames) - 1, index))]


class PackTests(unittest.TestCase):
    def test_every_gameplay_png_is_the_supplied_file(self):
        """No new / edited image: each PNG matches the pack's own SHA256SUMS."""
        sums = {}
        for line in (ROOT / 'SHA256SUMS.txt').read_text().splitlines():
            digest, name = line.split('  ', 1)
            sums[name] = digest
        pngs = sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*.png'))
        self.assertEqual(len(pngs), 312)
        for name in pngs:
            self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), sums[name], name)

    def test_non_gameplay_folders_not_shipped(self):
        for folder in ('previews', 'production', 'source_atlases', 'references'):
            self.assertFalse((ROOT / folder).exists(), folder)

    def test_load_plan_covers_existing_animations(self):
        plan = JV.load_plan()
        for name, scale, mode in plan:
            self.assertIn(name, META, name)
            for f in META[name]['frames']:
                self.assertTrue((ROOT / f['file']).is_file(), f['file'])
        names = {n for n, _, _ in plan}
        for need in ('character/idle', 'character/hydro_guard_hold', 'skills/hydro_cyclone/spin',
                     'skills/maximum_hydro_overdrive/cap_reversal', 'skills/maximum_hydro_overdrive/cap_restore',
                     'skills/maximum_hydro_overdrive/final_kick', 'props/water_bottle/empty_upright',
                     'ui/hydration_level_100', 'ui/overdrive_activated'):
            self.assertIn(need, names)
        self.assertFalse(any('preview' in f.as_posix() for root, files, *_ in JV.cache_plans() for f in map(Path, files)))

    def test_roster_entry(self):
        self.assertEqual(JUN.visual_class, 'game1.junho_pack_visuals:JunhoPackVisuals')
        self.assertIsNone(JUN.sprite_sheet)
        self.assertTrue(JUN.cinematic.portrait.endswith('portraits/ultimate_forward/frame_000.png'))
        self.assertEqual(META['portraits/ultimate_forward']['frames'][0]['cap_orientation'], 'forward')

    def test_other_characters_visuals_unchanged(self):
        expected = {'professor_bhutta': 'game1.bhutta_visuals:BhuttaVisuals',
                    'professor_benoit': 'game1.benoit_pack_visuals:BenoitVisuals',
                    'professor_habtamu': 'game1.habtamu_visuals:HabtamuVisuals',
                    'professor_bellows': 'game1.bellows_visuals:BellowsVisuals',
                    'professor_fatemeh': 'game1.fatemeh_visuals:FatemehVisuals',
                    'deokho_kim': 'game1.deokho_visuals:DeokhoVisuals'}
        for cid, cls in expected.items():
            self.assertEqual(BY[cid].visual_class, cls)


class StabilityDataTests(unittest.TestCase):
    def test_drawn_at_rig_root(self):
        stab = FrameStabilizer(ROOT)
        self.assertTrue(stab.modes)
        self.assertEqual(set(stab.modes.values()), {'none'})
        for name, values in stab.offsets.items():
            self.assertTrue(all(v == 0 for v in values), name)

    def test_feet_stay_on_the_root(self):
        """Feet midpoint of grounded idle / guard / combo / Cyclone frames within 10 world px of the root."""
        for name in ('character/idle', 'character/hydro_guard_start', 'character/hydro_guard_hold',
                     'character/hydro_guard_impact', 'character/basic_attack_1_horizontal',
                     'character/basic_attack_2_reverse', 'character/basic_attack_3_overhead',
                     'skills/hydro_cyclone/startup', 'skills/hydro_cyclone/spin', 'skills/hydro_cyclone/final_strike'):
            for f in META[name]['frames']:
                image = pg.image.load(str(ROOT / f['file']))
                box = image.get_bounding_rect(min_alpha=128)
                band = range(int(box.bottom - box.height * .06), box.bottom, 2)        # both shoes
                xs = [x for y in band for x in range(box.left, box.right, 2) if image.get_at((x, y)).a > 128]
                mid = (min(xs) + max(xs)) / 2
                self.assertLess(abs(mid - f['anchor'][0]) * SCALE, 10, (name, f['frame_index']))
                self.assertLess(abs(box.bottom - f['anchor'][1]) * SCALE, 3, (name, f['frame_index']))   # on the floor

    def test_one_scale_everywhere(self):
        for name in JV.BODY:
            self.assertEqual(META[name]['width'], 1024)
            self.assertEqual(META[name]['ground_anchor'], [512, 928])


class Silent:
    def play(self, name):
        pass


class Harness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init()
        pg.display.set_mode((S.WIDTH, S.HEIGHT))
        from game1.renderer import Renderer
        cls.renderer = Renderer()
        cls.canvas = pg.Surface((S.WIDTH, S.HEIGHT))

    def setup_fight(self, opponent='professor_bhutta', a_x=560, b_x=650):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = [c.id for c in session.flow.roster].index('junho')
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
        self.renderer.set_characters((JUN, BY[opponent]))
        self.visual = self.renderer.visuals['junho']
        self.t = 1.0
        return session

    def step(self, control=None, draw=True):
        self.session.simulate(S.STEP, S.STEP, control or A(), True, Silent())
        self.t += S.STEP
        if draw:
            self.renderer.draw(self.canvas, self.arena, self.session.authority.snapshot, self.t, 'keyboard', '', False)
        return self.visual.drawn.get(id(self.a))


class AnimationTests(Harness):
    def test_idle_is_static(self):
        self.setup_fight(a_x=400, b_x=900)
        seen = {self.step() for _ in range(240)}
        self.assertEqual(seen, {('character/idle', 0, None)})

    def test_guard_holds_one_stable_frame_and_rect(self):
        for a_x, b_x in ((560, 650), (720, 630)):
            self.setup_fight(a_x=a_x, b_x=b_x)
            first = self.step(A(S.BLOCK))
            self.assertTrue(self.a.blocking)                     # protection on the first step
            self.assertEqual(first[0], 'character/hydro_guard_start')
            for _ in range(20):
                self.step(A(S.BLOCK))
            held = {self.step(A(S.BLOCK)) for _ in range(120)}
            self.assertEqual(held, {('character/hydro_guard_hold', 0, None)})
            self.opp = A(punch=True)
            frames = []
            for _ in range(90):                               # includes the shared hit-stop
                frames.append(self.step(A(S.BLOCK))[0])
                self.opp = A()
            self.assertIn('character/hydro_guard_impact', frames)
            self.assertIn('character/hydro_guard_recovery', frames)
            self.assertEqual(frames[-1], 'character/hydro_guard_hold')             # back to hold
            after = self.step(A())
            self.assertFalse(self.a.blocking)                                       # released at once
            self.assertEqual(after[0], 'character/hydro_guard_release')

    def test_mirroring(self):
        vis = None
        rects = {}
        for facing in (1, -1):
            self.setup_fight()
            vis = self.visual
            surf = pg.Surface((S.WIDTH, S.HEIGHT))
            rects[facing] = vis.body(surf, 'character/basic_attack_1_horizontal', 3, 640, S.FLOOR, facing, shadow=False)
        r, l = rects[1], rects[-1]
        self.assertEqual(r.size, l.size)
        self.assertLessEqual(abs((r.right - 640) - (640 - l.left)), 1)
        self.assertLessEqual(abs((640 - r.left) - (l.right - 640)), 1)

    def test_combo_contact_frame_is_the_active_window(self):
        self.setup_fight()
        presses = {0: A(punch=True), 30: A(punch=True), 62: A(punch=True)}
        for i in range(200):
            drawn = self.step(presses.get(i, A()))
            if self.a.attack in COMBO:
                spec = JUNHO_ATTACKS[self.a.attack]
                active = spec.startup <= self.a.age < spec.startup + spec.active
                self.assertEqual(drawn[1] == 3, active, (self.a.attack, self.a.age, drawn))
                self.assertEqual(drawn[0], JV.ATTACK_ANIMATION[self.a.attack])

    def test_no_duplicate_bottle(self):
        """A separate jug is only ever drawn with a body frame that has no embedded bottle."""
        for opponent in ('professor_bhutta', 'professor_benoit'):
            self.setup_fight(opponent)
            rng = random.Random(3)
            self.a.special_gauge = 100
            for i in range(1500):
                c = A(special=True) if i == 10 else A(skill=True) if i % 400 == 200 else \
                    A(rng.choice((0, S.LEFT, S.RIGHT, S.BLOCK, S.UP)), punch=rng.random() < .05)
                self.opp = A(punch=rng.random() < .08)
                drawn = self.step(c)
                if drawn and drawn[2] is not None and drawn[1] >= 0:
                    self.assertFalse(frame_meta(drawn[0], drawn[1])['embedded_bottle'], drawn)


class CapRuleTests(Harness):
    def test_forward_cap_in_normal_gameplay(self):
        for a_x, b_x in ((400, 800), (900, 450)):
            self.setup_fight('professor_benoit', a_x, b_x)
            rng = random.Random(a_x)
            for i in range(1800):
                c = A(skill=True) if i % 500 == 100 else \
                    A(rng.choice((0, S.LEFT, S.RIGHT, S.BLOCK, S.UP, S.DOWN)), punch=rng.random() < .06,
                      kick=rng.random() < .03)
                self.opp = A(punch=rng.random() < .05, kick=rng.random() < .02)
                drawn = self.step(c)
                if drawn and drawn[1] >= 0:
                    self.assertEqual(frame_meta(drawn[0], drawn[1])['cap_orientation'], 'forward', drawn)

    def overdrive_caps(self, miss=False):
        self.setup_fight('professor_bhutta', 380, 800)
        self.a.special_gauge = 100
        caps = []
        self.step(A(special=True))
        for i in range(int(8 / S.STEP)):
            od = next((e for e in self.arena.ability_objects if isinstance(e, HydroOverdrive)), None)
            if miss and od is not None and abs(od.time - .45) < .005:
                self.opp = A(jump=True)
            else:
                self.opp = A()
            drawn = self.step()
            if drawn and drawn[1] >= 0:
                caps.append((drawn[0], frame_meta(drawn[0], drawn[1])['cap_orientation'], self.a.ability))
            if not self.a.ability:
                for _ in range(3):
                    drawn = self.step()
                    caps.append((drawn[0], frame_meta(drawn[0], drawn[1])['cap_orientation'], self.a.ability))
                break
        return caps

    def check_order(self, caps):
        names = [n for n, _, _ in caps]
        self.assertIn('skills/maximum_hydro_overdrive/cap_reversal', names)          # never skipped
        self.assertIn('skills/maximum_hydro_overdrive/cap_restore', names)
        first_back = next(i for i, c in enumerate(caps) if c[1] == 'backward')
        self.assertEqual(caps[first_back][0], 'skills/maximum_hydro_overdrive/cap_reversal')
        self.assertTrue(all(c[2] == 'overdrive' for c in caps if c[1] == 'backward'))  # backward only in the ultimate
        self.assertEqual(caps[-1][1], 'forward')
        self.assertFalse(caps[-1][2])

    def test_hit_route_reverses_then_restores(self):
        self.check_order(self.overdrive_caps())

    def test_miss_route_reverses_then_restores(self):
        caps = self.overdrive_caps(miss=True)
        self.check_order(caps)
        self.assertIn('skills/maximum_hydro_overdrive/miss_recovery', [n for n, _, _ in caps])

    def test_ko_or_reset_mid_ultimate_restores_forward_cap(self):
        for how in ('reset', 'ko', 'clear'):
            self.setup_fight('professor_bhutta', 380, 800)
            self.a.special_gauge = 100
            self.step(A(special=True))
            while self.arena.presentation_paused:
                self.step()
            for _ in range(int((DASH_WARNING + .3) / S.STEP)):
                self.step()
            self.assertEqual(self.a.ability, 'overdrive')
            if how == 'reset':
                self.arena.reset()
                self.a, self.b = self.arena.fighters
            elif how == 'clear':
                self.arena.clear_abilities()
            else:
                self.a.cancel_ability()                       # what a KO / forced cancel does
            self.step()
            self.assertFalse(self.a.ability)
            self.assertFalse(self.a.protected_casting)
            self.assertFalse([e for e in self.arena.ability_objects if isinstance(e, HydroOverdrive) and not e.expired])
            self.assertFalse(self.arena.presentation_paused)
            name, index, _ = self.visual.choose(self.a, 100, 50.0)
            self.assertEqual(frame_meta(name, index)['cap_orientation'], 'forward')

    def test_sequence_phases_in_order(self):
        order = []
        t = 0.0
        while t < ACTIVATION_SECONDS:
            name = self.visual_cls().sequence_frame(t)[0].split('/')[-1]
            if not order or order[-1] != name:
                order.append(name)
            t += .01
        self.assertEqual(order, ['drinking', 'bottle_place', 'cap_reversal', 'transformation'])
        self.assertLess(SEQUENCE_TIMES['hydration_text'][0], SEQUENCE_TIMES['cap'])
        self.assertEqual(SEQUENCE_TIMES['overdrive_text'][0], SEQUENCE_TIMES['charge'])

    @staticmethod
    def visual_cls():
        return JV.JunhoPackVisuals


class OverdriveRuleTests(Harness):
    def test_warning_does_not_freeze_opponent(self):
        self.setup_fight('professor_bhutta', 380, 800)
        self.a.special_gauge = 100
        self.step(A(special=True), draw=False)
        while self.arena.presentation_paused:
            self.step(draw=False)
        od = next(e for e in self.arena.ability_objects if isinstance(e, HydroOverdrive))
        self.assertTrue(od.warning)
        t, x = self.b.anim_time, self.b.x
        self.opp = A(S.RIGHT)
        for _ in range(20):
            self.step(draw=False)
        self.assertTrue(od.warning)
        self.assertGreater(self.b.anim_time, t)
        self.assertGreater(self.b.x, x + 20)

    def test_damage_budget(self):
        self.assertEqual(OVERDRIVE_DAMAGE, 34)
        self.assertLess(OVERDRIVE_DAMAGE, 200)                   # never defeats a full-HP opponent
        self.assertLessEqual(OVERDRIVE_DAMAGE, 36)               # <= Benoit 36, Bellows 32-ish range
        self.assertEqual((COMBO_DAMAGE, CYCLONE_DAMAGE), (24, 16))

    def test_training_reset_cleans_up(self):
        from game1.training import TrainingArena, TRAINING_SNAPSHOT
        arena = TrainingArena(JUN)
        j = arena.fighters[0]
        j.special_gauge = 100
        for i in range(int(3.5 / S.STEP)):
            if arena.presentation_paused:
                arena.advance_presentation(S.STEP); continue
            arena.step(S.STEP, [A(special=True) if i == 0 else A(), A()], TRAINING_SNAPSHOT)
        self.assertEqual(j.ability, 'overdrive')
        arena.reset()
        self.assertFalse(arena.ability_objects)
        self.assertFalse(arena.fighters[0].ability)
        self.assertFalse(arena.presentation_paused)

    def test_rush_timeline_includes_cap_restore(self):
        self.assertLess(RUSH_TIMES['inspect'], RUSH_TIMES['restore'])
        self.assertLess(RUSH_TIMES['restore'], RUSH_TIMES['end'])
        self.assertLess(MISS_TIMES['pick'], MISS_TIMES['restore'])
        self.assertLess(MISS_TIMES['restore'], MISS_TIMES['end'])


if __name__ == '__main__':
    unittest.main()
