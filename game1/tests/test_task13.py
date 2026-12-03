"""Task 13: code-only bug fixes, balance patch and loading optimisation.

* Fatemeh jitter: idle / guard / attacks measured on the ACTUAL rendered pixels.
* Bhutta: guaranteed shadow-clone targeting, FPGA-board guard, 1x4 DEMUX, stabilised frames.
* Habtamu: balance values, static waiting students, instant guard visual.
* Loading: the scaled-frame cache is pixel-identical and self-invalidating; lazy portraits.
"""
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
try:
    import pygame as pg
except ImportError:          # pragma: no cover
    pg = None

from common import settings as S
from game1.actions import ActionControls as A
from game1.roster import ROSTER
from game1.tests.test_habtamu import Harness
from game1 import bhutta as BH
from game1 import habtamu as HB

BY = {c.id: c for c in ROSTER}
FAT, BEN, BHU, HAB = (BY['professor_fatemeh'], BY['professor_benoit'], BY['professor_bhutta'],
                      BY['professor_habtamu'])
GAME1 = Path(__file__).resolve().parents[1]


def head_and_torso(surface, floor_clear=14):
    """(head x, torso x) of everything opaque on `surface` above the floor shadow."""
    box = surface.get_bounding_rect(min_alpha=128).clip(pg.Rect(0, 0, S.WIDTH, S.FLOOR - floor_clear))
    if not box.width or not box.height:
        return None, None
    mask = pg.mask.from_surface(surface.subsurface(box), 127)
    w, h = box.size
    rows = [r for r in range(h) if any(mask.get_at((c, r)) for c in range(w))]
    top, bottom = rows[0], rows[-1]

    def median(r0, r1):
        xs = sorted(c for r in range(r0, r1) for c in range(w) if mask.get_at((c, r)))
        return box.x + xs[len(xs) // 2] if xs else None
    span = bottom - top
    return median(top, top + max(2, int(span * .12))), median(top + int(span * .38), top + int(span * .58))
SHADOW = ('Bhutta shadow sequence redesigned (SPECIAL_PRESENTATION.md, 2026-11-26): clones appear beside '
          'the opponent and strike in sequence; a missed/blocked first strike cancels the rest. '
          'Covered by test_bhutta_shadow_sequence.py')



@unittest.skipIf(pg is None, 'pygame unavailable')
class Render(Harness):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init(); pg.display.set_mode((S.WIDTH, S.HEIGHT))

    def start(self, pair, flip=False):
        from game1.renderer import Renderer
        self.setup_arena(pair)
        if flip:
            self.a.x, self.b.x = 900, 400
        self.renderer = Renderer()
        self.renderer.set_characters(pair)
        self.v = self.renderer.visuals[pair[0].id]
        self.v._arena = self.arena
        self.t = 5.0

    def body(self, left=None, right=None):
        """Advance one step and render ONLY fighter A's body on a clear surface."""
        self.tick(left, right)
        self.t += S.STEP
        layer = pg.Surface((S.WIDTH, S.HEIGHT), pg.SRCALPHA)
        self.v.draw_fighter(layer, self.a, 100, self.t)
        return layer


class FatemehJitterTests(Render):
    def test_idle_uses_two_calm_frames_and_does_not_sway(self):
        for flip in (False, True):
            with self.subTest(facing_left=flip):
                self.start((FAT, BEN), flip)
                heads, torsos, frames = [], [], set()
                for i in range(int(3.0 / S.STEP)):
                    layer = self.body()
                    if i % 4 == 0:
                        h, t = head_and_torso(layer)
                        heads.append(h); torsos.append(t)
                    frames.add(self.v.choose(self.a, 100, self.t)[1])
                self.assertEqual(frames, {0, 1})                         # it still breathes
                self.assertLessEqual(max(heads) - min(heads), 3, heads)  # was ~10 px
                self.assertLessEqual(max(torsos) - min(torsos), 3, torsos)

    def test_guard_hold_is_one_stable_frame_both_directions(self):
        for flip in (False, True):
            with self.subTest(facing_left=flip):
                self.start((FAT, BEN), flip)
                for _ in range(int(.3 / S.STEP)):
                    self.body(A(S.BLOCK))
                heads, picks = [], set()
                for i in range(int(2.0 / S.STEP)):
                    layer = self.body(A(S.BLOCK))
                    picks.add(self.v.choose(self.a, 100, self.t))
                    if i % 6 == 0:
                        heads.append(head_and_torso(layer))
                self.assertEqual(picks, {('breadboard_block_hold', 2)})
                self.assertEqual(len(set(heads)), 1, heads)               # pixel-identical, no shake

    def test_guard_activation_hold_and_release_have_no_pop(self):
        self.start((FAT, BEN))
        torsos = []
        for i in range(int(.6 / S.STEP)):
            layer = self.body(A(S.BLOCK) if i < int(.45 / S.STEP) else None)
            name = self.v.choose(self.a, 100, self.t)[0]
            torsos.append((name, head_and_torso(layer)[1]))
        steps = [abs(b[1] - a[1]) for a, b in zip(torsos, torsos[1:])]
        self.assertLessEqual(max(steps), 7, torsos)

    def test_guard_frames_are_heel_planted(self):
        from game1.stabilization import FrameStabilizer
        stab = FrameStabilizer(GAME1 / 'assets' / 'fatemeh')
        for name in ('breadboard_block_hold', 'breadboard_block_impact'):
            self.assertEqual(stab.modes['character/' + name], 'heel')
        from game1 import fatemeh_visuals as FV
        self.assertEqual(FV.BLOCK_IMPACT_FRAMES, (2, 3))                  # recoil only, no forward pop

    def test_attack_heel_planted_and_world_x_unchanged(self):
        for flip in (False, True):
            with self.subTest(facing_left=flip):
                self.start((FAT, BEN), flip)
                self.b.x = self.a.x + (-90 if flip else 90)
                x0 = self.a.x
                lib, seen = self.v.lib, []
                original = lib.blit

                def spy(s, name, *args, **kw):
                    if name.startswith('character/'):
                        seen.append((name, args))
                    return original(s, name, *args, **kw)
                lib.blit = spy
                try:
                    presses = {0: A(punch=True), 20: A(punch=True), 44: A(punch=True)}
                    for i in range(110):
                        self.body(presses.get(i))
                finally:
                    lib.blit = original
                from game1.tests.test_task12 import measure
                heels = []
                for name, (scale, index, x, y, facing, *_rest) in seen:
                    if '/attack_' in name or name.endswith('/idle'):
                        image, anchor = lib.get(name, scale, index, facing)
                        heels.append(measure(image, anchor, x, y, facing)[0])
                self.assertTrue(heels)
                self.assertLessEqual(max(heels) - min(heels), 5, sorted(set(heels)))
                self.assertEqual(self.a.x, x0)


class BhuttaCloneTests(Harness):
    def cast(self, dist=420, cpu=None, n=1500, flip=False):
        self.setup_arena((BHU, BEN))
        if flip:
            self.a.x = 900
        self.b.x = max(60, min(S.WIDTH - 60, self.a.x + (-dist if flip else dist)))
        self.a.special_gauge = 100
        hp0 = self.auth.snapshot.hp2
        self.tick(A(special=True))
        results, ids = {}, set()
        for i in range(n):
            self.tick(right=cpu(i) if cpu else None)
            m = self.arena.clone_managers.get(0)
            if m:
                self.assertTrue(all(c.target == 1 for c in m.clones))           # never Bhutta himself
                for c in m.clones:
                    results[c.slot] = c.hit_result
                    if c.attack_id:
                        ids.add(c.attack_id)
            elif results and i > 300:
                break
        return hp0 - self.auth.snapshot.hp2, [results[k] for k in sorted(results)], ids

    def test_every_clone_hits_idle_target_both_directions_any_distance(self):
        for flip in (False, True):
            for dist in (150, 420, 760):
                with self.subTest(flip=flip, dist=dist):
                    damage, results, ids = self.cast(dist, flip=flip)
                    self.assertEqual(results, ['hit'] * 4)
                    self.assertEqual(len(ids), 4)                                  # unique hit ids
                    self.assertEqual(damage, 4 * BH.CLONE_PROFILE.damage)          # once each

    @unittest.skip(SHADOW)
    def test_moving_and_jumping_target_is_still_hit(self):
        run = lambda i: A(S.RIGHT)
        jump = lambda i: A(jump=True) if i % 40 == 0 else A(S.RIGHT)
        for name, cpu in (('run', run), ('jump', jump)):
            with self.subTest(name):
                damage, results, _ = self.cast(300, cpu)
                self.assertEqual(results, ['hit'] * 4)

    @unittest.skip(SHADOW)
    def test_blocking_target_blocks_every_clone(self):
        damage, results, _ = self.cast(300, lambda i: A(S.BLOCK))
        self.assertEqual(results, ['blocked'] * 4)
        self.assertEqual(damage, 4 * BH.CLONE_PROFILE.chip)

    def test_invulnerable_target_takes_nothing_and_clones_leave(self):
        self.setup_arena((BHU, BEN))
        self.b.x = self.a.x + 300
        self.a.special_gauge = 100
        self.tick(A(special=True))
        for _ in range(int(8 / S.STEP)):
            self.b.invulnerable = 1.0
            self.tick()
        self.assertEqual(self.auth.snapshot.hp2, 100)
        self.assertNotIn(0, self.arena.clone_managers)                       # waited, then dissolved

    def test_defeated_target_ends_the_clones(self):
        self.setup_arena((BHU, BEN))
        self.b.x = self.a.x + 300
        self.a.special_gauge = 100
        self.tick(A(special=True))
        self.tick(n=int(.4 / S.STEP))
        self.b.defeated = True
        self.tick(n=int(1.5 / S.STEP))
        self.assertNotIn(0, self.arena.clone_managers)

    def test_clones_cannot_be_swatted_in_any_state(self):                  # Task 17: invulnerable
        clone = BH.ShadowClone(0, 0, 300, 1, 0, 400, 80, .1, 1)
        for state in ('summon', 'idle', 'run', 'startup', 'attack', 'recovery'):
            clone.enter(state)
            self.assertFalse(clone.take_hit(('x', state)))
            self.assertEqual(clone.state, state)

    def test_target_index_cannot_be_the_owner(self):
        self.setup_arena((BHU, BEN))
        manager = BH.CloneManager(0, 7, self.a, target=0)
        self.assertTrue(all(c.target == 1 for c in manager.clones))

    def test_demux_appears_once_then_expires(self):
        self.setup_arena((BHU, BEN))
        self.b.x = self.a.x + 400
        self.a.special_gauge = 100
        self.tick(A(special=True))
        counts = []
        for _ in range(int(3 / S.STEP)):
            self.tick()
            counts.append(len(self.arena.demux_effects))
        self.assertEqual(max(counts), 1)
        self.assertEqual(counts[-1], 0)


@unittest.skipIf(pg is None, 'pygame unavailable')
class BhuttaVisualTests(Render):
    def test_board_drawn_in_front_while_blocking_and_stable(self):
        for flip in (False, True):
            with self.subTest(facing_left=flip):
                self.start((BHU, BEN), flip)
                for _ in range(int(.4 / S.STEP)):
                    self.body(A(S.BLOCK))
                rects = []
                original = self.v.board.draw

                def spy(*args, **kw):
                    rect = original(*args, **kw); rects.append(tuple(rect)); return rect
                self.v.board.draw = spy
                try:
                    for _ in range(int(1.0 / S.STEP)):
                        layer = self.body(A(S.BLOCK))
                finally:
                    self.v.board.draw = original
                self.assertEqual(len(set(rects)), 1)                          # held still
                rect = pg.Rect(rects[0])
                facing = self.a.facing
                self.assertGreater((rect.centerx - self.a.x) * facing, 15)        # toward the opponent
                blue = layer.get_at(rect.center)
                self.assertGreater(blue.a, 200)
                self.assertGreater(blue.b + 1, blue.r)                            # board / chip pixels
                self.tick(n=3)
                self.assertNotEqual(self.v.choose(self.a, 100, self.t)[0], 'character/block')

    def test_board_face_is_not_mirrored(self):
        from game1.fpga_board import BoardShield
        shield = BoardShield()
        right, left = shield.image(1), shield.image(-1)
        flipped = pg.transform.flip(right, True, False)
        self.assertNotEqual(pg.image.tobytes(left, 'RGBA'), pg.image.tobytes(flipped, 'RGBA'))

    def test_demux_draws_both_directions(self):
        for flip in (False, True):
            with self.subTest(facing_left=flip):
                self.start((BHU, BEN), flip)
                self.a.special_gauge = 100
                self.tick(A(special=True))
                drawn = 0
                for _ in range(int(3 / S.STEP)):
                    self.tick()
                    if self.arena.demux_effects:
                        layer = pg.Surface((S.WIDTH, S.HEIGHT), pg.SRCALPHA)
                        self.v.draw_effects(layer, self.arena, self.t)
                        drawn += layer.get_bounding_rect().width > 0
                self.assertGreater(drawn, 30)

    def test_stabilised_bhutta_frames(self):
        from game1.stabilization import FrameStabilizer
        stab = FrameStabilizer(GAME1 / 'assets' / 'bhutta')
        for name in ('character/attack_1_left_punch', 'character/attack_3_kick', 'clones/attack'):
            self.assertIn(name, stab.offsets)


class HabtamuBalanceTests(Harness):
    def test_values(self):
        self.assertEqual(HB.HABTAMU_SKILL_COOLDOWN, 5.0)
        self.assertEqual(HB.LAUNCH_PROFILE.damage + HB.SPIKE_PROFILE.damage, 24)
        self.assertEqual(HB.DAMAGE_MULTIPLIER, 1.5)
        self.assertEqual(HB.SLAM_PROFILE.damage, 10)
        self.assertEqual(HB.SLAM_PROFILE.push_speed, 200)
        self.assertEqual(HB.SLAM_RADIUS, 100)
        self.assertEqual((HB.MUSCLE_SECONDS, HB.SPEED_MULTIPLIER, HB.JUMP_HEIGHT_MULTIPLIER), (15.0, 1.4, 1.2))
        for name in ('lpunch', 'rpunch', 'kick_single', 'kick_finisher'):
            self.assertEqual(HB.HABTAMU_ATTACKS[name].profile.damage, BH.BHUTTA_ATTACKS[name].profile.damage)

    def test_muscular_punch_stronger_than_normal_punch(self):
        damages = []
        for muscular in (False, True):
            self.setup_arena((HAB, BEN))
            if muscular:
                self.transform()
            self.b.x = self.a.x + 100
            self.tick(A(punch=True)); self.tick(n=60)
            damages.append(100 - self.auth.snapshot.hp2)
        self.assertEqual(damages, [6, 9])


@unittest.skipIf(pg is None, 'pygame unavailable')
class HabtamuVisualTests(Render):
    def test_waiting_students_hold_one_frame(self):
        self.start((HAB, BEN))
        from game1.habtamu_visuals import WAITING_FRAME
        picks = set()
        for _ in range(int(3 / S.STEP)):
            self.tick(); self.t += S.STEP
            for student in HB.STUDENTS:
                x = self.a.shield.positions.get(student, self.a.shield.slot_x(self.a, student))
                picks.add(self.v.waiting_frame(self.a, student, x, self.t))
        self.assertEqual(picks, {('idle_waiting', WAITING_FRAME)})

    def test_guard_and_student_are_there_on_the_first_frame(self):
        self.start((HAB, BEN))
        self.tick(A(S.BLOCK)); self.t += S.STEP
        self.assertTrue(self.a.blocking)
        form, name, index = self.v.choose(self.a, 100, self.t)
        self.assertEqual((name, index), ('block_student_grab', 1))
        rec = self.v.attached(form, self.a.shield.selected, 'grab', index)
        self.assertTrue(rec['attached'])                                     # student already in front
        self.tick(); self.assertFalse(self.a.blocking)                         # release ends at once


@unittest.skipIf(pg is None, 'pygame unavailable')
class FrameCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.display.set_mode((S.WIDTH, S.HEIGHT))

    def setUp(self):
        from game1 import frame_cache
        self.fc = frame_cache
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old = os.environ.get('GAME1_FRAME_CACHE')
        os.environ['GAME1_FRAME_CACHE'] = self.tmp.name
        frame_cache._index.clear(); frame_cache._dirs.clear()

    def tearDown(self):
        if self.old is None:
            os.environ.pop('GAME1_FRAME_CACHE', None)
        else:
            os.environ['GAME1_FRAME_CACHE'] = self.old
        self.fc._index.clear(); self.fc._dirs.clear()

    def reference(self, root, files, scale, crop):
        out = []
        for f in files:
            image = pg.image.load(str(root / f)).convert_alpha()
            image = pg.transform.smoothscale(image, (max(1, round(image.get_width() * scale)),
                                                     max(1, round(image.get_height() * scale))))
            offset = (0, 0)
            if crop:
                box = image.get_bounding_rect(min_alpha=1)
                image, offset = image.subsurface(box).copy(), (box.x, box.y)
            out.append((pg.image.tobytes(image, 'RGBA'), image.get_size(), offset))
        return out

    def test_cached_frames_are_pixel_identical_and_reused(self):
        import json
        root = GAME1 / 'assets' / 'habtamu'
        meta = json.loads((root / 'animation_metadata.json').read_text())['animations']
        files = [f['file'] for f in meta['students/junho/idle_waiting']['frames']]
        expected = self.reference(root, files, 162 / 550, True)
        pack = lambda got: [(pg.image.tobytes(i, 'RGBA'), i.get_size(), tuple(o)) for i, o in got]
        self.assertEqual(pack(self.fc.scaled_frames(root, files, 162 / 550, crop=True)), expected)   # miss
        self.assertFalse(any(Path(self.tmp.name).rglob('*.png')))       # a miss never encodes on the caller
        self.fc.warm([(root, files, 162 / 550, 162 / 550, True)]).join()
        hits = self.fc.stats['hits']
        self.assertEqual(pack(self.fc.scaled_frames(root, files, 162 / 550, crop=True)), expected)   # hit
        self.assertEqual(self.fc.stats['hits'], hits + 1)
        self.assertTrue(any(Path(self.tmp.name).rglob('*.png')))

    def test_stale_entry_is_rebuilt(self):
        import json
        root = GAME1 / 'assets' / 'bhutta'
        meta = json.loads((root / 'animation_metadata.json').read_text())['animations']
        files = [f['file'] for f in meta['character/block']['frames']]
        self.fc.warm([(root, files, .3, .3, False)]).join()
        index = self.fc._load_index(root)
        key = next(k for k in index if k != '_version')
        index[key]['sources'][0] += 1                           # pretend the PNG changed
        builds = self.fc.stats['builds']
        self.fc.scaled_frames(root, files, .3)
        self.assertEqual(self.fc.stats['builds'], builds + 1)  # not served from the stale entry

    def test_warm_up_waits_while_a_fight_runs(self):
        root = GAME1 / 'assets' / 'bhutta'
        self.fc.allow_background(False)
        try:
            thread = self.fc.warm([(root, ['portrait.png'], .1, .1, False)])
            thread.join(.3)
            self.assertTrue(thread.is_alive())                  # gated
        finally:
            self.fc.allow_background(True)
        thread.join(5)
        self.assertFalse(thread.is_alive())

    def test_disabled_cache_writes_nothing(self):
        os.environ['GAME1_FRAME_CACHE'] = 'off'
        root = GAME1 / 'assets' / 'bhutta'
        self.fc.warm([(root, ['portrait.png'], .1, .1, False)]).join()
        frames = self.fc.scaled_frames(root, ['portrait.png'], .1)
        self.assertEqual(len(frames), 1)
        self.assertFalse(any(Path(self.tmp.name).rglob('*.png')))


@unittest.skipIf(pg is None, 'pygame unavailable')
class LazyPortraitTests(unittest.TestCase):
    def test_portraits_load_on_first_use(self):
        pg.display.init(); pg.font.init(); pg.display.set_mode((S.WIDTH, S.HEIGHT))
        from game1.renderer import Renderer
        from game1.screens import Screens
        screens = Screens(ROSTER, Renderer())
        self.assertEqual(screens.portraits._loaded, {})
        self.assertEqual(len(screens.portraits), len(ROSTER) * 2)
        self.assertGreater(screens.portraits['junho', 'select'].get_width(), 0)
        self.assertEqual(len(screens.portraits._loaded), 1)


if __name__ == '__main__':
    unittest.main()
