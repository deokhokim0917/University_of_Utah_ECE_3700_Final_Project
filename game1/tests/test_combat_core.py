"""Shared state, protection, physics, aiming and extension regressions; no Pygame needed."""
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch
from common import settings as S
from common.authority import LocalAuthority
from common.fighter import Fighter
from common.input_manager import Controls,EdgeCounters
from game1.actions import ActionControls
from game1.ability_input import AbilityInput
from game1.benoit import Benoit,Bicycle,TripleOrbitalStrike,BENOIT_LASER_TOTAL_SECONDS,STRIKE_TIMES
from game1.bhutta import Bhutta,CodeWord,CloneManager
from game1.professor import ProfessorFighter
from game1.combat_rules import *
from game1.combat import *
from game1.effects import ProjectileEffect
from game1.roster import ROSTER,SelectedArena

BEN=next(c for c in ROSTER if c.factory is Benoit)
BHU=next(c for c in ROSTER if c.factory is Bhutta)

class Harness(unittest.TestCase):
    def setup_arena(self,pair=(BEN,BHU)):
        self.auth=LocalAuthority(round_timer=False);self.auth.start();self.auth.advance(3)
        self.arena=SelectedArena(pair);self.arena.synchronize(self.auth.snapshot)
        self.a,self.b=self.arena.fighters

    def tick(self,left=None,right=None,n=1):
        events=[]
        for _ in range(n):
            normal=self.arena.step(S.STEP,[left or ActionControls(),right or ActionControls()],self.auth.snapshot)
            batch=[normal]+self.arena.extra_hits[:]
            events.extend(e for e in batch if any(e))
            deliver_events(self.auth,'keyboard',batch)
        return events

class ReactionTests(Harness):
    def test_normal_punch_and_kick_hit_and_recover_upright(self):
        for factory in (Bhutta,Benoit):
            for kind,damage in (('punch',8),('kick',12)):
                with self.subTest(factory=factory,kind=kind):
                    f=factory(600,1);enemy=Benoit(900,-1)
                    self.assertTrue(f.receive_hit(-1,kind))
                    self.assertEqual(f.state,CombatState.HIT_REACTION)
                    seen=set()
                    for _ in range(40):
                        seen.add(f.reaction)
                        f.update(S.STEP,ActionControls(),enemy)
                        self.assertEqual(f.y,S.FLOOR)
                    self.assertEqual(seen,{'hit',''})
                    self.assertTrue(f.hittable)
                    self.assertLess(600-f.x,20)
                    self.assertFalse(f.receive_hit(1,kind) is False)

    def test_existing_normal_damage_and_one_contact(self):
        # Bhutta's (and, since Task 14, Benoit's) PUNCH opens the three-hit combo with a lighter
        # left punch (6) and KICK is an ordinary standing kick (10).
        expected={BEN:(6,10),BHU:(6,10)}
        for pair in ((BEN,BHU),(BHU,BEN)):
            for command,damage in zip((ActionControls(punch=True),ActionControls(kick=True)),expected[pair[0]]):
                self.setup_arena(pair);self.b.x=self.a.x+100
                events=self.tick(command)+self.tick(n=70)
                self.assertEqual(len(events),1)
                self.assertEqual(self.auth.snapshot.hp2,100-damage)
                self.assertEqual(self.b.y,S.FLOOR)
                self.assertFalse(self.b.reaction)

    def test_normal_hit_cancels_normal_attack_and_vulnerable_skill(self):
        for factory in (Benoit,Bhutta):
            f=factory(600,1);enemy=Bhutta(900,-1)
            f.update(S.STEP,ActionControls(skill=True),enemy)
            self.assertTrue(f.ability)
            if f.protected_casting:
                # SYNTAX ERROR is protected while typing, and Benoit's BICYCLE RUSH (2026-11-26) for
                # the whole ride; only the time after the protection is open to a normal hit.
                self.assertFalse(f.receive_hit(-1,'punch'))
                f.ability_age=f.skill_spec.protected_until
            self.assertTrue(f.receive_hit(-1,'punch'))
            self.assertFalse(f.ability);self.assertFalse(f.spawn_requests)
            self.assertEqual(f.reaction,'hit')
            for _ in range(30):f.update(S.STEP,ActionControls(),enemy)
            f.update(S.STEP,ActionControls(punch=True),enemy)
            self.assertTrue(f.attack)
            f.receive_hit(-1,'kick')
            self.assertFalse(f.attack)

    def test_every_existing_skill_uses_full_recovery_and_control_lock(self):
        for factory in (Bhutta,Benoit):
            for kind in ('skill','code','special'):
                f=factory(600,1);enemy=Bhutta(1000,-1)
                f.special_gauge=100
                self.assertTrue(f.receive_hit(-1,kind))
                seen=set();start=f.x
                for _ in range(240):
                    seen.add(f.state)
                    if not f.reaction:break
                    f.update(S.STEP,ActionControls(S.RIGHT,jump=True,punch=True,kick=True,skill=True,special=True),enemy)
                    self.assertFalse(f.attack or f.ability)
                    self.assertEqual(f.moving,0)
                self.assertTrue({CombatState.KNOCKBACK,CombatState.KNOCKDOWN,CombatState.RECOVERY}<=seen)
                self.assertFalse(f.reaction);self.assertEqual(f.y,S.FLOOR)
                self.assertLess(f.x,start)
                f.update(S.STEP,ActionControls(S.RIGHT),enemy)
                self.assertGreater(f.x,start-150)

    def test_repeated_hit_cannot_restart_down_or_getup(self):
        f=Bhutta(600,1);enemy=Benoit(900,-1)
        f.receive_hit(-1,'skill')
        states=set()
        for _ in range(200):
            if not f.reaction:break
            states.add(f.reaction)
            old_age=f.reaction_age
            self.assertFalse(f.receive_hit(1,'special'))
            self.assertEqual(f.reaction_age,old_age)
            f.update(S.STEP,ActionControls(),enemy)
        self.assertEqual(states,{'fall','down','getup'})
        self.assertFalse(f.reaction)

    def test_normal_hit_in_air_preserves_landing_without_knockdown(self):
        f=Bhutta(600,1);enemy=Benoit(900,-1)
        f.update(S.STEP,ActionControls(jump=True),enemy)
        f.receive_hit(-1,'punch')
        for _ in range(150):
            f.update(S.STEP,ActionControls(),enemy)
            self.assertNotIn(f.reaction,('fall','down','getup'))
        self.assertEqual(f.y,S.FLOOR)

class PhysicsTests(unittest.TestCase):
    def height(self,cls):
        f=cls(500,1);enemy=Fighter(950,-1)
        f.update(S.STEP,Controls(jump=True),enemy);peak=f.y
        for _ in range(200):
            f.update(S.STEP,Controls(),enemy);peak=min(peak,f.y)
        return S.FLOOR-peak

    def test_jump_apex_increased_ten_to_fifteen_percent_for_both(self):
        old=self.height(Fighter)
        for cls in (Bhutta,Benoit,ProfessorFighter):
            ratio=self.height(cls)/old
            self.assertGreaterEqual(ratio,1.10);self.assertLessEqual(ratio,1.15)
        self.assertAlmostEqual(self.height(Bhutta),self.height(Benoit))

    def test_no_double_jump_or_horizontal_change(self):
        for cls in (Bhutta,Benoit):
            a=cls(500,1);b=cls(500,1);enemy=Fighter(950,-1)
            a.update(S.STEP,Controls(S.RIGHT,jump=True),enemy)
            b.update(S.STEP,Controls(S.RIGHT,jump=True),enemy)
            for i in range(50):
                a.update(S.STEP,Controls(S.RIGHT,jump=i%3==0),enemy)
                b.update(S.STEP,Controls(S.RIGHT),enemy)
                self.assertAlmostEqual(a.y,b.y);self.assertAlmostEqual(a.x,b.x)
            self.assertAlmostEqual(a.x,500+51*S.SPEED*S.STEP)
            for _ in range(600):a.update(S.STEP,Controls(S.RIGHT),enemy)
            self.assertEqual(a.x,S.WIDTH-48)

class CastingTests(Harness):
    def test_special_immediately_protected_and_ignores_direct_hit(self):
        for pair in ((BEN,BHU),(BHU,BEN)):
            self.setup_arena(pair);self.a.special_gauge=100
            self.tick(ActionControls(special=True))
            gauge=self.a.special_gauge;ability=self.a.ability
            self.assertTrue(self.a.protected_casting);self.assertFalse(self.a.hittable)
            for kind in ('punch','kick','skill','code','special'):
                self.assertFalse(self.a.receive_hit(-1,kind))
                self.assertFalse(self.a.reaction)
            self.assertEqual(self.a.ability,ability)
            self.assertEqual(self.a.special_gauge,gauge)

    def test_all_collision_damage_routes_respect_protection(self):
        for pair in ((BEN,BHU),(BHU,BEN)):
            self.setup_arena(pair);self.a.special_gauge=100
            self.tick(ActionControls(special=True))
            self.b.x=self.a.x+100
            self.b.attack='punch';self.b.age=.10;self.b.struck=False
            self.arena.words=[CodeWord(1,self.a.x+20,self.a.y-100,-1,(1,'test',1),'C++')]
            self.arena.bicycles=[Bicycle(1,self.a.x+20,-1,50,age=.5)]
            self.arena.add_effect(ProjectileEffect(1,('generic',1),self.a.x,self.a.y-100,-1,SKILL_PROFILE,speed=0))
            self.tick(n=5)
            self.assertEqual(self.auth.snapshot.hp1,100)
            self.assertFalse(self.a.reaction)
            self.assertTrue(self.a.protected_casting)
            # Direct damage entry must not bypass the collision filter either.
            self.assertFalse(self.arena.damage_fighter(1,self.a,'special',LASER_HIT,self.a.x,-1))
            self.assertFalse(self.arena.extra_hits)

    def test_invincible_fighter_ignores_laser_and_clone_hits(self):
        self.setup_arena((BHU,BEN));self.a.special_gauge=100
        self.tick(ActionControls(special=True))
        self.b.special_gauge=100
        self.b.begin_ability(self.b.special_spec,self.a)
        self.b.spawn_requests.clear();self.b.ability_age=STRIKE_TIMES[0][1]
        orbital=TripleOrbitalStrike(1,self.b.attack_id,self.b.x,age=STRIKE_TIMES[0][1]-.01)
        orbital.strikes[0].locked_x=self.a.x                       # beam fires right on protected Bhutta
        self.arena.orbitals=[orbital]
        self.tick(n=4)
        self.assertTrue(orbital.strikes[0].fired)
        self.assertEqual(self.auth.snapshot.hp1,100)
        self.assertTrue(self.a.protected_casting)
        for kind,code in (('punch',CLONE_PUNCH),('kick',CLONE_KICK),('code',CLONE_CODE)):
            self.assertFalse(self.arena.damage_fighter(1,self.a,kind,code,self.a.x,-1,True))

    def test_cast_locks_only_caster_including_body_push(self):
        for pair in ((BEN,BHU),(BHU,BEN)):
            self.setup_arena(pair);self.a.special_gauge=100
            self.tick(ActionControls(special=True));x,y=self.a.x,self.a.y
            original=self.b.x
            self.tick(ActionControls(S.LEFT,jump=True,punch=True,kick=True,skill=True,special=True),ActionControls(S.LEFT),n=10)
            self.assertLess(self.b.x,original)
            self.assertEqual((self.a.x,self.a.y),(x,y));self.assertFalse(self.a.attack)
            self.b.x=x+35
            self.tick(ActionControls(S.RIGHT,jump=True),ActionControls(punch=True))
            self.assertEqual((self.a.x,self.a.y),(x,y))
            self.assertIn(self.b.attack,('punch','lpunch'))      # Bhutta's PUNCH = left punch
            self.assertTrue(self.a.protected_casting)

    def test_opponent_cpu_is_not_automatically_idled_by_casting_protection(self):
        for pair in ((BEN,BHU),(BHU,BEN)):
            self.setup_arena(pair);self.a.special_gauge=100;self.b.skill_cooldown=5
            self.tick(ActionControls(special=True))
            command=AbilityCPU().decide(self.arena,self.auth.snapshot)
            self.assertTrue(command.mask&S.LEFT)
            before=self.b.x
            self.tick(right=command)
            self.assertLess(self.b.x,before)
            self.assertTrue(self.a.protected_casting)

    def test_full_benoit_sequence_protected_then_vulnerable(self):
        self.setup_arena();self.a.special_gauge=100
        self.tick(ActionControls(special=True))
        phases=set()
        for _ in range(round(BENOIT_LASER_TOTAL_SECONDS/S.STEP)-1):
            phases.add(self.a.state)
            self.assertTrue(self.a.protected_casting)
            self.assertFalse(self.a.receive_hit(-1,'skill'))
            self.tick()
        self.assertTrue(self.a.protected_casting)
        self.tick()
        self.assertFalse(self.a.ability);self.assertFalse(self.a.protected_casting)
        self.assertTrue(self.a.hittable)
        self.assertEqual(phases,{CombatState.PROTECTED_CASTING,CombatState.SPECIAL_EXECUTION})
        self.assertTrue(self.a.receive_hit(-1,'punch'))
        self.assertEqual(self.a.reaction,'hit')
        self.assertFalse(self.arena.orbitals)

    def test_bhutta_protection_ends_at_transformation_not_clone_expiry(self):
        self.setup_arena((BHU,BEN));self.a.special_gauge=100
        self.tick(ActionControls(special=True))
        self.tick(n=round(self.a.special_spec.duration/S.STEP)-1)
        self.assertTrue(self.a.protected_casting)
        self.tick()
        self.assertFalse(self.a.protected_casting);self.assertFalse(self.a.ability)
        manager=self.arena.clone_managers[0]
        self.assertEqual(len(manager.clones),4)
        self.assertTrue(manager.active)
        self.assertTrue(self.a.receive_hit(-1,'punch'))
        self.assertEqual(self.a.reaction,'hit')
        self.assertIs(self.arena.clone_managers[0],manager)        # independent of the original

    def test_repeated_special_edges_cannot_restart_cast(self):
        for pair in ((BEN,BHU),(BHU,BEN)):
            self.setup_arena(pair);self.a.special_gauge=100
            self.tick(ActionControls(special=True))
            self.a.special_gauge=100
            for _ in range(20):self.tick();self.tick(ActionControls(special=True))
            self.assertEqual(self.a.attack_id,1)
            self.assertEqual(self.a.special_gauge,100)
            self.assertAlmostEqual(self.a.ability_age,40*S.STEP)

    def test_cancel_ko_round_and_reset_clear_protection(self):
        for pair in ((BEN,BHU),(BHU,BEN)):
            for reason in ('cancel','ko','round','reset'):
                self.setup_arena(pair);self.a.special_gauge=100
                self.tick(ActionControls(special=True))
                if reason=='cancel':self.a.cancel_ability()
                elif reason=='ko':self.auth.snapshot=replace(self.auth.snapshot,hp1=0)
                elif reason=='round':self.auth.snapshot=replace(self.auth.snapshot,state=S.ROUND_OVER)
                else:self.auth.snapshot=replace(self.auth.snapshot,round_id=99)
                self.tick()
                self.assertFalse(self.arena.fighters[0].protected_casting)
                self.assertFalse(self.arena.fighters[0].ability)
                self.assertFalse(self.arena.orbitals)

class AutoLockTests(Harness):
    """Task 14: Triple Orbital Strike has NO manual aiming; strikes lock the current position."""
    def start(self):
        self.setup_arena();self.a.special_gauge=100
        self.tick(ActionControls(special=True))
        return self.arena.orbitals[0]

    def test_joystick_never_aims_and_caster_stays_anchored(self):
        orbital=self.start();x=self.a.x
        self.tick(ActionControls(S.LEFT),n=30)
        self.assertEqual(self.a.x,x)
        self.assertEqual(orbital.strikes[0].locked_x,None)
        self.tick(ActionControls(S.RIGHT),n=40)
        self.assertEqual(orbital.strikes[0].locked_x,self.b.x)            # the opponent, not an aim
        self.assertEqual(self.a.x,x)

    def test_hardware_chord_still_activates_the_ultimate(self):
        self.setup_arena();self.a.special_gauge=100
        counters=EdgeCounters();counters.feed([0]*6)
        counters.feed([0,0,1,0,0,0])
        from game1.ability_input import PHYSICAL_SPECIAL               # Action 4 = SPECIAL (bit 7)
        raw=counters.consume([PHYSICAL_SPECIAL|S.LEFT,0])[0]
        pg=SimpleNamespace(KEYDOWN=1,KEYUP=2,WINDOWFOCUSLOST=3,K_j=106,K_k=107)
        with patch.dict('sys.modules',{'pygame':pg}):
            mapped=AbilityInput().poll([],raw,True,'fpga')
        self.assertTrue(mapped.special)
        self.tick(mapped)
        self.assertEqual(self.a.ability,'orbital')
        self.assertEqual(len(self.arena.orbitals),1)
        self.tick(ActionControls(S.BLOCK|S.LEFT),n=20)
        self.assertEqual(self.a.x,self.a.ability_origin)

    def test_cpu_caster_does_not_move(self):
        self.setup_arena((BHU,BEN));self.b.special_gauge=100
        self.tick(right=ActionControls(special=True))
        cpu=AbilityCPU();x=self.b.x
        for _ in range(60):self.tick(right=cpu.decide(self.arena,self.auth.snapshot))
        self.assertEqual(self.b.x,x)
        self.assertIsNotNone(self.arena.orbitals[0].strikes[0].locked_x)


class ExtensionTests(Harness):
    def probe(self,protected=.25):
        class Probe(ProfessorFighter):
            # Test fixture only: not a new roster character or shipped character implementation.
            character_id='test_probe'
            special_spec=AbilitySpec('probe',.6,category='special',gauge_cost=100,
                protected_until=protected,execution_start=.3,events=((.3,'probe_shot'),),anchor_body=True)
            def spawn_effect(self,arena,owner,event,uid,x,direction):
                arena.add_effect(ProjectileEffect(owner,(owner,'probe',uid),x+direction*40,self.y-100,
                    direction,AttackProfile(18,2,Reaction.HIT,hit_seconds=.12,gauge_gain=7)))
        return Probe

    def test_future_fixture_uses_cast_profile_hit_transport_and_recovery_without_core_changes(self):
        probe=self.probe()
        character=replace(BEN,id='test_probe',factory=probe)
        self.setup_arena((character,BHU));self.a.special_gauge=100;self.b.x=self.a.x+180
        self.tick(ActionControls(special=True));self.assertTrue(self.a.protected_casting)
        self.tick(n=31);self.assertFalse(self.a.protected_casting)
        events=self.tick(n=60)
        self.assertTrue(any(isinstance(e,DamageEvent) for e in events))
        self.assertEqual(self.auth.snapshot.hp2,82)
        self.assertEqual(self.b.y,S.FLOOR);self.assertFalse(self.b.reaction)
        self.assertEqual(self.a.special_gauge,7)
        self.assertFalse(self.a.ability);self.assertFalse(self.a.protected_casting)
        self.assertFalse(self.arena.ability_objects)
        self.assertEqual({c.id for c in ROSTER},{'professor_bhutta','professor_benoit','professor_habtamu','professor_bellows','professor_fatemeh','deokho_kim','junho'})

    def test_future_normal_attack_timing_range_damage_and_pose_are_configurable(self):
        probe=self.probe()
        probe.normal_attacks={**NORMAL_ATTACKS,'punch':NormalAttackSpec(.20,.15,.25,160,
            AttackProfile(18,4,Reaction.HIT,hit_seconds=.12,gauge_gain=8),(3,4,5))}
        character=replace(BEN,id='test_probe',factory=probe)
        self.setup_arena((character,BHU));self.b.x=self.a.x+170
        self.tick(ActionControls(punch=True))
        self.assertEqual(self.a.hitbox[2],160)
        self.assertEqual(self.a.normal_attack_frame(),3)
        self.tick(n=22);self.assertEqual(self.auth.snapshot.hp2,100)
        self.tick(n=4)
        self.assertEqual(self.auth.snapshot.hp2,82)
        self.assertEqual(self.a.normal_attack_frame(),4)
        self.assertEqual(self.a.special_gauge,8)
        self.tick(n=40)
        self.assertEqual(self.auth.snapshot.hp2,82)
        self.assertEqual(S.ATTACKS['punch'][3],80)

    def test_custom_profile_can_request_no_reaction_push_or_knockdown(self):
        for reaction,expected in ((Reaction.NONE,''),(Reaction.HIT,'hit'),(Reaction.KNOCKBACK,'hit'),(Reaction.KNOCKDOWN,'fall')):
            self.setup_arena();profile=AttackProfile(6,2,reaction,push_speed=180)
            self.assertTrue(self.arena.strike(0,self.b.body,profile,self.b.x-1,1,('custom',1)))
            deliver_events(self.auth,'keyboard',self.arena.extra_hits)
            self.assertEqual(self.auth.snapshot.hp2,94)
            self.assertEqual(self.b.reaction,expected)

    def test_generic_strike_id_can_never_damage_twice(self):
        self.setup_arena();profile=AttackProfile(6,reaction=Reaction.NONE)
        for _ in range(10):self.arena.strike(0,self.b.body,profile,self.b.x-1,1,('same',1))
        self.assertEqual(len(self.arena.extra_hits),1)
        deliver_events(self.auth,'keyboard',self.arena.extra_hits)
        self.assertEqual(self.auth.snapshot.hp2,94)

    def test_unprotected_tail_can_be_interrupted_and_clears_pending_cast(self):
        cls=self.probe();f=cls(600,1);other=Bhutta(900,-1);f.special_gauge=100
        f.update(S.STEP,ActionControls(special=True),other)
        for _ in range(31):f.update(S.STEP,ActionControls(),other)
        self.assertFalse(f.protected_casting);self.assertTrue(f.ability)
        self.assertTrue(f.receive_hit(-1,'punch'))
        self.assertFalse(f.ability);self.assertFalse(f.spawn_requests)

    def test_custom_damage_uses_legacy_wire_packets(self):
        class Wire:
            def __init__(self):self.sent=[]
            def hits(self,a,b):self.sent.append((a,b))
        wire=Wire();deliver_events(wire,'fpga',[DamageEvent(18,6),(1,0)])
        self.assertEqual(sum(S.DAMAGE[a] for a,b in wire.sent),26)
        self.assertEqual(sum(S.DAMAGE[b] for a,b in wire.sent),6)
        self.assertTrue(all(0<=a<=4 and 0<=b<=4 for a,b in wire.sent))

    def test_config_rejects_permanent_protection_or_out_of_range_events(self):
        for args in ({'duration':1,'protected_until':2},{'duration':0},{'duration':float('inf')},{'duration':1,'protected_until':float('nan')},{'duration':1,'events':((2,'late'),)}):
            with self.assertRaises(ValueError):AbilitySpec('invalid',**args)

class LifecycleTests(Harness):
    def test_registered_effects_clear_on_cast_end_round_and_death(self):
        for reason in ('cast','round','death'):
            self.setup_arena();self.a.special_gauge=100
            self.tick(ActionControls(special=True))
            effect=ProjectileEffect(0,('life',1),600,450,1,SKILL_PROFILE,speed=0,
                                    requires_cast_id=self.a.attack_id)
            self.arena.add_effect(effect)
            if reason=='cast':self.a.cancel_ability()
            elif reason=='round':self.auth.snapshot=replace(self.auth.snapshot,state=S.ROUND_OVER)
            else:self.auth.snapshot=replace(self.auth.snapshot,hp1=0)
            self.tick();self.assertFalse(self.arena.ability_objects)

    def test_generic_projectile_misses_expire(self):
        self.setup_arena()
        effect=ProjectileEffect(0,('miss',1),200,200,-1,SKILL_PROFILE,lifetime=.2)
        self.arena.add_effect(effect)
        self.tick(n=30)
        self.assertFalse(self.arena.ability_objects)
        self.assertEqual(self.auth.snapshot.hp2,100)

    def test_complete_cast_consumes_attack_edges_in_last_frame(self):
        for pair in ((BEN,BHU),(BHU,BEN)):
            self.setup_arena(pair);self.a.special_gauge=100
            self.tick(ActionControls(special=True))
            self.a.ability_age=self.a.ability_spec.duration-S.STEP/2
            self.tick(ActionControls(S.RIGHT,jump=True,punch=True,skill=True))
            self.assertFalse(self.a.ability or self.a.attack)
            self.assertEqual(self.a.y,S.FLOOR)
            x=self.a.x
            self.tick(ActionControls(S.RIGHT))
            self.assertGreater(self.a.x,x)

if __name__=='__main__':unittest.main()
