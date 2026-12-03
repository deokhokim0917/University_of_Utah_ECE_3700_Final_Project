"""Task 4: Professor Bellows (logic-gate turrets, construction sequence, sonic wall pin)."""
import os
import random
import unittest
from pathlib import Path
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
try:
    import pygame as pg
except ImportError:
    pg = None
from common import settings as S
from common.authority import LocalAuthority
from common.fighter import overlaps
from game1.actions import ActionControls as A
from game1.app import Session
from game1.bellows import (Bellows, ChargeSlot, GiantSpeaker, LogicGateTurret, SonicPin, TurretShell,
                           CHARACTER_ID, CONSTRUCTION_SECONDS, CONSTRUCTION_CUES, FEEDBACK_CHARGE, FEEDBACK_CLOSER,
                           FEEDBACK_GAUGE, FEEDBACK_TURRET, PIN_HOLD, PIN_LIFT,
                           PRESSURE_END, READY, RECHARGING, DEPLOYED, RESERVED, SHELL_PROFILE,
                           SHELL_SPEED, SONIC_PROFILE, SONIC_SECONDS, TURRET_RECHARGE_SECONDS,
                           TURRET_SHOT_TIMES, ULTIMATE_RADIUS, WAVE_TOP, STEP_BACK)
from game1.benoit import Benoit
from game1.bhutta import Bhutta, CloneManager
from game1.cinematics import profile_for
from game1.combat import AbilityCPU, deliver_events, hardware_damage_packets
from game1.habtamu import Habtamu
from game1.health import MAX_HP
from game1.menu_input import CONFIRM, MENU_DOWN
from game1.roster import ROSTER, SelectedArena
from game1.training import TrainingArena, TrainingDummy, DUMMY_X

BEL = next(c for c in ROSTER if c.factory is Bellows)
BEN = next(c for c in ROSTER if c.factory is Benoit)
BHU = next(c for c in ROSTER if c.factory is Bhutta)
HAB = next(c for c in ROSTER if c.factory is Habtamu)
ASSETS = Path(__file__).resolve().parents[1] / 'assets' / 'bellows'


class RecordingAudio:
    def __init__(self):
        self.played = []

    def play(self, name):
        self.played.append(name)


def training_session():
    session = Session(LocalAuthority(round_timer=False), main_menu=True)
    session.flow.update(.01, {MENU_DOWN}); session.flow.update(.01, {CONFIRM}); session.selection()
    session.flow.index = next(i for i, c in enumerate(session.flow.roster) if c is BEL)
    session.flow.update(.01, {CONFIRM})
    assert session.flow.update(.5, set()) == 'training'
    session.start_training(); session.block_controls = False
    return session


class Harness(unittest.TestCase):
    """A real Session (fixed step, presentation hold, edge discarding) with a neutral CPU."""

    def setup_fight(self, player=BEL, opponent=BEN, cpu=False):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = next(i for i, c in enumerate(session.flow.roster) if c is player)
        session.flow.update(.01, {'confirm'})
        session.flow.cpu = opponent
        session.start_fight()
        session.authority.advance(3); session.synchronize()
        session.block_controls = False
        if not cpu:
            session.computer.decide = lambda *args, **kw: A()
        self.session, self.arena = session, session.arena
        self.a, self.b = self.arena.fighters
        self.audio = RecordingAudio()
        return session

    def frame(self, control=None, n=1):
        for _ in range(n):
            self.session.simulate(S.STEP, S.STEP, control or A(), True, self.audio)

    @property
    def hp2(self):
        return self.session.snapshot.hp2                  # shown HP (MAX_HP = 200)

    def place(self):
        """Instant deployment: the turret exists after the press step; Bellows never casts."""
        before = len(self.objects(LogicGateTurret))
        self.frame(A(skill=True))
        self.assertEqual(self.a.ability, '')
        self.assertEqual(len(self.objects(LogicGateTurret)), before + 1)
        self.frame(n=2)                                    # release the button

    def objects(self, kind):
        return [e for e in self.arena.ability_objects if isinstance(e, kind) and not e.expired]

    def wait(self, condition, limit=2000):
        for _ in range(limit):
            if condition():
                return True
            self.frame()
        self.fail('condition never became true')

    def start_ultimate(self, distance=420):
        """Turret placed, gauge full, opponent ahead: accepted ultimate (returns turret)."""
        self.b.x = min(S.WIDTH - 60, self.a.x + distance)
        self.place()
        turret = self.objects(LogicGateTurret)[0]
        self.a.special_gauge = 100
        self.frame(A(special=True))
        self.assertEqual(self.a.ability, 'sonic')
        return turret

    def finish_construction(self):
        self.wait(lambda: self.arena.cinematics.active is None)


class IdentityTests(Harness):
    def test_roster_entry_assets_and_cinematic_kind(self):
        self.assertEqual(BEL.id, 'professor_bellows')
        self.assertEqual(BEL.name, 'PROFESSOR BELLOWS')
        self.assertEqual(Bellows.character_id, CHARACTER_ID)
        # Task 10: the named animation pack replaced the old atlases (portrait kept).
        for name in ('bellows_portrait.png', 'animation_metadata.json', 'construction_timeline.json',
                     'character/idle/frame_000.png', 'equipment/foam_wedge/frame_000.png',
                     'equipment/logic_gate_turret/idle/frame_000.png', 'equipment/giant_speaker/complete/frame_000.png',
                     'equipment/hammer/frame_000.png', 'equipment/wrench/frame_000.png',
                     'vfx/sonic_wave/frame_000.png', 'vfx/foam_shield_impact/frame_000.png'):
            self.assertTrue((ASSETS / name).is_file(), name)
        profile = profile_for('professor_bellows')
        self.assertEqual(profile.kind, 'sequence')
        self.assertTrue(profile.freezes_world)
        self.assertTrue(1.5 <= profile.duration <= 2.0)                     # Task 10: requested 1.5-2.0 s
        self.assertEqual(profile.duration, CONSTRUCTION_SECONDS)
        for other in ('professor_benoit', 'professor_bhutta', 'professor_habtamu'):
            self.assertEqual(profile_for(other).kind, 'cutin')            # no global lengthening
            self.assertFalse(profile_for(other).freezes_world)

    def test_balance_constants_and_hardware_mapping(self):
        self.assertEqual((SONIC_PROFILE.damage, SONIC_PROFILE.chip, SONIC_PROFILE.gauge_gain), (32, 8, 0))
        self.assertEqual((SHELL_PROFILE.damage, SHELL_PROFILE.chip), (12, 6))      # guard halves a shell
        self.assertEqual(TURRET_RECHARGE_SECONDS, 5.0)
        self.assertTrue(.6 <= PIN_HOLD <= .8)
        for amount in (32, 8, 2):
            packets = hardware_damage_packets(amount)
            self.assertEqual(sum({2: 12, 1: 8, 4: 3, 3: 2}[p] for p in packets), amount)

    def test_select_versus_and_training(self):
        self.setup_fight()
        self.assertIsInstance(self.a, Bellows)
        session = training_session()
        self.assertIsInstance(session.arena.fighters[0], Bellows)
        self.assertIsInstance(session.arena.fighters[1], TrainingDummy)


class ChargeTests(Harness):
    def test_two_charges_then_third_rejected_without_side_effects(self):
        self.setup_fight(); self.b.x = S.WIDTH - 60
        self.assertEqual(self.a.ready_charges, 2)
        self.place(); self.place()
        self.assertEqual(len(self.objects(LogicGateTurret)), 2)
        self.assertEqual([s.state for s in self.a.slots], [DEPLOYED, DEPLOYED])
        self.frame(A(skill=True))
        self.assertEqual(self.a.ability, '')
        self.assertEqual(self.a.feedback, FEEDBACK_CHARGE)
        self.assertEqual(len(self.objects(LogicGateTurret)), 2)
        self.assertEqual(self.a.skill_status(), ('TURRET 0/2', False))

    def test_recharge_starts_only_when_turret_disappears_and_lasts_five_seconds(self):
        self.setup_fight(); self.b.x = S.WIDTH - 60
        self.place()
        turret = self.objects(LogicGateTurret)[0]
        slot = self.a.slots[turret.slot]
        while not turret.expired:
            self.assertEqual(slot.state, DEPLOYED)
            self.assertEqual(slot.remaining, 0.0)
            self.frame()
        self.assertEqual(turret.shots, 2)
        self.assertEqual(slot.state, RECHARGING)
        steps = 0
        while slot.state != READY:
            self.frame(); steps += 1
            self.assertLess(steps, 2000)
        self.assertAlmostEqual(steps * S.STEP, TURRET_RECHARGE_SECONDS, delta=2 * S.STEP)

    def test_slots_recharge_independently(self):
        self.setup_fight(); self.b.x = S.WIDTH - 60
        self.place()
        self.frame(n=40)
        self.place()
        first, second = sorted(self.objects(LogicGateTurret), key=lambda t: t.serial)
        gone = {}
        ready = {}
        for i in range(3000):
            for t in (first, second):
                if t.expired and t.serial not in gone:
                    gone[t.serial] = i
                if self.a.slots[t.slot].state == READY and t.serial in gone and t.serial not in ready:
                    ready[t.serial] = i
            if len(ready) == 2:
                break
            self.frame()
        self.assertGreater(gone[second.serial], gone[first.serial])
        for t in (first, second):
            self.assertAlmostEqual((ready[t.serial] - gone[t.serial]) * S.STEP, TURRET_RECHARGE_SECONDS, delta=3 * S.STEP)
        self.assertNotEqual(ready[first.serial], ready[second.serial])

    def test_dropped_deployment_request_refunds_the_slot(self):
        self.setup_fight(); self.b.x = S.WIDTH - 60
        self.a.deploy_now(self.b)
        self.assertEqual(sorted(s.state for s in self.a.slots), [READY, RESERVED])
        self.a.spawn_requests.clear()                            # e.g. a hit / KO in the same step
        self.frame()
        self.assertEqual([s.state for s in self.a.slots], [READY, READY])
        self.frame(n=80)
        self.assertFalse(self.objects(LogicGateTurret))
        self.assertEqual(self.a.ready_charges, 2)

    def test_instant_deployment_never_locks_movement(self):
        self.setup_fight(); self.b.x = S.WIDTH - 60
        x0 = self.a.x
        self.frame(A(S.RIGHT, skill=True))
        self.assertEqual(len(self.objects(LogicGateTurret)), 1)
        self.assertEqual(self.a.ability, '')
        self.assertGreater(self.a.x, x0)                        # walked in the same step
        self.frame(A(S.RIGHT), 10)
        self.assertGreater(self.a.x, x0 + 20)


class TurretTests(Harness):
    def test_exactly_two_shots_even_with_a_huge_step(self):
        self.setup_fight(); self.b.x = S.WIDTH - 60
        self.place()
        turret = self.objects(LogicGateTurret)[0]
        turret.update(self.arena, 10.0)
        turret.update(self.arena, 10.0)
        shells = [e for e in self.arena.ability_objects if isinstance(e, TurretShell)]
        self.assertEqual(len(shells), 2)
        self.assertEqual(turret.shots, 2)
        self.assertTrue(turret.expired)
        self.assertEqual(len({s.hit_id for s in shells}), 2)
        slot = self.a.slots[turret.slot]
        self.assertEqual((slot.state, slot.remaining), (RECHARGING, TURRET_RECHARGE_SECONDS))

    def test_shot_timing_and_finite_jumpable_shells(self):
        self.setup_fight(); self.b.x = S.WIDTH - 60
        self.place()
        turret = self.objects(LogicGateTurret)[0]
        self.wait(lambda: turret.shots == 1)
        self.assertAlmostEqual(turret.age, TURRET_SHOT_TIMES[0], delta=S.STEP * 1.5)
        shell = self.objects(TurretShell)[0]
        x0 = shell.x; self.frame()
        self.assertAlmostEqual(shell.x - x0, SHELL_SPEED * S.STEP * turret.direction, places=4)
        # The shell travels low: an airborne opponent above it is not hit.
        _, top, _, h = shell.body
        self.assertGreater(top, S.FLOOR - 100)
        self.b.y = S.FLOOR - 120                                    # feet 120 px up (jump apex ~164)
        self.b.x = shell.x
        self.assertFalse(overlaps(shell.body, self.b.body))
        self.b.y = S.FLOOR
        self.assertTrue(overlaps(shell.body, self.b.body))

    def test_turret_is_untargetable_and_keeps_its_direction(self):
        self.setup_fight(); self.b.x = S.WIDTH - 60
        self.place()
        turret = self.objects(LogicGateTurret)[0]
        box = (turret.x - 40, S.FLOOR - 100, 80, 100)
        self.assertTrue(all(target is not turret for _, target, _ in self.arena.candidates(1, box, turret.x)))
        self.assertFalse(hasattr(turret, 'hittable') or hasattr(turret, 'body'))
        direction = turret.direction
        self.a.x = S.WIDTH - 120; self.b.x = 200                  # Bellows now faces left
        self.frame(n=3)
        self.assertEqual(self.a.facing, -1)
        self.wait(lambda: turret.shots == 2 or turret.expired)
        self.assertEqual(turret.direction, direction)
        self.assertTrue(all(s.direction == direction for s in self.arena.ability_objects if isinstance(s, TurretShell)))

    def test_shells_persist_after_turret_vanishes_and_each_hits_once(self):
        self.setup_fight()
        self.b.x = self.a.x + 520
        self.place()
        turret = self.objects(LogicGateTurret)[0]
        self.wait(lambda: turret.expired)
        self.assertNotIn(turret, self.arena.ability_objects)
        self.assertTrue(self.objects(TurretShell))                         # the second shot flies on
        self.wait(lambda: not self.objects(TurretShell))
        self.assertEqual(self.hp2, MAX_HP - 2 * SHELL_PROFILE.damage)

    def test_shell_on_block_is_chip(self):
        self.setup_fight()
        self.session.computer.decide = lambda *args, **kw: A(S.BLOCK)
        self.b.x = self.a.x + 400
        self.place()
        self.wait(lambda: not self.objects(TurretShell) and not self.objects(LogicGateTurret))
        self.assertEqual(self.hp2, MAX_HP - 2 * SHELL_PROFILE.chip)

    def test_shell_passes_through_an_invulnerable_clone(self):          # Task 17
        self.setup_fight(opponent=BHU)
        manager = CloneManager(1, 77, self.b)
        clone = manager.clones[0]
        for other in manager.clones[1:]:
            other.x = S.WIDTH - 48
        clone.x = self.b.x - 160
        self.arena.clone_managers[1] = manager
        shell = TurretShell(0, clone.x - 30, S.FLOOR - 69, 1, (0, 'turret', 1, 0))
        self.arena.add_effect(shell)
        for _ in range(10):
            shell.update(self.arena, S.STEP)
        self.assertEqual(clone.hits, 0)                                    # no damage, no dissolve
        self.assertFalse(shell.expired)                                    # not absorbed by the echo
        self.assertFalse(self.arena.extra_hits)                            # original not reached yet


class UltimateEligibilityTests(Harness):
    def test_failed_attempts_consume_nothing(self):
        self.setup_fight(); self.b.x = S.WIDTH - 60
        self.a.special_gauge = 60
        self.frame(A(special=True))
        self.assertEqual((self.a.ability, self.a.special_gauge, self.a.feedback), ('', 60, FEEDBACK_GAUGE))
        self.assertIsNone(self.arena.cinematics.active)
        self.frame()
        self.a.special_gauge = 100
        self.frame(A(special=True))
        self.assertEqual((self.a.ability, self.a.special_gauge, self.a.feedback), ('', 100, FEEDBACK_TURRET))
        self.place()
        turret = self.objects(LogicGateTurret)[0]
        self.a.x = turret.x - turret.direction * (ULTIMATE_RADIUS + 60)
        self.frame(A(special=True))
        self.assertEqual((self.a.ability, self.a.special_gauge, self.a.feedback), ('', 100, FEEDBACK_CLOSER))
        self.assertFalse(turret.reserved)
        self.assertIsNone(self.arena.cinematics.active)
        self.wait(lambda: turret.expired)                                   # it still fires normally
        self.assertEqual(turret.shots, 2)
        self.assertEqual(self.a.special_gauge, 100)

    def test_nearest_turret_with_deterministic_tie_break(self):
        self.setup_fight(); self.b.x = S.WIDTH - 60
        self.place(); self.frame(n=10); self.place()
        first, second = sorted(self.objects(LogicGateTurret), key=lambda t: t.serial)
        first.x, second.x = self.a.x + 100, self.a.x - 60
        self.assertIs(self.a.eligible_turret(), second)
        first.x, second.x = self.a.x + 80, self.a.x - 80                   # tie: oldest serial
        self.assertIs(self.a.eligible_turret(), first)
        first.x = self.a.x + 300
        self.assertIs(self.a.eligible_turret(), second)

    def test_accepted_ultimate_reserves_consumes_once_and_recharges(self):
        self.setup_fight()
        turret = self.start_ultimate()
        self.assertEqual(self.a.special_gauge, 0)
        self.assertTrue(turret.consumed and turret.expired)
        slot = self.a.slots[turret.slot]
        self.assertEqual((slot.state, slot.remaining), (RECHARGING, TURRET_RECHARGE_SECONDS))
        self.assertEqual(len(self.objects(GiantSpeaker)), 1)
        # Task 10: builds BUILD_OFFSET behind the device, casts after stepping back STEP_BACK further.
        self.assertEqual(self.a.work_x, max(48, min(S.WIDTH - 48, turret.x - turret.direction * 95)))
        self.assertEqual(self.a.x, max(48, min(S.WIDTH - 48, turret.x - turret.direction * (95 + STEP_BACK))))
        self.finish_construction()
        self.wait(lambda: slot.state == READY)
        self.assertEqual(self.a.slots[1 - turret.slot].state, READY)        # other slot untouched


class ConstructionTests(Harness):
    def test_world_freezes_while_presentation_advances_and_presses_are_dropped(self):
        self.setup_fight()
        self.b.x = self.a.x + 520
        self.place(); self.frame(n=8)
        self.b.x = self.a.x + 520
        self.place()                         # second turret near the opponent side
        shells = []
        self.wait(lambda: self.objects(TurretShell))
        shells = self.objects(TurretShell)
        self.a.special_gauge = 100
        self.arena.fx.add_debris(600, 400, 100, -100, (200, 200, 200))
        self.frame(A(special=True))
        cut = self.arena.cinematics.active
        self.assertIsNotNone(cut)
        self.assertTrue(self.arena.cinematics.freezes_world)
        others = [t for t in self.objects(LogicGateTurret)]
        snapshot = lambda: (self.a.ability_age, self.a.x, self.b.x, self.b.y, self.b.anim_time,
                            tuple(s.x for s in shells), tuple((t.age, t.shots) for t in others),
                            tuple(s.remaining for s in self.a.slots), self.arena.fx.debris[0].age,
                            self.arena.fx.shake_offset())
        before = snapshot()
        held = 0
        while self.arena.cinematics.active is not None:
            self.frame(A(S.RIGHT, punch=True, kick=True, skill=True, jump=True)); held += 1
            self.assertEqual(snapshot(), before)
            self.assertFalse(self.session.active_loops())
            self.assertLess(held, 400)
        self.assertGreater(cut.age, 0)
        self.assertAlmostEqual(held * S.STEP, CONSTRUCTION_SECONDS, delta=2 * S.STEP)
        self.assertFalse(self.session.pending.punch or self.session.pending.kick or self.session.pending.skill)
        self.assertEqual(self.a.ability, 'sonic')
        self.assertEqual(self.a.attack, '')
        names = [n for _, n in CONSTRUCTION_CUES]
        cues = [s for s in self.audio.played if s in set(names)]
        self.assertEqual(cues, names)                                       # Task 10 hammer/wrench cues
        self.assertEqual(names.count('hammer_hit'), 2)
        self.assertEqual(names.count('wrench_ratchet'), 2)
        self.frame(n=3)
        self.assertNotEqual(snapshot()[0], before[0])                       # play resumed

    def test_cast_is_protected_through_the_discharge(self):
        self.setup_fight()
        self.start_ultimate()
        self.finish_construction()
        self.assertFalse(self.a.hittable)
        self.wait(lambda: not self.a.ability)
        self.assertTrue(self.a.hittable or self.a.reaction)


class SonicPinTests(Harness):
    def run_pin(self, flip=False):
        self.setup_fight()
        if flip:
            self.a.x, self.b.x = S.WIDTH - 200, 500
            self.frame(n=2)
        turret = self.start_ultimate(distance=(-330 if flip else 420))
        direction = turret.direction
        self.assertEqual(direction, -1 if flip else 1)
        self.finish_construction()
        speaker = self.objects(GiantSpeaker)[0]
        self.wait(lambda: self.b.carry is not None or speaker.hit_result)
        self.assertEqual(speaker.hit_result, 'hit')
        self.assertEqual(self.hp2, MAX_HP - SONIC_PROFILE.damage // 4)
        pin = self.b.carry
        self.assertIsInstance(pin, SonicPin)
        self.assertEqual(self.b.reaction, 'fall')
        self.wait(lambda: pin.arrived)
        self.assertEqual(self.b.x, S.WIDTH - 48 if direction > 0 else 48)
        events = [e for e in self.arena.fx.sprite_events if e.kind == 'wall' and e.character_id == CHARACTER_ID]
        self.assertEqual(len(events), 1)
        held = 0
        while self.b.carry is pin:
            self.assertEqual(self.b.x, pin.wall_x)
            self.frame(); held += 1
            if held > 4:
                self.assertAlmostEqual(self.b.y, S.FLOOR - PIN_LIFT, delta=1)   # suspended
        self.assertGreaterEqual(self.a.ability_age + S.STEP, PRESSURE_END)
        self.assertTrue(pin.released)
        self.wait(lambda: self.b.reaction == 'down')
        self.wait(lambda: not self.b.reaction)
        self.assertTrue(self.b.grounded)
        self.assertEqual(self.b.y, S.FLOOR)
        self.assertEqual(self.hp2, MAX_HP - SONIC_PROFILE.damage)
        self.assertEqual(self.a.special_gauge, 0)                             # no self gauge
        self.wait(lambda: not self.a.ability)
        self.assertFalse(self.objects(GiantSpeaker))
        self.frame()
        self.assertFalse(self.arena.loops)

    def test_carry_suspend_release_rightward(self):
        self.run_pin()

    def test_carry_suspend_release_leftward(self):
        self.run_pin(flip=True)

    def test_wave_region_matches_the_drawn_band(self):
        self.setup_fight()
        self.start_ultimate()
        self.finish_construction()
        speaker = self.objects(GiantSpeaker)[0]
        self.wait(lambda: speaker.pressure and speaker.front_x > speaker.emit_x + 200)
        x, y, w, h = speaker.wave_box()
        self.assertEqual((y, h), (S.FLOOR - WAVE_TOP, WAVE_TOP))
        self.assertEqual(min(speaker.emit_x, speaker.front_x), x)
        self.assertAlmostEqual(x + w, max(speaker.emit_x, speaker.front_x))
        self.assertIn('pressure', self.arena.loops)
        self.assertEqual(self.session.active_loops(), ('pressure',))

    def test_holding_guard_does_not_stop_the_wave(self):
        # 2026-12-02 parry system: holding guard no longer blocks an ultimate.
        self.setup_fight()
        self.start_ultimate()
        self.finish_construction()
        speaker = self.objects(GiantSpeaker)[0]
        self.session.computer.decide = lambda *args, **kw: A(S.BLOCK)
        self.frame(n=int(SONIC_SECONDS / S.STEP) + 10)
        self.assertEqual(speaker.hit_result, 'hit')
        self.assertLess(self.hp2, MAX_HP - SONIC_PROFILE.chip)

    def test_parried_wave_deals_nothing_and_does_not_pin(self):
        self.setup_fight()
        self.start_ultimate()
        self.finish_construction()
        speaker = self.objects(GiantSpeaker)[0]
        for _ in range(int(SONIC_SECONDS / S.STEP) + 10):
            self.b.guard_press_age = 0.0                 # a perfectly timed fresh press every hit
            self.frame()
        self.assertEqual(speaker.hit_result, 'parried')
        self.assertIsNone(self.b.carry)
        self.assertEqual(self.hp2, MAX_HP)
        self.assertNotEqual(self.b.x, S.WIDTH - 48)

    def test_rejected_contact_neither_damages_nor_pins(self):
        self.setup_fight()
        self.start_ultimate()
        self.finish_construction()
        for _ in range(int(SONIC_SECONDS / S.STEP) + 10):
            self.b.invulnerable = 1.0
            self.frame()
        self.assertIsNone(self.b.carry)
        self.assertEqual(self.hp2, MAX_HP)

    def test_clone_only_contact_does_not_pin(self):
        self.setup_fight(opponent=BHU)
        self.b.x = self.a.x + 420
        self.place()
        turret = self.objects(LogicGateTurret)[0]
        self.a.special_gauge = 100
        self.frame(A(special=True))
        speaker = self.objects(GiantSpeaker)[0]
        # Original behind the speaker; one echo in front of it inside the wave.
        self.b.x = 48 if speaker.direction > 0 else S.WIDTH - 48
        manager = CloneManager(1, 9, self.b)
        clone = manager.clones[0]
        clone.x = speaker.emit_x + speaker.direction * 300
        clone.y = S.FLOOR
        self.arena.clone_managers[1] = manager
        self.a.ability_age = 0.0
        for i in range(int(.8 / S.STEP)):
            self.a.ability_age += S.STEP
            speaker.update(self.arena, S.STEP)
        self.assertEqual(clone.hits, 0)                    # Task 17: clones are invulnerable
        self.assertTrue(clone.alive or clone.state == 'pending')
        self.assertIsNone(speaker.hit_result)
        self.assertIsNone(self.b.carry)
        self.assertFalse(self.arena.extra_hits)

    def test_training_dummy_stays_anchored(self):
        session = training_session()
        arena = session.arena; p, dummy = arena.fighters
        audio = RecordingAudio()
        frame = lambda c=None, n=1: [session.simulate(S.STEP, S.STEP, c or A(), True, audio) for _ in range(n)]
        p.x = dummy.x - 420
        frame(A(skill=True)); frame(n=80)
        p.special_gauge = 100
        frame(A(special=True))
        self.assertEqual(p.ability, 'sonic')
        before = arena.stats.total
        for _ in range(int((CONSTRUCTION_SECONDS + SONIC_SECONDS) / S.STEP) + 20):
            frame()
            self.assertEqual(dummy.x, DUMMY_X)
            self.assertIsNone(getattr(dummy, 'carry', None))
        frame(n=round(SONIC_SECONDS / S.STEP))
        self.assertIn(SONIC_PROFILE.damage, [arena.stats.last_damage, arena.stats.total - before]
                      + [arena.stats.total - before - SHELL_PROFILE.damage * k for k in (1, 2)])
        self.assertEqual(session.authority.snapshot.hp2, 100)                  # never delivered


class CleanupTests(Harness):
    def phases(self):
        """Each yields after reaching a phase: construction, pre-hit wave, travel, suspension."""
        return ('construction', 'wave', 'travel', 'hold')

    def reach(self, phase):
        self.setup_fight()
        turret = self.start_ultimate()
        if phase == 'construction':
            self.frame(n=20)
            self.assertIsNotNone(self.arena.cinematics.active)
            return
        self.finish_construction()
        speaker = self.objects(GiantSpeaker)[0]
        if phase == 'wave':
            self.frame(n=int(.16 / S.STEP)); return
        self.wait(lambda: self.b.carry is not None)
        if phase == 'hold':
            self.wait(lambda: self.b.carry.arrived)
            self.frame(n=10)

    def assert_clean(self):
        self.assertFalse(self.objects(GiantSpeaker))
        self.assertFalse(self.objects(LogicGateTurret))
        self.assertFalse(self.arena.loops)
        self.assertIsNone(self.b.carry)
        self.assertIsNone(self.arena.cinematics.active)

    def test_round_end_cleans_up_every_phase(self):
        for phase in self.phases():
            with self.subTest(phase=phase):
                self.reach(phase)
                self.session.authority.finish_round()
                self.session.synchronize()
                self.assert_clean()
                self.assertEqual([s.state for s in self.a.slots], [READY, READY])
                self.assertEqual(self.a.ability, '')

    def test_caster_ko_releases_the_pin_and_removes_the_speaker(self):
        for phase in ('wave', 'travel', 'hold'):
            with self.subTest(phase=phase):
                self.reach(phase)
                self.a.alive = False; self.a.cancel_ability()
                self.frame(n=20)                                       # past any hit-stop
                self.assertFalse(self.objects(GiantSpeaker))
                self.frame()
                self.assertFalse(self.arena.loops)
                self.assertNotIsInstance(self.b.carry, SonicPin)
                for _ in range(400):
                    if self.b.grounded and self.b.reaction in ('', 'down', 'getup'):
                        break
                    self.frame()
                self.assertTrue(self.b.grounded)

    def test_pause_and_exit_silence_the_pressure_loop(self):
        self.reach('travel')
        self.assertEqual(self.session.active_loops(), ('pressure',))
        self.session.flow.paused = True
        self.assertEqual(self.session.active_loops(), ())
        self.session.flow.paused = False
        self.session.selection()
        self.assertEqual(self.session.active_loops(), ())


class CPUTests(Harness):
    def test_cpu_places_turrets_and_uses_the_ultimate(self):
        self.setup_fight(player=BEN, opponent=BEL, cpu=True)
        cpu = self.b
        self.assertIsInstance(cpu, Bellows)
        placed = used = False
        for i in range(4000):
            self.frame()
            if cpu.turrets:
                placed = True
                cpu.special_gauge = 100
            if cpu.ability == 'sonic':
                used = True; break
            if self.session.authority.snapshot.state != S.FIGHT:
                break
        self.assertTrue(placed)
        self.assertTrue(used)

    def test_strategy_hook_returns_validated_requests_only(self):
        self.setup_fight()
        self.assertIsNone(self.a.cpu_strategy(self.arena, 0, self.b))           # no gauge/turret
        self.b.x = S.WIDTH - 60
        self.place()
        self.a.special_gauge = 100
        self.assertTrue(self.a.cpu_strategy(self.arena, 0, self.b).special)
        self.a.x = 60
        plan = self.a.cpu_strategy(self.arena, 0, self.b)
        self.assertFalse(plan is not None and plan.special)


class RegressionTests(Harness):
    def test_other_professors_still_fight_bellows(self):
        for opponent in (BEN, BHU, HAB):
            with self.subTest(opponent=opponent.id):
                self.setup_fight(opponent=opponent, cpu=True)
                rng = random.Random(3700)
                for i in range(2400):
                    choice = rng.random()
                    control = A()
                    if choice < .03: control = A(skill=True)
                    elif choice < .05:
                        self.a.special_gauge = 100; control = A(special=True)
                    elif choice < .2: control = A(punch=True)
                    elif choice < .35: control = A(S.RIGHT)
                    elif choice < .5: control = A(S.LEFT)
                    elif choice < .55: control = A(S.BLOCK)
                    self.frame(control)
                    if self.session.authority.snapshot.state != S.FIGHT:
                        break
                    for f in self.arena.fighters:
                        self.assertTrue(48 <= f.x <= S.WIDTH - 48)
                        self.assertLessEqual(f.y, S.FLOOR)
                self.assertLessEqual(len(self.arena.ability_objects), 12)
                self.assertTrue(len(self.arena.fx.debris) <= 72)



# ---- Task 10: three-hit combo, Foam Wedge guard (gameplay) ---------------------------------------
from game1.bellows import BELLOWS_ATTACKS, COMBO, COMBO_WINDOW
from game1.combat_rules import Reaction


class ComboHarness(Harness):
    def setup_fight(self, player=BEL, opponent=BEN, cpu=False):
        super().setup_fight(player, opponent, cpu)
        self.opponent_control = A()
        if not cpu:
            self.session.computer.decide = lambda *args, **kw: self.opponent_control
        return self.session

    def put(self, a_x, b_x):
        self.a.x, self.b.x = a_x, b_x
        self.frame(n=2)

    def chain(self, presses, n=200, attacker=None):
        attacker = attacker or self.a
        target = self.b if attacker is self.a else self.a
        names, reactions = [], set()
        for i in range(n):
            if attacker is self.a:
                self.frame(presses.get(i, A()))
            else:
                self.opponent_control = presses.get(i, A())
                self.frame()
            reactions.add(target.reaction)
            if attacker.attack and (not names or names[-1][0] != attacker.attack_id):
                names.append((attacker.attack_id, attacker.attack))
        return [name for _, name in names], reactions


class ComboTests(ComboHarness):
    FAST = {0: A(punch=True), 20: A(punch=True), 44: A(punch=True)}

    def test_specs(self):
        self.assertEqual(COMBO, ('lpunch', 'rpunch', 'kick_finisher'))
        self.assertEqual(COMBO_WINDOW, .5)
        self.assertIs(Bellows.normal_attacks, BELLOWS_ATTACKS)
        for name in ('lpunch', 'rpunch', 'kick_single'):
            self.assertEqual(BELLOWS_ATTACKS[name].profile.reaction, Reaction.HIT)       # never a knockdown
        self.assertEqual(BELLOWS_ATTACKS['kick_finisher'].profile.reaction, Reaction.KNOCKDOWN)
        self.assertGreater(BELLOWS_ATTACKS['kick_finisher'].profile.push_speed, 200)

    def test_full_combo_knocks_down_both_directions(self):
        for a_x, b_x in ((560, 640), (720, 640)):
            with self.subTest(facing=1 if b_x > a_x else -1):
                self.setup_fight()
                self.put(a_x, b_x)
                facing, hp, bx = self.a.facing, self.hp2, self.b.x
                names, reactions = self.chain(self.FAST)
                self.assertEqual(names, list(COMBO))
                self.assertEqual(hp - self.hp2, sum(BELLOWS_ATTACKS[n].profile.damage for n in COMBO))
                self.assertIn('fall', reactions)
                self.assertIn('down', reactions)
                self.assertGreater((self.b.x - bx) * facing, 40)
                self.assertEqual(self.a.combo_completed, 1)
                self.assertEqual(self.a.combo_stage, 0)

    def test_kick_button_also_continues_and_alone_is_a_plain_kick(self):
        self.setup_fight()
        self.put(560, 640)
        names, reactions = self.chain({0: A(kick=True)}, 90)
        self.assertEqual(names, ['kick_single'])
        self.assertNotIn('fall', reactions)

    def test_single_hits_never_knock_down(self):
        for presses in ({0: A(punch=True)}, {0: A(kick=True)}, {0: A(punch=True), 20: A(punch=True)}):
            with self.subTest(presses=sorted(presses)):
                self.setup_fight()
                self.put(560, 640)
                names, reactions = self.chain(presses, 120)
                self.assertNotIn('fall', reactions)
                self.assertNotIn('down', reactions)

    def test_window_expiry_resets(self):
        self.setup_fight()
        self.put(560, 640)
        late = int((BELLOWS_ATTACKS['lpunch'].startup + COMBO_WINDOW) / S.STEP) + 12
        names, _ = self.chain({0: A(punch=True), late: A(punch=True)}, late + 40)
        self.assertEqual(names, ['lpunch', 'lpunch'])

    def test_miss_resets(self):
        self.setup_fight()
        self.put(300, 900)
        hp = self.hp2
        names, _ = self.chain({0: A(punch=True), 50: A(punch=True), 100: A(punch=True)}, 150)
        self.assertEqual(names, ['lpunch', 'lpunch', 'lpunch'])
        self.assertEqual(self.hp2, hp)

    def test_block_resets_and_only_chips(self):
        self.setup_fight()
        self.put(560, 640)
        self.opponent_control = A(S.DOWN)                    # the opponent guards with DOWN
        self.frame(n=3)
        hp = self.hp2
        names, reactions = self.chain({0: A(punch=True), 50: A(punch=True), 100: A(punch=True)}, 150)
        self.assertEqual(names, ['lpunch', 'lpunch', 'lpunch'])
        self.assertEqual(hp - self.hp2, 3 * BELLOWS_ATTACKS['lpunch'].profile.chip)
        self.assertEqual(reactions, {''})

    def test_interruption_resets(self):
        self.setup_fight()
        self.put(560, 640)
        self.chain({0: A(punch=True)}, 18)
        self.assertEqual(self.a.combo_stage, 1)
        self.a.receive_hit(1, 'punch')
        self.frame()
        self.assertEqual(self.a.combo_stage, 0)

    def test_combo_as_player_two_cpu_side(self):
        """Bellows on the right-hand / CPU side runs the same combo through the shared arena."""
        self.setup_fight(player=BEN, opponent=BEL)
        self.put(560, 640)
        names, reactions = self.chain(self.FAST, attacker=self.b)
        self.assertEqual(names, list(COMBO))
        self.assertIn('down', reactions)

    def test_round_reset_clears_combo(self):
        self.setup_fight()
        self.put(560, 640)
        self.chain({0: A(punch=True)}, 18)
        self.assertEqual(self.a.combo_stage, 1)
        self.a.clear_round_effects()
        self.assertEqual((self.a.combo_stage, self.a.combo_timer, self.a.combo_buffer), (0, 0.0, False))


class FoamWedgeTests(ComboHarness):
    def test_down_blocks_with_the_shared_reduction(self):
        for control in (A(S.DOWN), A(S.BLOCK)):          # joystick/keyboard DOWN, existing BLOCK
            with self.subTest(mask=control.mask):
                self.setup_fight()
                self.put(640, 720)
                self.frame(control, n=3)
                self.assertTrue(self.a.blocking)
                hp = self.session.snapshot.hp1
                self.opponent_control = A(punch=True)
                for _ in range(40):
                    self.frame(control)
                    self.opponent_control = A()
                chip = Benoit.normal_attacks['lpunch'].profile.chip
                self.assertEqual(hp - self.session.snapshot.hp1, chip)
                self.assertEqual(self.a.reaction, '')

    def test_guard_is_not_permanent_invulnerability(self):
        self.setup_fight()
        self.put(640, 720)
        self.frame(n=3)                                  # not guarding: a punch lands in full
        hp = self.session.snapshot.hp1
        self.opponent_control = A(punch=True)
        self.frame(); self.opponent_control = A(); self.frame(n=40)
        self.assertEqual(hp - self.session.snapshot.hp1, Benoit.normal_attacks['lpunch'].profile.damage)


@unittest.skipIf(pg is None, 'pygame unavailable')
class VisualTests(Harness):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init(); pg.display.set_mode((S.WIDTH, S.HEIGHT))
        from game1.renderer import Renderer
        from game1.training_stage import TrainingView
        cls.renderer = Renderer(); cls.view = TrainingView(cls.renderer)
        cls.canvas = pg.Surface((S.WIDTH, S.HEIGHT))

    def setUp(self):
        self.renderer._freeze_offset, self.renderer._frozen_at = 0.0, None

    def draw(self, t=1.0):
        self.renderer.draw(self.canvas, self.arena, self.session.authority.snapshot, t, 'keyboard', '', False)

    def record(self, v):
        """Wrap the animation library: every blit is logged as (name, index, x, facing)."""
        calls = []
        original = v.lib.blit

        def blit(s, name, scale, index, x, y, facing=1, alpha=None):
            calls.append((name, index, x, facing))
            return original(s, name, scale, index, x, y, facing, alpha)
        v.lib.blit = blit
        self.addCleanup(lambda: setattr(v.lib, 'blit', original))
        return calls

    def step_draw(self, control=None, n=1, t=None):
        for _ in range(n):
            self.frame(control)
            self.t = (t if t is not None else getattr(self, 't', 1.0)) + S.STEP
            t = None
            self.draw(self.t)

    def test_named_animations_load_at_one_fixed_scale(self):
        from game1.bellows_visuals import CHARACTER, SCALE, TURRET_SCALE, SPEAKER_SCALE
        self.setup_fight()
        self.renderer.set_characters((BEL, BEN))
        v = self.renderer.visuals['professor_bellows']
        self.assertAlmostEqual(SCALE, 162 / 550)
        self.assertAlmostEqual(TURRET_SCALE, 162 * .6 / 300)
        self.assertAlmostEqual(SPEAKER_SCALE, 162 * 1.8 / 660)
        for name in CHARACTER:                              # every supplied body animation is used
            frames, anchor = v.lib.frames[('character/' + name, round(SCALE, 5))]
            self.assertEqual({f.get_size() for f in frames}, {(round(768 * SCALE), round(640 * SCALE))}, name)
            self.assertEqual(anchor, (384 * SCALE, 600 * SCALE))
            for f in frames:
                self.assertTrue(f.get_flags() & pg.SRCALPHA)
                self.assertEqual(f.get_at((0, 0)).a, 0)       # transparent canvas, no black box
        image, anchor = v.lib.get('character/idle', SCALE, 0, -1)    # flip mirrors the anchor
        self.assertAlmostEqual(anchor[0], image.get_width() - 384 * SCALE)
        for item in ('equipment/foam_wedge', 'equipment/hammer', 'equipment/wrench'):
            self.assertTrue(any(k[0] == item for k in v.lib.frames), item)
        self.assertNotIn('character/ultimate_construction', {k[0] for k in v.lib.frames})   # montage not duplicated

    def test_foam_wedge_visible_absorbs_and_lowers_both_directions(self):
        for a_x, b_x in ((560, 640), (720, 640)):
            with self.subTest(facing=1 if b_x > a_x else -1):
                self.setup_fight()
                self.renderer.set_characters((BEL, BEN))
                v = self.renderer.visuals['professor_bellows']
                self.a.x, self.b.x = a_x, b_x
                self.t = 20.0
                calls = self.record(v)
                self.step_draw(n=6)
                self.assertNotIn('equipment/foam_wedge', [c[0] for c in calls])    # no wedge at rest
                calls.clear()
                self.step_draw(A(S.DOWN), n=40)                                   # DOWN raises the wedge
                foam = [c for c in calls if c[0] == 'equipment/foam_wedge']
                self.assertTrue(foam)
                self.assertIn('character/foam_shield_activation', [c[0] for c in calls])
                self.assertIn('character/foam_shield_hold', [c[0] for c in calls])
                facing = self.a.facing
                self.assertTrue(all((c[2] - self.a.x) * facing > 0 for c in foam))  # held in front, toward the attack
                self.assertTrue(all(c[3] == facing for c in foam))
                calls.clear()
                hp = self.session.snapshot.hp1
                benoit = self.b
                self.session.computer.decide = lambda *a, **k: A(punch=True)
                self.step_draw(A(S.DOWN))
                self.session.computer.decide = lambda *a, **k: A()
                self.step_draw(A(S.DOWN), n=40)
                names = [c[0] for c in calls]
                self.assertIn('character/foam_shield_impact', names)
                self.assertIn('vfx/foam_shield_impact', names)
                self.assertTrue({c[1] for c in calls if c[0] == 'equipment/foam_wedge'} & {1, 2})   # compression
                self.assertEqual(hp - self.session.snapshot.hp1, benoit.normal_attacks['punch'].profile.chip)
                calls.clear()
                self.step_draw(n=30)                                               # release lowers it
                names = [c[0] for c in calls]
                self.assertIn('character/foam_shield_recovery', names)
                self.assertEqual(names[-2:][-1] if names else '', names[-1])
                last = [c for c in calls if c[0].startswith('character/')][-1]
                self.assertEqual(last[0], 'character/idle')

    def test_attack_poses_follow_the_active_windows(self):
        self.setup_fight()
        self.renderer.set_characters((BEL, BEN))
        v = self.renderer.visuals['professor_bellows']
        self.a.x, self.b.x = 560, 640
        seen = []
        self.frame(A(punch=True))
        for i in range(60):
            if i in (20, 44):
                self.frame(A(punch=True))
            else:
                self.frame()
            if self.a.attack:
                spec = BELLOWS_ATTACKS[self.a.attack]
                name, index = v.choose(self.a, 200, 10.0)
                active = spec.startup <= self.a.age < spec.startup + spec.active
                self.assertEqual(index == 2, active, (self.a.attack, self.a.age))
                seen.append(name)
        self.assertEqual(sorted(set(seen)), ['attack_1_left_punch', 'attack_2_right_punch', 'attack_3_kick'])

    def test_turret_states_projectile_and_cosmetic_exit(self):
        self.setup_fight()
        self.renderer.set_characters((BEL, BEN))
        v = self.renderer.visuals['professor_bellows']
        self.b.x = self.a.x + 520
        self.t = 30.0
        calls = self.record(v)
        self.frame(A(skill=True))
        turret = self.objects(LogicGateTurret)[0]
        self.draw(self.t)
        while not turret.expired:
            self.step_draw()
        self.step_draw(n=30)
        names = {c[0] for c in calls}
        for state in ('deploy', 'idle', 'charge', 'fire', 'cooldown', 'disappear'):
            self.assertIn('equipment/logic_gate_turret/' + state, names)
        for effect in ('turret_deployment', 'turret_charge', 'turret_muzzle', 'turret_projectile',
                       'turret_projectile_trail', 'deployment_none'):
            if effect != 'deployment_none':
                self.assertIn('vfx/' + effect, names)
        self.assertNotIn('vfx/hammer_impact', names)                      # no construction FX here
        self.assertEqual(self.a.slots[turret.slot].state, RECHARGING)      # exit never delays the recharge
        calls.clear()
        self.step_draw(n=60)
        self.assertNotIn('equipment/logic_gate_turret/idle', {c[0] for c in calls})

    def test_full_ultimate_renders_with_frozen_world_clock(self):
        self.setup_fight()
        self.renderer.set_characters((BEL, BEN))
        v = self.renderer.visuals['professor_bellows']
        self.draw()
        calls = self.record(v)
        self.start_ultimate()
        self.assertTrue(self.renderer.world_frozen(self.arena))
        w0 = self.renderer.world_clock(self.arena, 10.0)
        self.assertEqual(self.renderer.world_clock(self.arena, 11.0), w0)     # idle loops stop
        bodies = []
        original = v.draw_body
        v.draw_body = lambda s, name, *a, **k: (bodies.append(name), original(s, name, *a, **k))
        self.addCleanup(lambda: setattr(v, 'draw_body', original))
        t = 11.0
        while self.arena.cinematics.active is not None:
            self.draw(t)
            self.frame(); t += S.STEP
        self.assertEqual([b for b in bodies if b in ('idle', 'walk_forward')], [])    # never a dim duplicate
        order = ['ultimate_activation', 'hammer_draw', 'hammer_swing', 'wrench_draw', 'wrench_tightening',
                 'construction_completion', 'stepping_backward']
        firsts = [bodies.index(name) for name in order]
        self.assertEqual(firsts, sorted(firsts))                                 # timeline order
        names = [c[0] for c in calls]
        for item in ('equipment/hammer', 'equipment/wrench', 'equipment/giant_speaker/assembly',
                     'equipment/giant_speaker/frame', 'equipment/giant_speaker/partial',
                     'equipment/giant_speaker/final_assembly', 'equipment/giant_speaker/complete',
                     'equipment/giant_speaker/bolts', 'vfx/hammer_impact', 'vfx/construction_sparks'):
            self.assertIn(item, names)
        self.assertEqual(names.count('vfx/hammer_impact') > 0, True)
        stages = [n.split('/')[-1] for n in names if n.startswith('equipment/giant_speaker/')
                  and n.split('/')[-1] in ('assembly', 'frame', 'partial', 'final_assembly', 'complete')]
        rank = {'assembly': 0, 'frame': 1, 'partial': 2, 'final_assembly': 3, 'complete': 4}
        self.assertEqual([rank[x] for x in stages], sorted(rank[x] for x in stages))     # it only grows
        self.assertEqual(self.renderer.world_clock(self.arena, t), w0)            # resumes without a jump
        self.assertEqual(self.renderer.world_clock(self.arena, t + .5), w0 + .5)
        calls.clear()
        chips, steps = 0, 0
        while self.a.ability == 'sonic' or steps < int(SONIC_SECONDS / S.STEP):   # hit-stop may pause it
            self.frame(); t += S.STEP; self.draw(t); steps += 1
            chips = max(chips, len(self.arena.fx.debris))
            self.assertLess(steps, 1200)
        self.frame(); self.draw(t + S.STEP)
        names = {c[0] for c in calls}
        for item in ('charge', 'fire', 'vibrate', 'disappear'):
            self.assertIn('equipment/giant_speaker/' + item, names)
        for item in ('speaker_charge', 'screen_distortion', 'sonic_impact', 'floor_dust'):
            self.assertIn('vfx/' + item, names)
        self.assertIn('sonic_blast_reaction', bodies)
        self.assertIn('ultimate_recovery', bodies)
        # The school stages (2026-11-27) have no destructible trim (renderer.scenery == ()), so the
        # blast spawns no stage chips there; any debris stays bounded.
        self.assertEqual(self.renderer.scenery, ())
        self.assertLessEqual(chips, 72)
        self.assertFalse([e for e in self.arena.ability_objects if isinstance(e, GiantSpeaker) and not e.expired])

    def test_wave_drawn_reach_never_exceeds_the_authoritative_front(self):
        self.setup_fight()
        self.renderer.set_characters((BEL, BEN))
        v = self.renderer.visuals['professor_bellows']
        self.start_ultimate()
        self.finish_construction()
        speaker = self.objects(GiantSpeaker)[0]
        for _ in range(int(PRESSURE_END / S.STEP) - 2):
            self.frame()
            choice = v.wave_choice(speaker)
            if choice is None:
                continue
            length = abs(speaker.front_x - speaker.emit_x)
            if length >= 24:
                image, _ = v.wave_image(choice[0], choice[1], length, speaker.direction < 0)
                self.assertLessEqual(image.get_width(), length + 1)

    def test_hud_slots_and_training_render(self):
        self.setup_fight()
        self.renderer.set_characters((BEL, BEN))
        self.b.x = S.WIDTH - 60
        self.place()
        self.draw()
        arena = TrainingArena(BEL)
        self.view.set_character(BEL)
        from game1 import flow as F
        flow = F.Flow(main_menu=True); flow.state = F.TRAINING
        self.view.draw(self.canvas, arena, flow, 1.0, 'keyboard')
        self.assertEqual(self.renderer.scenery, self.view.stage.trim)


if __name__ == '__main__':
    unittest.main()
