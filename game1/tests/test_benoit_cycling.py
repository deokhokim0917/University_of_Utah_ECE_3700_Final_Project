"""Cycling replaces only the basic skill; real collision, return and cleanup tests."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import unittest
from common import settings as S
from common.authority import LocalAuthority
from game1.actions import ActionControls as A
from game1.roster import ROSTER,SelectedArena
from game1.benoit import Benoit,STRIKE_PROFILES,STRIKE_WIDTHS,ORBITAL_SECONDS
from game1.benoit_cycling import PROFILES,MAX_DURATION
from game1.combat_rules import NORMAL_PROFILES

BEN=next(c for c in ROSTER if c.factory is Benoit)
OTHER=ROSTER[0]


class CyclingTests(unittest.TestCase):
    def setup_ride(self,start=350,target=650,owner=0):
        self.authority=LocalAuthority(round_timer=False);self.authority.start();self.authority.advance(3)  # skip the 3 s COUNTDOWN (restored 2026-11-28)
        self.arena=SelectedArena((BEN,OTHER) if owner==0 else (OTHER,BEN))
        self.arena.synchronize(self.authority.snapshot)
        self.owner=owner;self.caster=self.arena.fighters[owner];self.target=self.arena.fighters[1-owner]
        self.caster.x=start;self.target.x=target
        self.damage=[];self.sounds=[];self.trace=[]
        self.tick(A(skill=True))
        self.ride=self.caster.ride
        self.assertIsNotNone(self.ride)
        self.assertFalse(self.arena.bicycles)

    def tick(self,control=None,other=None):
        if self.arena.presentation_paused:
            self.arena.advance_presentation(S.STEP)
            return
        inputs=[A(),A()];inputs[self.owner]=control or A();inputs[1-self.owner]=other or A()
        self.arena.step(S.STEP,inputs,self.authority.snapshot)
        for event in self.arena.extra_hits:
            self.damage.append(event.hp2 if self.owner==0 else event.hp1)
        self.sounds.extend(self.arena.sounds)
        self.trace.append(self.caster.x)

    def finish(self,other=None):
        for _ in range(700):
            self.tick(other=other)
            if not self.caster.ability:break
        self.assertFalse(self.caster.ability)
        self.assertIsNone(self.caster.ride)
        self.assertFalse(self.arena.ability_objects)

    def test_three_passes_return_damage_and_skid_for_both_players(self):
        for owner in (0,1):
            for start,target in ((350,650),(930,630),(48,1232),(1232,48),(510,560)):
                with self.subTest(owner=owner,start=start,target=target):
                    self.setup_ride(start,target,owner)
                    origin=self.ride.origin
                    self.finish()
                    self.assertEqual(self.damage,[6,6,8])
                    self.assertAlmostEqual(self.caster.x,origin)
                    self.assertEqual(self.sounds.count('benoit_skid'),3)
                    self.assertGreater(self.caster.skill_cooldown,0)
                    self.assertLess(self.ride.end,MAX_DURATION)
                    self.assertTrue(all(48<=x<=S.WIDTH-48 for x in self.trace))
                    self.assertFalse(self.arena.cinematics.active)

    def test_guard_is_checked_on_every_pass(self):
        self.setup_ride()
        self.finish(A(S.DOWN))
        self.assertEqual(self.damage,[2,0,2])
        self.assertEqual(self.target.reaction,'')

    def test_moving_out_of_locked_route_can_dodge(self):
        self.setup_ride()
        self.target.x=1180
        self.finish()
        self.assertFalse(self.damage)
        self.assertAlmostEqual(self.caster.x,self.ride.origin)

    def test_rider_is_protected_until_ride_ends(self):
        self.setup_ride()
        for _ in range(700):
            if not self.caster.ability: break
            self.assertFalse(self.caster.hittable)
            self.assertFalse(self.caster.receive_hit(-1,profile=NORMAL_PROFILES['punch']))
            self.tick()
        self.assertFalse(self.caster.ability)
        self.assertTrue(self.caster.hittable)
        self.assertTrue(self.caster.receive_hit(-1,profile=NORMAL_PROFILES['punch']))

    def test_reset_cleans_ride_and_queued_effects(self):
        self.setup_ride();self.arena.clear_abilities()
        self.assertIsNone(self.caster.ride)
        self.assertFalse(self.arena.ability_objects)
        self.assertFalse(self.caster.ability)

    def test_no_repeat_skill_or_attack_during_ride(self):
        self.setup_ride();uid=self.caster.attack_id
        for _ in range(50):self.tick(A(skill=True,punch=True,special=True))
        self.assertEqual(self.caster.attack_id,uid)
        self.assertEqual(self.caster.attack,'')

    def test_special_ability_and_damage_budget_preserved(self):
        self.assertEqual(Benoit.special_spec.name,'orbital')
        self.assertEqual(Benoit.special_spec.events,((0,'orbital'),))
        self.assertEqual(Benoit.special_spec.duration,ORBITAL_SECONDS)
        self.assertEqual([p.damage for p in STRIKE_PROFILES],[9,11,16])
        self.assertEqual(STRIKE_WIDTHS,(92,80,240))
        self.assertEqual(sum(p.damage for p in PROFILES),20)
        self.assertEqual(sum(p.chip for p in PROFILES),4)
        self.assertEqual(Benoit.skill_spec.cooldown,5)
        self.assertEqual(Benoit.skill_spec.protected_until,Benoit.skill_spec.duration)

    def test_sprite_and_skid_assets_load(self):
        import pygame as pg
        from game1.benoit_cycling_visuals import CyclingVisuals
        from game1.audio import Audio
        pg.init();pg.display.set_mode((1280,720))
        visual=CyclingVisuals()
        self.assertEqual(len(visual.frames),16)
        self.setup_ride()
        surface=pg.Surface((1280,720))
        for frame in range(4):
            for d in (-1,1):
                for turning in (False,True):
                    self.ride.distance=frame*28;self.ride.direction=d;self.ride.turning=turning
                    visual.draw(surface,self.caster)
        pg.mixer.quit();audio=Audio(True)
        self.assertEqual(len(audio._last_variant['benoit_skid'][0]),3)
        for _ in range(4):audio.play('benoit_skid')
        self.assertIn('benoit_pedal_start',audio.sounds)
        audio.cleanup();pg.quit()


if __name__=='__main__':unittest.main()
