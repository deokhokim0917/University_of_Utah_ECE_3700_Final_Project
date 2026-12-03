"""Mechanics regressions; no renderer, Pygame, UART hardware or extra packages needed."""
import unittest
import json
import struct
import sys
from types import SimpleNamespace
from unittest.mock import patch
from dataclasses import replace
from pathlib import Path
from common import settings as S
from common.fighter import Fighter
from common.authority import LocalAuthority
from common.input_manager import Controls
from game1.benoit import *
from game1.combat import *
from game1.roster import ROSTER,SelectedArena

BENOIT=next(c for c in ROSTER if c.id=='professor_benoit')
BHUTTA=next(c for c in ROSTER if c.id=='professor_bhutta')
LEGACY_BICYCLE = ('Benoit skill redesigned as BICYCLE RUSH (BENOIT_CYCLING.md, 2026-11-26): the rolling '
                  'bicycle object is gone; the new ride is covered by test_benoit_cycling.py')

class AbilityTests(unittest.TestCase):
    def setUp(self):
        self.authority=LocalAuthority(round_timer=False)
        self.authority.start();self.authority.advance(3)
        self.arena=SelectedArena((BENOIT,BHUTTA))
        self.arena.synchronize(self.authority.snapshot)
        self.player,self.target=self.arena.fighters

    def tick(self,control=None,other=None,frames=1,apply=False):
        hits=[]
        for _ in range(frames):
            normal=self.arena.step(S.STEP,[control or ActionControls(),other or Controls()],self.authority.snapshot)
            batches=([normal] if any(normal) else [])+self.arena.extra_hits
            hits.extend(batches)
            if apply:deliver_events(self.authority,'keyboard',batches)
        return hits

    def special(self):
        self.player.special_gauge=100
        self.tick(ActionControls(special=True))
        self.assertEqual(len(self.arena.orbitals),1)
        return self.arena.orbitals[0]

    def test_roster_enabled_name_and_factory(self):
        self.assertTrue(BENOIT.enabled)
        self.assertEqual(BENOIT.name,'PROFESSOR BENOIT')          # roster naming update (2026-11-24)
        self.assertIsInstance(self.player,Benoit)

    @unittest.skip(LEGACY_BICYCLE)
    def test_bicycle_summons_behind_and_stays_on_floor(self):
        self.tick(ActionControls(skill=True))
        b=self.arena.bicycles[0]
        self.assertLess(b.x,self.player.x)
        self.assertEqual(b.body[1]+b.body[3],S.FLOOR)
        x=b.x
        self.tick(frames=20)
        self.assertEqual(b.x,x)
        self.tick(frames=40)
        self.assertGreater(b.x,x)
        self.assertEqual(b.body[1]+b.body[3],S.FLOOR)
        self.assertGreater(b.wheel_angle,0)

    @unittest.skip(LEGACY_BICYCLE)
    def test_left_facing_launch_and_spin(self):
        self.player.x=900;self.target.x=300
        self.tick(ActionControls(skill=True))
        b=self.arena.bicycles[0];origin=b.x
        self.assertGreater(origin,self.player.x)
        self.assertEqual(b.direction,-1)
        self.tick(frames=60)
        self.assertLess(b.x,origin);self.assertLess(b.wheel_angle,0)

    @unittest.skip(LEGACY_BICYCLE)
    def test_one_bicycle_hit_and_no_self_damage(self):
        self.target.x=630
        self.tick(ActionControls(skill=True))
        hits=self.tick(frames=400,apply=True)
        self.assertEqual(hits.count((0,SKILL_HIT)),1)
        self.assertEqual(self.authority.snapshot.hp1,100)
        self.assertEqual(self.authority.snapshot.hp2,80)
        self.assertEqual(self.player.special_gauge,20)
        self.assertFalse(self.arena.bicycles)

    @unittest.skip(LEGACY_BICYCLE)
    def test_jump_can_avoid_bicycle(self):
        self.tick(ActionControls(skill=True))
        b=self.arena.bicycles[0]
        b.age=.4;b.x=self.target.x
        self.target.y=330;self.target.vy=0
        self.assertFalse(self.tick())
        self.assertFalse(b.consumed)
        self.assertTrue(self.arena.bicycles)

    @unittest.skip(LEGACY_BICYCLE)
    def test_miss_expiry_and_no_gauge_reward(self):
        self.tick(ActionControls(skill=True))
        self.arena.bicycles[0].x=-170
        self.arena.bicycles[0].direction=-1
        self.tick(frames=100)
        self.assertFalse(self.arena.bicycles)
        self.assertEqual(self.player.special_gauge,0)

    def test_five_second_cooldown_and_no_hold_repeat(self):
        c=ActionControls(skill=True)
        self.tick(c)
        self.assertAlmostEqual(self.player.skill_cooldown,5)
        first=self.player.attack_id
        self.tick(c,frames=720)
        self.assertEqual(self.player.attack_id,first)
        self.assertEqual(self.player.skill_cooldown,0)
        self.tick()
        self.tick(c)
        self.assertEqual(self.player.attack_id,first+1)
        self.assertAlmostEqual(self.player.skill_cooldown,5)

    def test_cooldown_press_does_not_reset_it(self):
        self.tick(ActionControls(skill=True));self.tick(frames=130)
        remaining=self.player.skill_cooldown
        self.tick(ActionControls(skill=True))
        self.assertLess(self.player.skill_cooldown,remaining)
        self.assertEqual(self.player.attack_id,1)

    def test_block_chord_can_activate_after_holding_block(self):
        self.tick(ActionControls(S.BLOCK))
        self.assertTrue(self.player.blocking)
        self.tick(ActionControls(skill=True))
        self.assertEqual(self.player.ability,'bicycle')

    def test_restricted_activation(self):
        for state in ('stun','attack','airborne','dead'):
            self.setUp();f=self.player;f.special_gauge=100
            if state=='stun':f.stun=1
            if state=='attack':f.attack='punch'
            if state=='airborne':f.y=300
            if state=='dead':self.authority.snapshot=replace(self.authority.snapshot,hp1=0)
            self.tick(ActionControls(skill=True,special=True))
            self.assertFalse(self.arena.orbitals)
            self.assertFalse(self.arena.bicycles)
            self.assertEqual(f.special_gauge,100)

    def test_no_special_without_gauge(self):
        self.tick(ActionControls(special=True))
        self.assertFalse(self.arena.orbitals)
        self.assertEqual(self.player.special_gauge,0)

    def test_special_consumed_once_and_no_stacking(self):
        self.special()
        self.tick(ActionControls(special=True),frames=50)
        self.assertEqual(self.player.special_gauge,0)
        self.assertEqual(len(self.arena.orbitals),1)
        self.assertEqual(self.player.attack_id,1)

    def test_strikes_lock_current_position_and_can_all_be_dodged(self):
        # Task 14: Acquire -> Lock -> Warn -> Fire.  A locked x never changes; walking out of
        # every warning zone avoids all three strikes (no prediction, no tracking).
        self.player.x,self.target.x=100,250                                # room to keep walking right
        orbital=self.special()
        locks=[]
        for _ in range(int(ORBITAL_SECONDS/S.STEP)+5):
            hits=self.tick(other=Controls(S.RIGHT),apply=True)
            for st in orbital.strikes:
                if st.locked_x is not None and st.index>=len(locks):locks.append((st.locked_x,self.target.x))
            if not self.arena.orbitals:break
        self.assertEqual(len(locks),3)
        for locked,at_lock in locks:self.assertAlmostEqual(locked,at_lock,delta=S.SPEED*S.STEP+.01)
        self.assertEqual(len({round(l) for l,_ in locks}),3)              # each strike locks anew
        self.assertEqual(self.authority.snapshot.hp2,100)                 # all three dodged
        self.assertEqual([st.result for st in orbital.strikes],[None,None,None])
        self.assertEqual(orbital.fired_count,3)

    def test_exactly_three_strikes_one_hit_each_and_balanced_total(self):
        orbital=self.special()
        events=[]
        for _ in range(int(ORBITAL_SECONDS/S.STEP)+5):
            hits=self.tick(apply=True);events+=[e for e in hits if isinstance(e,DamageEvent)]
        self.assertEqual([e.hp2 for e in events],[9,11,16])
        self.assertEqual(ULTIMATE_DAMAGE,36)
        self.assertEqual(self.authority.snapshot.hp2,64)                  # never a one-shot KO
        self.assertEqual([st.result for st in orbital.strikes],['hit','hit','hit'])
        self.assertFalse(self.arena.orbitals)
        self.assertFalse(self.player.ability)

    def test_laser_visible_width_matches_collision(self):
        orbital=TripleOrbitalStrike(0,1,300)
        for st,width in zip(orbital.strikes,STRIKE_WIDTHS):
            st.locked_x=650
            self.assertEqual(st.body,(650-width/2,LASER_TOP,width,S.FLOOR-LASER_TOP))
            self.target.x=650+width/2+S.BODY_W/2+1
            self.assertFalse(overlaps(st.body,self.target.body))
            self.target.x-=2
            self.assertTrue(overlaps(st.body,self.target.body))
        self.assertGreater(STRIKE_WIDTHS[2],2*STRIKE_WIDTHS[1])                # the wide-area finisher

    def test_round_reset_and_ko_clean_everything(self):
        self.special();self.arena.bicycles.append(Bicycle(0,500,1,90))
        self.arena.synchronize(replace(self.authority.snapshot,state=S.ROUND_OVER))
        self.assertFalse(self.arena.orbitals);self.assertFalse(self.arena.bicycles)
        self.assertFalse(self.player.ability)
        self.authority.snapshot=replace(self.authority.snapshot,round_id=88)
        self.arena.synchronize(self.authority.snapshot)
        self.assertEqual(self.arena.fighters[0].special_gauge,0)
        self.assertEqual(self.arena.fighters[0].skill_cooldown,0)
        self.player=self.arena.fighters[0]
        self.special()
        self.authority.snapshot=replace(self.authority.snapshot,hp1=0,round_id=88)
        self.tick()
        self.assertFalse(self.arena.orbitals)

    def test_hit_cannot_interrupt_protected_special(self):
        self.special()
        self.assertFalse(self.player.receive_hit(-1,'skill'))
        self.tick()
        self.assertTrue(self.arena.orbitals)
        self.assertEqual(self.player.ability,'orbital')
        self.assertFalse(self.player.reaction)

    def test_punch_kick_reward_only_on_contact(self):
        for control,expected in ((ActionControls(punch=True),8),(ActionControls(kick=True),10)):   # combo gauge values
            self.setUp()
            self.tick(control);self.tick(frames=90)
            self.assertEqual(self.player.special_gauge,0)
            self.target.x=self.player.x+115
            self.tick(control);self.tick(frames=90)
            self.assertEqual(self.player.special_gauge,expected)

    def test_gauge_clamps_and_block_does_not_reward(self):
        self.player.special_gauge=97
        self.player.reward('punch')
        self.assertEqual(self.player.special_gauge,100)
        self.player.special_gauge=0
        self.player.reward('skill',blocked=True)
        self.assertEqual(self.player.special_gauge,0)

    @unittest.skip(LEGACY_BICYCLE)
    def test_bicycle_block_damage(self):
        self.target.x=620
        self.tick(ActionControls(skill=True))
        events=self.tick(other=Controls(S.BLOCK),frames=240,apply=True)
        self.assertIn((0,SKILL_BLOCKED),events)
        self.assertEqual(self.authority.snapshot.hp2,96)
        self.assertEqual(self.player.special_gauge,0)

    def test_laser_block_damage(self):
        # 2026-12-02 parry system: holding guard no longer reduces an ultimate to chip.
        self.special()
        self.tick(other=Controls(S.BLOCK),frames=int(ORBITAL_SECONDS/S.STEP)+5,apply=True)
        self.assertLess(self.authority.snapshot.hp2,100-sum(p.chip for p in STRIKE_PROFILES))

    def test_cpu_uses_both_abilities_and_respects_cooldown(self):
        arena=SelectedArena((BHUTTA,BENOIT));arena.synchronize(self.authority.snapshot)
        ai=AbilityCPU();cpu=arena.fighters[1]
        first=ai.decide(arena,self.authority.snapshot)
        self.assertTrue(first.skill)
        arena.step(S.STEP,[Controls(),first],self.authority.snapshot)
        self.assertEqual(cpu.ability,'bicycle')                       # BICYCLE RUSH started
        self.assertFalse(getattr(ai.decide(arena,self.authority.snapshot),'skill',False))
        cpu.cancel_ability();cpu.special_gauge=100
        command=ai.decide(arena,self.authority.snapshot)
        self.assertTrue(command.special)
        arena.step(S.STEP,[Controls(),command],self.authority.snapshot)
        self.assertEqual(len(arena.orbitals),1)

    def test_extra_damage_transport_preserves_timer(self):
        for code in (SKILL_HIT,LASER_HIT,SKILL_BLOCKED,LASER_BLOCKED):
            self.assertEqual(sum(S.DAMAGE[i] for i in hardware_packets(code)),DAMAGE[code])
            self.assertTrue(all(1<=i<=4 for i in hardware_packets(code)))
        class Wire:
            def __init__(self):self.sent=[]
            def hits(self,a,b):self.sent.append((a,b))
        wire=Wire();deliver_hits(wire,'fpga',SKILL_HIT,LASER_HIT)
        self.assertEqual(sum(S.DAMAGE[a] for a,b in wire.sent),20)
        self.assertEqual(sum(S.DAMAGE[b] for a,b in wire.sent),32)
        deliver_hits(self.authority,'keyboard',0,LASER_HIT)
        self.authority.advance(3600)
        self.assertEqual(self.authority.snapshot.seconds,0)
        self.assertEqual(self.authority.snapshot.state,S.FIGHT)

    def test_simultaneous_ability_hits_resolve_as_trade(self):
        self.authority.snapshot=replace(self.authority.snapshot,hp1=20,hp2=20)
        deliver_events(self.authority,'keyboard',[(0,SKILL_HIT),(SKILL_HIT,0)])
        self.assertEqual((self.authority.snapshot.hp1,self.authority.snapshot.hp2),(0,0))
        self.assertEqual(self.authority.snapshot.winner,0)

    def test_round_over_ignores_special_damage(self):
        self.authority.snapshot=replace(self.authority.snapshot,state=S.ROUND_OVER)
        before=self.authority.snapshot
        deliver_hits(self.authority,'keyboard',LASER_HIT,SKILL_HIT)
        self.assertEqual(self.authority.snapshot,before)

class InputLogicTests(unittest.TestCase):
    def setUp(self):
        from game1.ability_input import AbilityInput
        self.input=AbilityInput()
        self.pg=SimpleNamespace(KEYDOWN=1,KEYUP=2,WINDOWFOCUSLOST=3,K_j=106,K_k=107)

    def event(self,kind,key):return SimpleNamespace(type=kind,key=key)

    def test_skill_special_edges_and_repeats(self):
        with patch.dict(sys.modules,{'pygame':self.pg}):
            event=self.event(1,106)
            self.assertTrue(self.input.poll([event],Controls(),True).skill)
            self.assertFalse(self.input.poll([event],Controls(),True).skill)
            self.input.poll([self.event(2,106)],Controls(),True)
            self.assertTrue(self.input.poll([event],Controls(),True).skill)
            self.assertTrue(self.input.poll([self.event(1,107)],Controls(),True).special)
            self.assertFalse(self.input.poll([],Controls(),True).special)

    def test_fpga_chords_keep_other_characters_controls(self):
        # Four physical buttons (ability_input.py): the old BLOCK bit is now Action 3 = SKILL and
        # bit 7 is Action 4 = SPECIAL, each on its rising edge; PUNCH/KICK stay independent.
        from game1.ability_input import AbilityInput, PHYSICAL_SPECIAL
        with patch.dict(sys.modules,{'pygame':self.pg}):
            raw=Controls(S.BLOCK|S.PUNCH,punch=True)
            benoit=self.input.poll([],raw,True,'fpga')
            self.assertTrue(benoit.skill);self.assertTrue(benoit.punch)
            self.assertFalse(benoit.mask&S.BLOCK)                     # never read as guard
            self.assertFalse(self.input.poll([],raw,True,'fpga').skill)  # held: no repeat
            old=AbilityInput().poll([],raw,False,'fpga')
            self.assertTrue(old.punch);self.assertFalse(old.skill)
            special=AbilityInput().poll([],Controls(PHYSICAL_SPECIAL|S.KICK,kick=True),True,'fpga')
            self.assertTrue(special.special);self.assertTrue(special.kick)
            self.assertFalse(special.mask&PHYSICAL_SPECIAL)

    def test_transition_barrier_blocks_skill_until_neutral(self):
        from game1.app import Session
        session=Session(LocalAuthority(round_timer=False))
        session.flow.player=BENOIT;session.flow.cpu=BHUTTA
        session.start_fight();session.authority.advance(3)
        silent=SimpleNamespace(play=lambda name:None)
        for _ in range(30):session.simulate(S.STEP,S.STEP,ActionControls(skill=True),False,silent)
        self.assertFalse(session.arena.fighters[0].ability)
        session.simulate(S.STEP,S.STEP,ActionControls(),True,silent)
        session.simulate(S.STEP,S.STEP,ActionControls(skill=True),False,silent)
        self.assertEqual(session.arena.fighters[0].ability,'bicycle')

class AssetTests(unittest.TestCase):
    def test_atlas_dimensions_and_all_animation_cells(self):
        root=Path(__file__).resolve().parents[1]/'assets'/'benoit'
        data=json.loads((root/'animations.json').read_text())
        for filename,columns,rows in [('fighter.png',6,6),('effects.png',4,3)]:
            raw=(root/filename).read_bytes()
            self.assertEqual(raw[:8],b'\x89PNG\r\n\x1a\n')
            w,h=struct.unpack('>II',raw[16:24])
            self.assertEqual(w%columns,0);self.assertEqual(h%rows,0)
            self.assertEqual(raw[25],6)  # RGBA color type.
        covered=set(i for frames in data['animations'].values() for i in frames)
        self.assertEqual(covered,set(range(36)))

    def test_no_branding_in_game1_python(self):
        root=Path(__file__).resolve().parents[1]
        banned=('utah','ece 3700')
        for p in root.glob('*.py'):
            self.assertFalse(any(word in p.read_text(encoding='utf-8').lower() for word in banned),p.name)

if __name__=='__main__':unittest.main()
