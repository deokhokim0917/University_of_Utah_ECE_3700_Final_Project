"""Task 6: code-only fixes, balance and optimisation (bicycle, Bellows, 200 HP, delayed KO,
start screen, Fatemeh grounding/wire/glitches/instant arrow, startup)."""
import math
import os
import random
import unittest
from dataclasses import replace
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
from game1.benoit import (Benoit, Bicycle, BICYCLE_DAMAGE, BICYCLE_DRAW_WIDTH, BICYCLE_DRAW_HEIGHT,
                          BICYCLE_WIDTH, BICYCLE_HEIGHT, BENOIT_SKILL_COOLDOWN_MS)
from game1.bellows import Bellows, LogicGateTurret, SHELL_PROFILE, SHELL_SPEED, TURRET_SHOT_TIMES, ULTIMATE_RADIUS
from game1.bhutta import Bhutta, CloneManager
from game1.combat import hardware_damage_packets
from game1.combat_rules import DamageEvent
from game1.fatemeh import (Fatemeh, ThunderArrow, CircuitOverload, ARROW_COOLDOWN, ARROW_SECONDS, ARROW_SPEED,
                           WIRE_ATTACK, BOX_ATTACK, FINAL_TIME)
from game1.habtamu import Habtamu
from game1.health import MatchHealth, MAX_HP, HARDWARE_HP, KO_MIN_HOLD, KO_TIMEOUT
from game1.roster import ROSTER
from game1.training import TRAINING_SNAPSHOT

BY = {c.id: c for c in ROSTER}
BEN, BHU, HAB, BEL, FAT = (BY[k] for k in ('professor_benoit', 'professor_bhutta', 'professor_habtamu',
                                            'professor_bellows', 'professor_fatemeh'))
HW = {2: 12, 1: 8, 4: 3, 3: 2}


LEGACY_BICYCLE = ('Benoit skill redesigned as BICYCLE RUSH (BENOIT_CYCLING.md, 2026-11-26): the rolling '
                  'bicycle object no longer spawns; the new ride is covered by test_benoit_cycling.py')


class Silent:
    def play(self, name): pass


class Harness(unittest.TestCase):
    def setup_fight(self, player, opponent, cpu=False):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = next(i for i, c in enumerate(session.flow.roster) if c is player)
        session.flow.update(.01, {'confirm'})
        session.flow.cpu = opponent
        session.start_fight()
        session.authority.advance(3); session.synchronize()
        session.block_controls = False
        self.opponent_control = A()
        if not cpu:
            session.computer.decide = lambda *args, **kw: self.opponent_control
        self.session, self.arena = session, session.arena
        self.a, self.b = self.arena.fighters
        return session

    def frame(self, control=None, n=1):
        for _ in range(n):
            self.session.simulate(S.STEP, S.STEP, control or A(), True, Silent())

    def wait(self, condition, limit=3000):
        for _ in range(limit):
            if condition():
                return
            self.frame()
        self.fail('condition never became true')

    @property
    def shown(self):
        return self.session.snapshot


# ---- 2. Benoit's bicycle --------------------------------------------------------------------------
class BicycleTests(Harness):
    def fire(self, a_x, b_x, opponent=BEL):
        self.setup_fight(BEN, opponent)
        self.a.x, self.b.x = a_x, b_x
        self.frame(n=2)
        self.frame(A(skill=True))
        self.assertEqual(len(self.arena.bicycles), 1)
        return self.arena.bicycles[0]

    @unittest.skip(LEGACY_BICYCLE)
    def test_keeps_moving_after_the_hit_and_damages_once(self):
        for a_x, b_x in ((300, 700), (980, 560)):
            with self.subTest(direction=1 if b_x > a_x else -1):
                bike = self.fire(a_x, b_x)
                self.wait(lambda: bike.hit_fighter)
                x_hit, target_x = bike.x, self.b.x
                self.assertIn(bike, self.arena.bicycles)                       # not destroyed
                for _ in range(30):
                    self.frame()
                self.assertGreater(abs(bike.x - x_hit), 100)                   # still moving
                self.assertEqual(self.shown.hp2, MAX_HP - BICYCLE_DAMAGE)       # exactly once
                self.assertGreater((bike.x - target_x) * bike.direction, 0)     # passed through
                last = bike.x
                while bike in self.arena.bicycles:
                    last = bike.x
                    self.frame()
                half = BICYCLE_DRAW_WIDTH / 2
                self.assertTrue(last - half > S.WIDTH - 20 or last + half < 20)  # left the arena
                self.assertEqual(self.shown.hp2, MAX_HP - BICYCLE_DAMAGE)

    def test_removed_only_when_fully_outside(self):
        bike = Bicycle(0, S.WIDTH, 1, 1, age=1.0)
        self.assertFalse(bike.expired)                                         # half still visible
        bike.x = S.WIDTH + BICYCLE_DRAW_WIDTH / 2 + 1
        self.assertTrue(bike.expired)
        bike = Bicycle(0, 0, -1, 1, age=1.0)
        self.assertFalse(bike.expired)
        bike.x = -BICYCLE_DRAW_WIDTH / 2 - 1
        self.assertTrue(bike.expired)

    @unittest.skip(LEGACY_BICYCLE)
    def test_blocked_bicycle_is_one_chip(self):
        bike = self.fire(300, 700)
        self.opponent_control = A(S.BLOCK)
        self.wait(lambda: not self.arena.bicycles)
        self.assertEqual(self.shown.hp2, MAX_HP - 4)

    @unittest.skip(LEGACY_BICYCLE)
    def test_bike_passes_invulnerable_clones_and_continues(self):     # Task 17
        self.setup_fight(BEN, BHU)
        self.a.x, self.b.x = 300, 900
        self.b.facing = -1
        manager = CloneManager(1, 3, self.b)
        self.arena.clone_managers[1] = manager
        self.frame(A(skill=True))
        bike = self.arena.bicycles[0]
        self.wait(lambda: not self.arena.bicycles)
        self.assertTrue(all(c.hits == 0 for c in manager.clones))
        self.assertTrue(bike.hit_fighter)                                  # Bhutta himself is hittable

    @unittest.skip(LEGACY_BICYCLE)
    def test_hit_feedback_and_unchanged_balance(self):
        bike = self.fire(300, 700)
        self.wait(lambda: bike.hit_fighter)
        fx = self.arena.fx
        self.assertTrue(any(e.kind == 'bike_hit' for e in fx.sprite_events))
        self.assertGreaterEqual(len(fx.debris), 10)                             # sparks + dust
        self.assertGreater(fx.current_shake, 0)
        self.assertEqual(BENOIT_SKILL_COOLDOWN_MS, 5000)
        self.assertEqual(BICYCLE_DAMAGE, 20)
        self.assertEqual((BICYCLE_WIDTH, BICYCLE_HEIGHT), (132, 82))             # collision unchanged

    @unittest.skip(LEGACY_BICYCLE)
    def test_never_stuck_inside_a_cornered_opponent(self):
        bike = self.fire(900, S.WIDTH - 48)
        self.wait(lambda: not self.arena.bicycles, limit=1200)
        self.assertEqual(self.shown.hp2, MAX_HP - BICYCLE_DAMAGE)


@unittest.skipIf(pg is None, 'pygame unavailable')
class BicycleVisualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init(); pg.display.set_mode((S.WIDTH, S.HEIGHT))
        from game1.renderer import Renderer
        cls.v = Renderer().visuals['professor_benoit']

    def test_orange_frame_alpha_and_rotation(self):
        # Task 14: the supplied pack's orange bike (skill_rolling, 8 wheel phases) replaces the
        # programmatic repaint of the old effects sheet; same visible size as before.
        v = self.v
        lib = v.lib
        frames = lib.frames[lib.load('bicycle/skill_rolling', 162 / 550)]
        self.assertEqual(len({pg.image.tobytes(img, 'RGBA') for img, _ in frames}), 8)   # wheels rotate
        image = frames[0][0]
        w, h = image.get_size()
        orange = 0
        for x in range(0, w, 2):
            for y in range(0, h, 2):
                c = image.get_at((x, y))
                if c.a > 200 and c.r > 150 and c.r > c.g * 1.25 > 0 and c.g > c.b * 1.3:
                    orange += 1
        self.assertGreater(orange, 300)
        self.assertLessEqual(abs(w - BICYCLE_DRAW_WIDTH), 4)                  # 211 px, as before
        ratio = BICYCLE_DRAW_WIDTH / BICYCLE_WIDTH
        self.assertTrue(1.5 <= ratio <= 1.8)

    def test_headlight_follows_the_direction(self):
        v = self.v
        for d in (1, -1):
            s = pg.Surface((S.WIDTH, S.HEIGHT)); s.fill((0, 0, 0))
            bike = Bicycle(0, 640, d, 1, age=1.0)
            v.draw_bicycle(s, bike, 1.0)
            ahead = sum(sum(s.get_at((640 + d * dx, S.FLOOR - 95))[:3]) for dx in range(70, 120, 5))
            behind = sum(sum(s.get_at((640 - d * dx, S.FLOOR - 95))[:3]) for dx in range(70, 120, 5))
            self.assertGreater(ahead, behind)                                   # the lamp glow leads


# ---- 3. Bellows ---------------------------------------------------------------------------------
class BellowsTests(Harness):
    def test_instant_deployment_keeps_two_charges_and_recharge(self):
        self.setup_fight(BEL, BEN)
        self.b.x = S.WIDTH - 60
        x0 = self.a.x
        self.frame(A(S.RIGHT, skill=True))
        self.assertEqual(len([e for e in self.arena.ability_objects if isinstance(e, LogicGateTurret)]), 1)
        self.assertEqual(self.a.ability, '')
        self.assertGreater(self.a.x, x0)
        self.frame(); self.frame(A(skill=True)); self.frame()
        self.frame(A(skill=True))
        self.assertEqual(self.a.ready_charges, 0)
        self.assertEqual(len([e for e in self.arena.ability_objects if isinstance(e, LogicGateTurret)]), 2)

    def test_moderate_balance_values(self):
        self.assertEqual(SHELL_PROFILE.damage, 12)
        self.assertGreater(SHELL_SPEED, 450)
        self.assertLess(TURRET_SHOT_TIMES[0], .45)
        self.assertGreater(ULTIMATE_RADIUS, 140)
        # Task 10: Bellows has his own three-hit combo; no single hit exceeds the shared basics.
        shared = Benoit.normal_attacks
        for name, spec in Bellows.normal_attacks.items():
            self.assertLessEqual(spec.profile.damage, shared['kick'].profile.damage, name)


# ---- 4/5. 200 HP and the delayed KO -------------------------------------------------------------------
class FakeBoard:
    """health_system.v semantics: 100 units, saturating subtraction, KO at 0."""
    def __init__(self):
        self.snapshot = Snapshot(state=S.FIGHT, round_id=7, hp1=100, hp2=100, linked=True)
        self.packets = []

    def hits(self, h1, h2):
        self.packets.append((h1, h2))
        damage = (0, 8, 12, 2, 3)
        s = self.snapshot
        hp1, hp2 = max(0, s.hp1 - damage[h1]), max(0, s.hp2 - damage[h2])
        state = S.ROUND_OVER if not hp1 or not hp2 else s.state
        self.snapshot = replace(s, hp1=hp1, hp2=hp2, state=state)


class HealthTests(Harness):
    def test_every_professor_starts_with_double_hp(self):
        for c in ROSTER:
            with self.subTest(c=c.id):
                self.setup_fight(c, BEN if c is not BEN else BHU)
                self.assertEqual((self.shown.hp1, self.shown.hp2), (MAX_HP, MAX_HP))
        self.assertEqual(MAX_HP, 200)
        self.assertEqual((TRAINING_SNAPSHOT.hp1, TRAINING_SNAPSHOT.hp2), (MAX_HP, MAX_HP))

    def test_damage_values_unchanged_and_bars_in_percent(self):
        self.setup_fight(BEN, BEL)
        self.a.x, self.b.x = 400, 490; self.frame(n=2)
        self.frame(A(punch=True)); self.frame(n=40)
        self.assertEqual(self.shown.hp2, MAX_HP - 6)                           # Benoit's left punch (Task 14)
        self.assertEqual(self.session.authority.snapshot.hp2, HARDWARE_HP - 3)  # board units = HP / 2

    def test_fpga_mapping_uses_legacy_packets_and_never_kos_early(self):
        board, health = FakeBoard(), MatchHealth()
        health.sync(board.snapshot)
        rng = random.Random(5)
        while not health.pending:
            amount = rng.choice((2, 4, 6, 7, 8, 10, 12, 18, 20, 32))
            health.deliver(board, 'fpga', [DamageEvent(0, amount)])
            if not health.pending:
                self.assertEqual(board.snapshot.state, S.FIGHT)
                self.assertIn(board.snapshot.hp2 - math.ceil(health.hp[1] / 2), (0, 1))   # at most 1 deferred unit
        self.assertEqual(health.hp[1], 0)
        self.assertEqual(board.snapshot.state, S.FIGHT)                         # KO held back
        self.assertGreaterEqual(board.snapshot.hp2, 1)
        self.assertTrue(all(code in (0, 1, 2, 3, 4) for pair in board.packets for code in pair))
        health.finalize(board, 'fpga')
        health.finalize(board, 'fpga')                                          # no duplicate KO
        self.assertEqual(health.ko_events, 1)
        self.assertEqual((board.snapshot.hp2, board.snapshot.state), (0, S.ROUND_OVER))
        self.assertGreater(board.snapshot.hp1, 0)

    def test_finishing_ultimate_plays_out_before_the_ko(self):
        self.setup_fight(FAT, BEN)
        self.a.x, self.b.x = 400, 820; self.frame(n=2)
        self.session.health.hp[1] = 6                                           # dies on the first pulse
        self.a.special_gauge = 100
        self.frame(A(special=True))
        overload = next(e for e in self.arena.ability_objects if isinstance(e, CircuitOverload))
        self.wait(lambda: self.session.health.pending)
        self.assertEqual(self.shown.hp2, 0)
        self.assertEqual(self.session.authority.snapshot.state, S.FIGHT)        # round not over yet
        self.assertTrue(self.b.defeated)
        self.wait(lambda: self.session.authority.snapshot.state != S.FIGHT)
        self.assertIn(3, overload.fired)                                      # the final explosion happened
        self.assertTrue(self.b.grounded)
        self.assertNotIn(self.b.reaction, ('hit', 'fall'))                     # landed before the KO
        self.assertEqual(self.session.health.ko_events, 1)
        self.assertEqual(self.session.authority.snapshot.winner, 1)

    def test_finishing_cinematic_is_not_interrupted(self):
        self.setup_fight(BEN, BEL)
        self.session.health.hp[1] = 10
        self.a.x, self.b.x = 400, 700; self.frame(n=2)
        self.a.special_gauge = 100
        self.frame(A(special=True))
        self.assertIsNotNone(self.arena.cinematics.active)
        self.wait(lambda: self.session.health.pending, limit=2000)
        self.wait(lambda: self.session.authority.snapshot.state != S.FIGHT, limit=2000)
        self.assertEqual(self.session.authority.snapshot.winner, 1)

    def test_defeated_player_cannot_act_and_normal_ko_waits_for_the_reaction(self):
        self.setup_fight(BEN, BEL)
        self.session.health.hp[1] = 6                                           # one left punch (6)
        self.a.x, self.b.x = 400, 490; self.frame(n=2)
        self.frame(A(punch=True))
        self.wait(lambda: self.session.health.pending)
        self.assertEqual(self.session.authority.snapshot.state, S.FIGHT)
        self.opponent_control = A(punch=True, skill=True)
        self.frame()
        self.assertEqual((self.b.attack, self.b.ability), ('', ''))
        self.opponent_control = A()
        held = 0
        while self.session.authority.snapshot.state == S.FIGHT:
            self.frame(A(punch=True)); held += 1                               # winner can't start new attacks
            self.assertLess(held, int(KO_TIMEOUT / S.STEP) + 5)
        self.assertGreaterEqual(held * S.STEP, KO_MIN_HOLD - .05)
        self.assertEqual(self.session.authority.snapshot.winner, 1)

    def test_safety_timeout(self):
        self.setup_fight(BEN, BEL)
        self.session.health.hp[1] = 6                                           # one left punch (6)
        self.arena.ko_settled = lambda defeated: False                         # never "settles"
        self.a.x, self.b.x = 400, 490; self.frame(n=2)
        self.frame(A(punch=True))
        self.wait(lambda: self.session.health.pending)
        steps = 0
        while self.session.authority.snapshot.state == S.FIGHT:
            self.frame(); steps += 1
            self.assertLess(steps, int(KO_TIMEOUT / S.STEP) + 10)
        self.assertAlmostEqual(steps * S.STEP, KO_TIMEOUT, delta=.1)

    def test_next_round_restores_full_hp(self):
        self.setup_fight(BEN, BEL)
        self.session.health.hp[1] = 6                                           # one left punch (6)
        self.a.x, self.b.x = 400, 490; self.frame(n=2)
        self.frame(A(punch=True))
        self.wait(lambda: self.session.authority.snapshot.state != S.FIGHT)
        self.session.authority.start(); self.session.authority.advance(3); self.session.synchronize()
        self.assertEqual((self.shown.hp1, self.shown.hp2), (MAX_HP, MAX_HP))
        self.assertFalse(self.session.health.pending)
        self.assertFalse(any(getattr(f, 'defeated', False) for f in self.session.arena.fighters))


# ---- 6. start screen ------------------------------------------------------------------------------------
@unittest.skipIf(pg is None, 'pygame unavailable')
class StartScreenTests(unittest.TestCase):
    def test_all_professors_without_overlap(self):
        pg.display.init(); pg.font.init(); pg.display.set_mode((S.WIDTH, S.HEIGHT))
        from game1.renderer import Renderer
        from game1.screens import Screens
        from game1 import flow as F
        for n in range(1, 10):
            rects = Screens.card_layout(n)
            self.assertEqual(len(rects), n)
            for i, a in enumerate(rects):
                self.assertTrue(pg.Rect(560, 100, 720, 560).contains(a))
                for b in rects[i + 1:]:
                    self.assertFalse(a.colliderect(b))
            sizes = {(r.width, r.height) for r in rects}
            self.assertEqual(len(sizes), 1)                                     # consistent proportions
        flow = F.Flow(main_menu=True); screens = Screens(flow.roster, Renderer())
        drawn = []
        original = screens.portrait
        screens.portrait = lambda s, c, kind, rect, flip=False: (drawn.append(c.id), original(s, c, kind, rect, flip))
        screens.draw(pg.Surface((S.WIDTH, S.HEIGHT)), flow, 1.0)
        self.assertEqual(sorted(drawn), sorted(c.id for c in ROSTER if c.enabled))


# ---- 7-10. Fatemeh ------------------------------------------------------------------------------------
@unittest.skipIf(pg is None, 'pygame unavailable')
class FatemehVisualTests(Harness):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init(); pg.display.set_mode((S.WIDTH, S.HEIGHT))
        from game1.renderer import Renderer
        cls.renderer = Renderer()
        cls.v = cls.renderer.visuals['professor_fatemeh']

    # Task 11: Fatemeh now uses the named animation pack; these keep the Task 6 intent
    # (feet on the floor, a thicker but not longer wire, glitch-free fast state changes).
    def feet(self, name, index):
        from game1.fatemeh_visuals import SCALE
        image, anchor = self.v.lib.get('character/' + name, SCALE, index, 1)
        return image.get_bounding_rect(min_alpha=128).bottom - anchor[1]

    def test_grounded_frames_stand_on_the_floor(self):
        for name in ('idle', 'walk_forward', 'walk_backward', 'attack_1_left_punch', 'attack_2_right_punch',
                     'red_wire_attack', 'breadboard_block_hold', 'thunder_arrow_release', 'ultimate_circuit_control'):
            for index in range(self.v.lib.count('character/' + name)):
                self.assertLessEqual(abs(self.feet(name, index)), 3, (name, index))
        self.assertLess(self.feet('jump_rise', 3), -3)                          # airborne poses lift

    def test_wire_is_thicker_but_not_longer(self):
        import json
        from game1.fatemeh_visuals import ROOT
        data = json.loads((ROOT / 'wire_thickness_measurement.json').read_text())
        self.assertIn('wire', json.dumps(data).lower())                         # measured by the pack
        self.assertEqual(WIRE_ATTACK.reach, 122)                                 # hitbox unchanged
        # The drawn full wire ends at the gameplay reach (hand + cable ~ centre-to-centre WIRE_RANGE).
        from game1.fatemeh_visuals import SCALE
        m = self.v.lib.meta
        hand = (m['character/red_wire_attack']['frames'][0]['attachments'][0]['point'][0] - 384) * SCALE
        image = pg.image.load(str(ROOT / 'equipment/red_wire/frame_002.png'))
        cable = (image.get_bounding_rect(min_alpha=90).right - 128) * SCALE * .68
        self.assertLess(abs(hand + cable - (WIRE_ATTACK.reach + 60)), 12)

    def test_instant_arrow_and_glitch_free_state_changes(self):
        from game1.fatemeh import ARROW_RELEASE
        self.setup_fight(FAT, BEN)
        canvas = pg.Surface((S.WIDTH, S.HEIGHT))
        self.renderer.set_characters((FAT, BEN))
        self.a.x, self.b.x = 300, 900; self.frame(n=2)
        self.frame(A(skill=True))
        self.assertEqual(self.a.ability, 'arrow')                                # starts on the press
        self.assertEqual(self.a.arrow_charges, 2)                                # a charge spent on the press (2026-11-30)
        self.frame(n=int(ARROW_RELEASE / S.STEP) + 1)                             # bow draw, then release
        self.assertEqual(len([e for e in self.arena.ability_objects if isinstance(e, ThunderArrow)]), 1)
        self.assertLessEqual(ARROW_SECONDS, .3)
        rng = random.Random(9)
        t = 1.0
        for i in range(900):        # arrow fire/impact, block, skill<->defence switches, hits mid-animation
            c = rng.random()
            control = (A(skill=True) if c < .05 else A(S.BLOCK) if c < .2 else A(S.DOWN) if c < .35
                       else A(punch=True) if c < .45 else A())
            self.opponent_control = A(punch=True) if rng.random() < .08 else A()
            if i % 120 == 0:
                self.b.x = self.a.x + rng.choice((90, 170, 500))
            self.frame(control); t += S.STEP
            self.renderer.draw(canvas, self.arena, self.session.snapshot, t, 'keyboard', '', False)
            name, index = self.v.choose(self.a, 1, t)
            if self.a.grounded and not self.a.reaction and name != 'landing':
                self.assertLessEqual(abs(self.feet(name, index)), 4, (name, index))
        cached = [image for frames, _ in self.v.lib.frames.values() for image in frames]
        self.assertTrue(all(image.get_alpha() in (None, 255) for image in cached))   # no leaked alpha


# ---- 11. startup ----------------------------------------------------------------------------------------
@unittest.skipIf(pg is None, 'pygame unavailable')
class StartupTests(unittest.TestCase):
    def test_lazy_visuals_shared_images_and_deferred_audio(self):
        pg.display.init(); pg.font.init(); pg.display.set_mode((S.WIDTH, S.HEIGHT))
        from game1 import image_cache
        from game1.renderer import Renderer
        from game1.audio import Audio
        image_cache.clear()
        r = Renderer()
        self.assertFalse(any(r.visuals.built(c.id) for c in ROSTER))           # nothing built at startup
        self.assertTrue(all(c.id in r.visuals for c in ROSTER))                # but every professor known
        reads = image_cache.stats['disk_reads']
        r.preload((BEN, BHU))
        self.assertTrue(r.visuals.built('professor_benoit') and r.visuals.built('professor_bhutta'))
        # Benoit and Bhutta: one portrait each, plus the 2026-11-26 sheets kept by their visuals
        # (Benoit's BICYCLE RUSH rider_sheet.png, Bhutta's shadow-sequence clone_kick.png).  Their
        # named animation frames are still decoded and scaled once, never kept full-size.
        # +1 (2026-12-01): preload also prepares the ultimate cut-in art so the fight start never stalls.
        # +1 (2026-12-02): Bhutta's cut-in uses his VS portrait; it was missed before and read from
        # disk on his first ultimate (a ~110 ms hitch).
        self.assertEqual(image_cache.stats['disk_reads'] - reads, 6)
        r.preload((BEN,))
        self.assertEqual(image_cache.stats['disk_reads'] - reads, 6)
        audio = Audio(True)
        if getattr(audio, '_pending', None):
            audio.play('explosion')                                            # built on demand, never skipped
            self.assertIn('explosion', audio.sounds)
            while not audio.ready:
                audio.pump()
            self.assertIn('overload_hum', audio.sounds)


# ---- 12. hardware compatibility --------------------------------------------------------------------------
class CompatibilityTests(unittest.TestCase):
    def test_controls_and_packets_unchanged(self):
        self.assertEqual(S.DAMAGE, (0, 8, 12, 2, 3))
        self.assertEqual(S.ATTACKS['punch'][4], 1)
        for amount in (2, 3, 4, 5, 6, 7, 10, 18, 20, 32, 100):
            self.assertEqual(sum(HW[p] for p in hardware_damage_packets(amount)), amount)
        from game1.ability_input import AbilityInput
        self.assertTrue(callable(AbilityInput().poll))


if __name__ == '__main__':
    unittest.main()
