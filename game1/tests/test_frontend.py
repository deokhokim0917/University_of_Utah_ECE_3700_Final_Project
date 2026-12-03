"""Run from project root: python -m unittest discover -s game1/tests -v."""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import random
import unittest
from dataclasses import replace
try:
    import pygame as pg
except ImportError:
    pg = None
from common.authority import LocalAuthority
from common.input_manager import Controls
from common.protocol import Snapshot
from common import settings as S
from game1 import flow as F
from game1.app import Session
from game1.menu_input import MenuInput, CONFIRM, BACK, MENU_RIGHT, MENU_DOWN
from game1.roster import ROSTER

class SilentAudio:
    def play(self, name): pass

class FlowTests(unittest.TestCase):
    def setUp(self): self.flow = F.Flow(rng=random.Random(1))
    def lock(self):
        self.assertEqual(self.flow.update(.01,{CONFIRM},True),'confirm')
        self.assertEqual(self.flow.update(.7,set(),True),'vs')

    def test_start_navigation_disabled_and_back(self):
        f = self.flow
        self.assertEqual(f.state,F.CHARACTER_SELECT)
        f.update(.01,{MENU_RIGHT})
        self.assertEqual(f.highlighted.id,'professor_benoit')
        f.update(.01,{MENU_RIGHT})
        self.assertEqual(f.highlighted.id,'professor_habtamu')
        # Placed directly below the third card: index 6 in the four-column grid (flow.GRID_COLUMNS,
        # 2026-11-24), independent of the roster's length.
        f.roster=list(f.roster[:6])+[replace(ROSTER[0],id='locked_test',enabled=False)]+list(f.roster[6:])
        f.update(.01,{MENU_DOWN})
        self.assertEqual(f.highlighted.id,'locked_test')
        self.assertEqual(f.update(.01,{CONFIRM}),'disabled')
        self.assertIsNone(f.player)
        f.update(.01,{BACK})
        self.assertTrue(f.exit_prompt)
        f.update(.01,{BACK})
        self.assertFalse(f.exit_prompt)

    def test_cpu_enabled_and_no_mirror(self):
        for i in (0,1):
            self.flow.index = i
            self.flow.update(.01,{CONFIRM})
            self.assertTrue(self.flow.cpu.enabled)
            self.assertNotEqual(self.flow.cpu,self.flow.player)
            self.flow.to_selection()

    def test_mirror_allowed_and_single_character(self):
        f = F.Flow(allow_mirrors=True)
        f.player = ROSTER[0]
        self.assertIn(f.player,f.opponents)
        f = F.Flow(characters=[ROSTER[0]])
        f.update(.01,{CONFIRM})
        self.assertEqual(f.player,f.cpu)

    def test_cancel_cpu_animation(self):
        self.flow.update(.01,{CONFIRM})
        self.flow.update(.1,{BACK})
        self.assertIsNone(self.flow.lock_ms)
        self.assertIsNone(self.flow.cpu)

    def test_held_confirm_cannot_skip(self):
        self.lock()
        for _ in range(12): self.flow.update(.1,{CONFIRM},True)
        self.assertEqual(self.flow.state,F.VS_INTRO)
        self.flow.update(.01,set(),False)
        self.assertEqual(self.flow.update(.01,{CONFIRM},True),'fight')

    def test_min_skip_and_automatic_finish(self):
        self.lock()
        self.flow.update(.1,set(),False)
        self.assertIsNone(self.flow.update(.1,{CONFIRM},True))
        self.assertEqual(self.flow.update(2.3,set(),True),'fight')

    def test_rematch_and_back(self):
        self.lock()
        self.flow.state = F.MATCH_OVER
        pair = (self.flow.player,self.flow.cpu)
        self.assertEqual(self.flow.update(.1,{CONFIRM}),'vs')
        self.assertEqual((self.flow.player,self.flow.cpu),pair)
        self.assertEqual(self.flow.update(.1,{BACK}),'selection')

@unittest.skipUnless(pg, 'Pygame is required for keyboard event tests')
class InputTests(unittest.TestCase):
    def event(self,kind,key): return pg.event.Event(kind,key=key)
    def test_keyboard_repeats_and_barrier(self):
        m = MenuInput(); m.poll([])
        down = self.event(pg.KEYDOWN,pg.K_d)
        up = self.event(pg.KEYUP,pg.K_d)
        self.assertEqual(m.poll([down]),{MENU_RIGHT})
        self.assertFalse(m.poll([down]))
        m.barrier()
        self.assertFalse(m.poll([down]))
        m.poll([up])
        self.assertEqual(m.poll([down]),{MENU_RIGHT})

    def test_fpga_held_buttons_and_release(self):
        m = MenuInput()
        self.assertFalse(m.poll([],S.PUNCH))
        m.poll([],0)
        self.assertEqual(m.poll([],S.PUNCH),{CONFIRM})
        self.assertFalse(m.poll([],S.PUNCH))
        m.barrier()
        self.assertFalse(m.poll([],S.PUNCH))
        m.poll([],0)
        self.assertEqual(m.poll([],S.RIGHT),{MENU_RIGHT})

    def test_focus_lost_requires_release(self):
        m = MenuInput(); m.poll([])
        m.poll([self.event(pg.KEYDOWN,pg.K_f)])
        m.poll([pg.event.Event(pg.WINDOWFOCUSLOST)],S.PUNCH)
        self.assertFalse(m.armed)
        m.poll([],0)
        self.assertTrue(m.armed)

class SessionTests(unittest.TestCase):
    def start(self):
        session = Session(LocalAuthority(round_timer=False))
        session.flow.index = 1
        session.flow.update(.01,{CONFIRM})
        session.start_fight()
        return session

    def test_selected_factories_and_held_attack_is_blocked(self):
        s = self.start()
        self.assertEqual(s.arena.characters[0].id,'professor_benoit')
        s.authority.advance(3)
        for _ in range(20): s.simulate(S.STEP,S.STEP,Controls(S.PUNCH,punch=True),False,SilentAudio())
        self.assertFalse(s.arena.fighters[0].attack)
        s.simulate(S.STEP,S.STEP,Controls(),True,SilentAudio())
        s.simulate(S.STEP,S.STEP,Controls(S.PUNCH,punch=True),False,SilentAudio())
        self.assertEqual(s.arena.fighters[0].attack,'lpunch')       # Benoit's combo opener (Task 14)

    def test_ai_still_hits_and_timer_untimed(self):
        s = self.start(); s.authority.advance(3)
        for _ in range(120*12): s.simulate(S.STEP,S.STEP,Controls(),True,SilentAudio())
        self.assertLess(s.authority.snapshot.hp1,100)
        self.assertEqual(s.authority.snapshot.seconds,0)

    def test_match_reset_clears_all(self):
        s = self.start(); s.authority.advance(3)
        s.authority.hits(2,1)
        s.arena.fighters[0].x = 700
        s.arena.effects.append((1,2,False,.2))
        s.pending = Controls(S.PUNCH,punch=True)
        old = s.arena
        s.selection()
        self.assertIsNone(s.arena)
        self.assertFalse(any((s.pending.mask,s.pending.jump,s.pending.punch,s.pending.kick,s.pending.skill,s.pending.special)))
        self.assertEqual((s.authority.snapshot.hp1,s.authority.snapshot.wins1),(100,0))
        s.flow.update(.01,{CONFIRM}); s.start_fight()
        self.assertIsNot(s.arena,old)
        self.assertEqual(s.arena.fighters[0].x,360)
        self.assertFalse(s.arena.effects)

    def test_round_and_match_states_and_board_reset(self):
        s = self.start(); s.authority.advance(3); s.synchronize()
        s.authority.snapshot = replace(s.authority.snapshot,state=S.ROUND_OVER)
        s.synchronize(); self.assertEqual(s.flow.state,F.ROUND_OVER)
        s.authority.snapshot = replace(s.authority.snapshot,state=S.GAME_OVER)
        s.synchronize(); self.assertEqual(s.flow.state,F.MATCH_OVER)
        s.authority.reset(); s.synchronize()
        self.assertEqual(s.flow.state,F.CHARACTER_SELECT)

    def test_fpga_uses_fresh_session_and_waits_for_hardware_start(self):
        class Board:
            def __init__(self): self.session=7; self.snapshot=Snapshot(); self.closed=False; self.starts=0
            def close(self): self.closed=True
            def start(self): self.starts+=1          # SerialManager.start(): request the round (2026-11-23)
        board = Board()
        s = Session(board,'fpga',Board)
        s.flow.update(.01,{CONFIRM}); s.start_fight()
        self.assertTrue(board.closed)
        self.assertEqual(s.authority.session,8)
        self.assertEqual(s.authority.snapshot.state,S.READY)
        s.authority.snapshot = replace(s.authority.snapshot,state=S.COUNTDOWN,round_id=1)
        s.synchronize()
        self.assertEqual(s.flow.state,F.FIGHT)
        s.authority.snapshot = replace(s.authority.snapshot,state=S.FIGHT,seconds=51)
        s.simulate(.1,.1,Controls(),True,SilentAudio())
        self.assertEqual(s.authority.snapshot.seconds,51)

    def test_fpga_round_start_shows_countdown_and_parachute_before_the_board_starts(self):
        # The board jumps READY -> FIGHT, so the PC shows 3-2-1 and the entrances first (2026-12-03).
        class Board:
            def __init__(self): self.session=7; self.snapshot=Snapshot(); self.starts=0
            def close(self): pass
            def start(self): self.starts+=1
            def hits(self,a,b): pass
        s = Session(Board(),'fpga',Board)
        s.flow.player = next(c for c in s.flow.roster if c.id=='deokho_kim')
        s.flow.cpu = next(c for c in s.flow.roster if c.id=='professor_benoit')
        s.start_fight()
        def frame(): s.simulate(1/60,1/60,Controls(),True,SilentAudio())
        def entrance(board_round):
            shown, falling = [], 0
            for _ in range(178):
                frame()
                snap = s.snapshot
                self.assertEqual((snap.state,snap.hp1,snap.seconds),(S.COUNTDOWN,200,S.ROUND_SECONDS))
                if snap.countdown not in shown: shown.append(snap.countdown)
                falling += not s.arena.entrance_done and 0 < s.arena.entrance_time < 2.5
            self.assertEqual(shown,[3,2,1]); self.assertGreater(falling,140)
            for _ in range(8): frame()
            self.assertEqual(s.snapshot.state,S.COUNTDOWN)                 # waiting for the board's answer
            s.authority.snapshot = replace(s.authority.snapshot,state=S.FIGHT,round_id=board_round,hp2=100)
            frame()
            self.assertEqual((s.snapshot.state,s.flow.state),(S.FIGHT,F.FIGHT))
            self.assertTrue(s.arena.entrance_done)
        entrance(1); self.assertEqual(s.authority.starts,1)
        s.authority.snapshot = replace(s.authority.snapshot,state=S.ROUND_OVER,hp2=0,wins1=1,winner=1)
        frame(); self.assertEqual(s.flow.state,F.ROUND_OVER)
        s.begin_round(); entrance(2); self.assertEqual(s.authority.starts,2)
        # HOME / reset on the board during the next countdown still leaves the match.
        s.authority.snapshot = replace(s.authority.snapshot,state=S.ROUND_OVER); frame()
        s.begin_round(); frame()
        s.authority.snapshot = replace(s.authority.snapshot,state=S.READY,round_id=0); frame()
        self.assertEqual((s.flow.state,s.lead_in),(F.CHARACTER_SELECT,None))

@unittest.skipUnless(pg, 'Pygame is required for rendering tests')
class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init(); pg.display.set_mode((1280,720))
    @classmethod
    def tearDownClass(cls): pg.quit()
    def test_screens_portrait_fallbacks_names_and_health_bars(self):
        from game1.renderer import Renderer
        from game1.screens import Screens
        r = Renderer(); f = F.Flow(rng=random.Random(1)); ui = Screens(f.roster,r)
        canvas = pg.Surface((1280,720))
        ui.draw(canvas,f,0)
        self.assertEqual(len(ui.portraits),len(f.roster)*2)
        self.assertGreater(ui.portraits['professor_bhutta','select'].get_bounding_rect().width,0)
        f.index=1; f.update(.01,{CONFIRM}); f.update(.7,set()); f.update(1,set())
        ui.draw(canvas,f,1)
        # The random CPU pick depends on roster size; pin Bhutta for the name checks below.
        self.assertIn(f.cpu,f.roster);self.assertIsNot(f.cpu,f.player)
        f.cpu=next(c for c in f.roster if c.id=='professor_bhutta')
        self.assertEqual((f.player.name,f.cpu.name),('PROFESSOR BENOIT','PROFESSOR BHUTTA'))
        r.set_characters((f.player,f.cpu))
        self.assertEqual(r.names,('PROFESSOR BENOIT','PROFESSOR BHUTTA'))
        s = Session(LocalAuthority(round_timer=False)); s.flow=f; s.start_fight()
        r.draw(canvas,s.arena,s.snapshot,1,'keyboard','',False)
        self.assertEqual((s.snapshot.hp1,s.snapshot.hp2),(200,200))      # doubled HP
        snap = replace(s.snapshot,hp1=140)                               # 70 % of 200
        r.draw(canvas,s.arena,snap,1.1,'keyboard','',False)
        self.assertGreater(r._hud_hp[0][1],70)                           # bar trail in percent
        self.assertEqual(s.arena.characters[0].color,ROSTER[1].color)

        # Exercise every new pose and each stage of both effects on a real Surface.
        from game1.benoit import Bicycle,TripleOrbitalStrike
        from game1.roster import SelectedArena
        benoit=next(c for c in ROSTER if c.id=='professor_benoit')
        arena=SelectedArena((benoit,ROSTER[0]))
        snap=replace(s.authority.snapshot,state=S.FIGHT)
        arena.synchronize(snap)
        r.set_characters((benoit,ROSTER[0]))
        # Task 14: Benoit is drawn from his named animation pack (benoit_pack_visuals).
        bv=r.benoit_visuals
        for name in [n for n in bv.lib.meta if n.startswith('character/')]:
            for facing in (-1,1):
                for i in range(bv.lib.count(name)):bv.lib.blit(canvas,name,162/550,162/550,i,360,575,facing)
        from game1.bhutta import CodeWord,CloneManager
        from game1.combat import CODE_HIT
        bhutta=arena.fighters[1]
        for index in range(36):
            for facing in (-1,1):r.bhutta_visuals.sprite(canvas,index,920,575,facing)
        # Both fighters normalize the standing pose to the same 162 pixels.
        for visual in (r.benoit_visuals,r.bhutta_visuals):
            image,_=visual.frames[0]
            self.assertLessEqual(abs(image.get_bounding_rect(min_alpha=128).height-162),3)
        arena.clone_managers[1]=CloneManager(1,1,bhutta)
        arena.words=[CodeWord(1,650,440,-1,(1,'word',1),'SYNTAX ERROR!')]     # legacy type still drawable
        for reaction in ('hit','fall','down','getup',''):
            bhutta.reaction=reaction;bhutta.reaction_age=.2
            if reaction=='hit':self.assertTrue(r.bhutta_visuals.frame_index(bhutta,100,2)[0].startswith('character/hit_'))
            r.draw(canvas,arena,snap,2,'keyboard','',True)
        for ability in ('syntax','shadow',''):
            bhutta.ability=ability;bhutta.ability_age=.4
            r.draw(canvas,arena,snap,2,'keyboard','',True)
        bhutta.blocking=True
        self.assertEqual(r.bhutta_visuals.frame_index(bhutta,100,2)[0],'character/block')
        bhutta.crouching=True
        self.assertEqual(r.bhutta_visuals.frame_index(bhutta,100,2)[0],'character/block')
        bhutta.receive_hit(1,blocked=True)
        self.assertEqual(r.bhutta_visuals.frame_index(bhutta,100,2)[0],'character/block_impact')
        r.bhutta_visuals.clone_hud(canvas,arena)
        arena.bicycles.append(Bicycle(0,500,1,1,age=.6,distance=140))
        for age in (.2,.6,.75,1.3,2.2,2.6,3.0,3.7):
            orbital=TripleOrbitalStrike(0,2,500,age=age,satellite_x=820)
            for st in orbital.strikes:
                if age>=st.lock_time:st.locked_x=820.0
                st.fired=age>=st.fire_time
            arena.orbitals=[orbital]
            r.draw(canvas,arena,snap,age,'keyboard','',True)

if __name__ == '__main__': unittest.main()
