"""Task 12: Professor Habtamu integration - anti-jitter, student shields, combo, spike, muscle form.

Stability is measured on the ACTUAL drawn images: the renderer's blits are recorded and the rear
heel / torso of every drawn frame is measured from its pixels in world coordinates.
"""
import os
import unittest

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
try:
    import pygame as pg
except ImportError:          # pragma: no cover
    pg = None

from common import settings as S
from game1.actions import ActionControls as A
from game1.combat_rules import Reaction
from game1.habtamu import (Habtamu, COMBO, COMBO_WINDOW, HABTAMU_ATTACKS, MUSCLE_CAST, MUSCLE_SECONDS,
                           SPIKE_DURATION, HABTAMU_SKILL_COOLDOWN, SHIELD_FRONT)
from game1.tests.test_habtamu import Harness, HAB, BEN
from game1.roster import ROSTER

FAT = next(c for c in ROSTER if c.id == 'professor_fatemeh')
JUN = next(c for c in ROSTER if c.id == 'junho')


def measure(image, anchor, x, y, facing):
    """World x of the rear heel (bottom 8 rows) and the torso median of one drawn frame."""
    mask = pg.mask.from_surface(image, 127)
    w, h = image.get_size()
    left = x - anchor[0]
    bottom = int(min(h, round(anchor[1]))) - 1
    cols = [c for c in range(w) if any(mask.get_at((c, r)) for r in range(max(0, bottom - 7), bottom + 1))]
    rows = [r for r in range(h) if any(mask.get_at((c, r)) for c in range(0, w, 2))]
    heel = None
    if cols:
        heel = left + (cols[0] if facing > 0 else cols[-1])
    torso = None
    if rows:
        top, bot = rows[0], rows[-1]
        band = [c for r in range(top + int((bot - top) * .38), top + int((bot - top) * .58))
                for c in range(w) if mask.get_at((c, r))]
        if band:
            band.sort()
            torso = left + band[len(band) // 2]
    return heel, torso


@unittest.skipIf(pg is None, 'pygame unavailable')
class RenderHarness(Harness):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init(); pg.display.set_mode((S.WIDTH, S.HEIGHT))

    def start(self, pair=(HAB, BEN)):
        from game1.renderer import Renderer
        self.setup_arena(pair)
        self.renderer = Renderer()
        self.renderer.set_characters(pair)
        self.canvas = pg.Surface((S.WIDTH, S.HEIGHT))
        self.t = 5.0
        self.v = self.renderer.visuals[pair[0].id]
        self.log = []
        lib = self.v.lib
        original = lib.blit

        def blit(s, name, *args, **kw):
            self.log.append((name, args, kw))
            return original(s, name, *args, **kw)
        lib.blit = blit
        self.addCleanup(lambda: setattr(lib, 'blit', original))

    def run_draw(self, left=None, right=None, n=1):
        for i in range(n):
            self.tick(left if i == 0 else (A(left.mask) if left else None),
                      right if i == 0 else (A(right.mask) if right else None))
            self.t += S.STEP
            self.log.clear()
            self.renderer.draw(self.canvas, self.arena, self.auth.snapshot, self.t, 'keyboard', '', False)
            yield self.log[:]

    def body_measure(self, calls, prefix='character/'):
        """(animation, heel, torso) of the fighter body drawn in one frame."""
        for name, args, kw in calls:
            if name.startswith(prefix):
                scale, index, x, y = args[:4]
                facing = args[4] if len(args) > 4 else kw.get('facing', 1)
                image, anchor = self.v.lib.get(name, scale, index, facing)
                heel, torso = measure(image, anchor, x, y, facing)
                return name, index, heel, torso, x
        return None


class StabilityTests(RenderHarness):
    def heel_track(self, frames, prefix='character/'):
        out = []
        for calls in frames:
            m = self.body_measure(calls, prefix)
            if m:
                out.append(m)
        return out

    def test_idle_stays_put_in_both_forms_and_facings(self):
        for muscular in (False, True):
            for facing_left in (False, True):
                with self.subTest(muscular=muscular, left=facing_left):
                    self.start()
                    if facing_left:
                        self.a.x, self.b.x = 900, 400
                    if muscular:
                        self.transform()
                    x0 = self.a.x
                    track = self.heel_track(self.run_draw(n=int(1.6 / S.STEP)))   # several idle loops
                    idle = [m for m in track if m[0].endswith('/idle')]
                    self.assertGreater(len({m[1] for m in idle}), 1)              # it does animate
                    heels = [m[2] for m in idle]; torsos = [m[3] for m in idle]
                    self.assertLessEqual(max(heels) - min(heels), 2, sorted(set(heels))[:8])   # feet planted
                    self.assertLessEqual(max(torsos) - min(torsos), 6, sorted(set(torsos))[:8])  # breathing only
                    self.assertEqual(self.a.x, x0)                                 # world never moved

    def test_attacks_do_not_slide_and_transitions_keep_the_feet(self):
        for muscular in (False, True):
            with self.subTest(muscular=muscular):
                self.start()
                self.b.x = self.a.x + 100
                if muscular:
                    self.transform(); self.b.x = self.a.x + 100
                x0 = self.a.x
                presses = {0: A(punch=True), 20: A(punch=True), 44: A(punch=True)}
                frames = []
                for i in range(110):
                    frames += list(self.run_draw(presses.get(i)))
                track = self.heel_track(frames)
                planted = [m for m in track if any(k in m[0] for k in ('/idle', '/attack_'))]
                heels = [m[2] for m in planted]
                self.assertTrue(any('attack_3_kick' in m[0] for m in planted))
                self.assertLessEqual(max(heels) - min(heels), 5, sorted(set(heels))[:8])  # idle->L->R->kick->idle (was ~45)
                self.assertEqual(self.a.x, x0)                                  # no attack lunge added

    def test_turning_around_mirrors_about_the_same_point(self):
        self.start()
        self.a.x, self.b.x = 640, 900
        right = self.heel_track(self.run_draw(n=2))[-1]
        self.b.x = 380
        left = self.heel_track(self.run_draw(n=2))[-1]
        self.assertEqual(self.a.x, 640)
        # torso mirrored about the gameplay x: same distance, opposite side
        self.assertAlmostEqual(right[3] - 640, 640 - left[3], delta=3)

    def test_fatemeh_idle_and_attacks_are_stable_too(self):
        """The Task 11 Fatemeh shaking had the same cause (drifting keyframes); same fix."""
        self.start((FAT, BEN))
        self.b.x = self.a.x + 90
        frames = list(self.run_draw(n=int(1.2 / S.STEP)))
        presses = {0: A(punch=True), 20: A(punch=True), 44: A(punch=True)}
        for i in range(110):
            frames += list(self.run_draw(presses.get(i)))
        track = self.heel_track(frames)
        planted = [m for m in track if m[0].split('/')[-1] in ('idle', 'attack_1_left_punch',
                                                                'attack_2_right_punch', 'attack_3_kick')]
        heels = [m[2] for m in planted]
        self.assertTrue(any('attack_3_kick' in m[0] for m in planted))
        self.assertLessEqual(max(heels) - min(heels), 5, sorted(set(heels))[:8])   # was ~50 px before
        idle = [m[3] for m in track if m[0].endswith('/idle')]
        self.assertLessEqual(max(idle) - min(idle), 6)


class ShieldTests(RenderHarness):
    def test_guard_is_instant_and_ends_instantly(self):
        self.start()
        self.tick(A(S.DOWN))
        self.assertTrue(self.a.blocking)                    # first frame, before any grab art
        self.assertIn(self.a.shield.selected, ('junho', 'deokho'))
        self.tick()
        self.assertFalse(self.a.blocking)                   # release ends defence at once

    def test_random_per_block_not_alternating_never_rerolled(self):
        self.start()
        picks = []
        for _ in range(60):
            self.tick(A(S.DOWN))
            chosen = self.a.shield.selected
            for _ in range(20):
                self.tick(A(S.DOWN))
                self.assertEqual(self.a.shield.selected, chosen)          # held: never rerolled
            picks.append(chosen)
            self.tick(n=40)
        self.assertEqual(set(picks), {'junho', 'deokho'})
        alternating = all(a != b for a, b in zip(picks, picks[1:]))
        self.assertFalse(alternating)
        self.assertGreater(picks.count('junho'), 12); self.assertGreater(picks.count('deokho'), 12)

    def held_positions(self, frames):
        out = []
        for calls in frames:
            students = [(n, a) for n, a, k in calls if n.startswith('students/')]
            by = {}
            for n, a in students:
                by.setdefault(n.split('/')[1], []).append((n, a))
            for who, items in by.items():
                self.assertEqual(len(items), 1, items)             # each student drawn once per frame
            held = [(n, a) for n, a in students if 'shield' in n or 'grab' in n]
            if held:
                n, a = held[0]
                image, anchor = self.v.lib.get(n, a[0], a[1], a[4] if len(a) > 4 else 1)
                _, torso = measure(image, anchor, a[2], a[3], a[4] if len(a) > 4 else 1)
                out.append((n, torso, a[0]))                    # (anim, drawn torso x, scale)
        return out

    def test_hold_is_stable_impact_returns_and_size_is_constant(self):
        from game1.habtamu_visuals import SCALE
        for muscular in (False, True):
            for left in (False, True):
                with self.subTest(muscular=muscular, left=left):
                    self.start()
                    if left:
                        self.a.x, self.b.x = 900, 400
                    if muscular:
                        self.transform()
                    self.b.x = self.a.x + self.a.facing * 105
                    x0 = self.a.x
                    frames = list(self.run_draw(A(S.DOWN), n=int(2.5 / S.STEP)))     # hold 2.5 s
                    hold = [p for p in self.held_positions(frames) if 'pitiful_shield_hold' in p[0]]
                    xs = [p[1] for p in hold]
                    self.assertGreater(len(xs), 200)
                    self.assertLessEqual(max(xs) - min(xs), 5, sorted(set(round(x) for x in xs))[:12])  # was ~30
                    self.assertEqual({p[2] for p in hold}, {SCALE})               # never resized
                    self.assertEqual(self.a.x, x0)
                    stable = sorted(xs)[len(xs) // 2]
                    after = list(self.run_draw(A(S.DOWN), A(punch=True)))
                    after += list(self.run_draw(A(S.DOWN), n=70))
                    held = self.held_positions(after)
                    self.assertTrue(any('distressed_shield_impact' in p[0] for p in held), {p[0] for p in held})
                    back = [p[1] for p in held if 'pitiful_shield_hold' in p[0]][-10:]
                    self.assertTrue(back)
                    shift = self.a.x - x0                                        # guard push-back moved him
                    self.assertLessEqual(max(abs(x - shift - stable) for x in back), 6, (stable, back[:3]))
                    # the released student starts where the held one stood (no jump at release)
                    self.assertAlmostEqual(stable - x0, self.a.facing * SHIELD_FRONT[muscular], delta=4)
                    # Task 17 release: defence off at once and the student is back behind him on
                    # the very next frame (no relief pose, no walk-back from the front).
                    rel = list(self.run_draw(n=1))
                    self.assertFalse(self.a.blocking)
                    shield = self.a.shield
                    self.assertFalse(shield.active); self.assertIsNone(shield.selected)
                    for who in ('junho', 'deokho'):
                        self.assertAlmostEqual(shield.positions[who], shield.slot_x(self.a, who), delta=1)
                    rel += list(self.run_draw(n=int(1.5 / S.STEP)))
                    names = {n for calls in rel for n, a, k in calls if n.startswith('students/')}
                    self.assertFalse(any('relieved_recovery' in n or 'pitiful' in n for n in names))

    def test_students_are_presentation_only(self):
        self.start((HAB, JUN))
        self.b.x = self.a.x + 100
        hp_b = self.auth.snapshot.hp2
        for _ in self.run_draw(A(S.DOWN), A(punch=True)):
            pass
        for _ in self.run_draw(A(S.DOWN), n=60):
            pass
        self.assertEqual(self.auth.snapshot.hp2, hp_b)           # playable Junho untouched
        self.assertLess(self.auth.snapshot.hp1, 100)             # Habtamu took the chip
        self.assertGreater(self.auth.snapshot.hp1, 95)


class ComboTests(Harness):
    def chain(self, presses, n=200):
        names, reactions = [], set()
        for i in range(n):
            self.tick(presses.get(i))
            reactions.add(self.b.reaction)
            if self.a.attack and (not names or names[-1][0] != self.a.attack_id):
                names.append((self.a.attack_id, self.a.attack))
        return [nm for _, nm in names], reactions

    def test_combo_rules_both_forms(self):
        for muscular in (False, True):
            with self.subTest(muscular=muscular):
                self.setup_arena()
                if muscular:
                    self.transform()
                self.b.x = self.a.x + 100
                names, reactions = self.chain({0: A(punch=True), 20: A(punch=True), 44: A(punch=True)})
                self.assertEqual(names, list(COMBO))
                self.assertIn('down', reactions)
                self.assertEqual(self.a.combo_completed, 1)

    def test_single_punch_no_knockdown_miss_and_block_reset(self):
        self.setup_arena(); self.b.x = self.a.x + 100
        _, reactions = self.chain({0: A(punch=True)}, 80)
        self.assertFalse(reactions & {'fall', 'down'})
        self.setup_arena(); self.b.x = self.a.x + 600
        names, _ = self.chain({0: A(punch=True), 50: A(punch=True)}, 100)
        self.assertEqual(names, ['lpunch', 'lpunch'])                    # miss resets
        self.setup_arena(); self.b.x = self.a.x + 100
        for i in range(150):
            self.tick(A(punch=True) if i in (0, 50, 100) else None, A(S.DOWN))
        self.assertEqual(self.a.combo_stage, 0)
        self.assertEqual(self.a.combo_completed, 0)                      # blocked: never chains
        self.assertEqual(COMBO_WINDOW, .5)
        self.assertEqual(HABTAMU_ATTACKS['kick_finisher'].profile.reaction, Reaction.KNOCKDOWN)


class SpikeTests(Harness):
    def test_instant_start_wall_both_sides_once_and_landing(self):
        for left in (False, True):
            with self.subTest(left=left):
                self.setup_arena()
                if left:
                    self.a.x, self.b.x = 700, 590
                else:
                    self.a.x, self.b.x = 580, 690
                self.tick(n=2)
                self.tick(A(skill=True))
                self.assertEqual(self.a.ability, 'spike')                        # no casting wait
                self.assertEqual(self.a.skill_cooldown, HABTAMU_SKILL_COOLDOWN)
                walls, landed = 0, False
                for _ in range(int(3.0 / S.STEP)):
                    self.tick()
                    walls += sum(1 for e in self.arena.fx.sprite_events if e.kind == 'wall' and e.age <= S.STEP / 2)
                    landed |= any(e.kind == 'spike_land' for e in self.arena.fx.sprite_events)
                self.assertEqual(walls, 1)
                self.assertTrue(landed)
                self.assertTrue(self.a.grounded and not self.a.ability)
                self.tick(A(skill=True)); self.assertEqual(self.a.ability, '')    # cooldown holds

    def test_miss_never_launches_or_carries(self):
        self.setup_arena(); self.b.x = self.a.x + 120
        self.tick(A(skill=True))
        self.b.x = self.a.x + 400                                      # target walked away
        for _ in range(int(SPIKE_DURATION / S.STEP) + 30):
            self.tick()
        self.assertEqual(self.auth.snapshot.hp2, 100)
        self.assertFalse(any(e.kind in ('wall', 'spike') for e in self.arena.fx.sprite_events))
        self.assertTrue(self.a.grounded)


class MuscleTests(Harness):
    def test_fifteen_seconds_then_stats_restore_without_invulnerability(self):
        self.setup_arena()
        normal_speed = self.a.speed_scale
        self.transform()
        self.assertEqual(MUSCLE_SECONDS, 15.0)
        self.assertFalse(self.a.protected_casting)
        self.assertTrue(self.a.hittable)
        self.assertGreater(self.a.muscle_time, 14.9)
        self.b.x = self.a.x + 600
        self.tick(n=int(15.0 / S.STEP) + 2)
        self.assertFalse(self.a.muscular)
        self.assertEqual(self.a.speed_scale, normal_speed)
        self.assertGreater(self.a.deflate, 0)

    def test_standing_and_walking_never_slam(self):
        self.setup_arena(); self.transform(); self.b.x = self.a.x + 100
        self.tick(n=120)
        self.tick(A(S.LEFT), n=120)
        self.assertEqual(self.a.slam_count, 0)
        self.tick(A(jump=True)); self.tick(n=120)
        self.assertEqual(self.a.slam_count, 1)                          # one per genuine landing

    def test_round_reset_clears_everything(self):
        self.setup_arena(); self.transform()
        self.tick(A(S.DOWN), n=10)
        self.a.clear_round_effects()
        self.assertFalse(self.a.muscular)
        self.assertEqual((self.a.deflate, self.a.deflate_pending, self.a.combo_stage), (0.0, False, 0))
        self.assertIsNone(self.a.shield.selected)
        self.assertEqual(self.a.shield.positions, {})


if __name__ == '__main__':
    unittest.main()
