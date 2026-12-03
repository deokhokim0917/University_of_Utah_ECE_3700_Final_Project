import unittest
from dataclasses import replace
from common.authority import LocalAuthority
from common.game import Arena
from common.fighter import Fighter, overlaps
from common.input_manager import Controls
from common.settings import *
from common.ai import ComputerOpponent

class MatchTests(unittest.TestCase):
    def setUp(self): self.a=LocalAuthority()
    def fight(self):self.a.start();self.a.advance(3)
    def test_reset(self):
        self.assertEqual((self.a.snapshot.state,self.a.snapshot.seconds,self.a.snapshot.hp1),(READY,99,100))
    def test_countdown_and_full_first_second(self):
        self.a.start();self.a.advance(2.99)
        self.assertEqual(self.a.snapshot.state,COUNTDOWN)
        self.a.advance(.01);self.assertEqual(self.a.snapshot.state,FIGHT)
        self.a.advance(.99);self.assertEqual(self.a.snapshot.seconds,99)
        self.a.advance(.01);self.assertEqual(self.a.snapshot.seconds,98)
    def test_start_ignored_midfight(self):
        self.fight();self.a.advance(10);self.a.start()
        self.assertEqual(self.a.snapshot.seconds,89)
    def test_timer_timeout_draw(self):
        self.fight();self.a.advance(99)
        self.assertEqual((self.a.snapshot.state,self.a.snapshot.seconds,self.a.snapshot.wins1),(ROUND_OVER,0,0))
        self.a.advance(100);self.assertEqual(self.a.snapshot.seconds,0)
    def test_timeout_winner(self):
        self.fight();self.a.hits(1,0);self.a.advance(99)
        self.assertEqual((self.a.snapshot.winner,self.a.snapshot.wins2),(2,1))
    def test_first_to_two_and_restart(self):
        for _ in range(2):
            self.fight()
            for _ in range(9):self.a.hits(0,2)
        self.assertEqual((self.a.snapshot.state,self.a.snapshot.wins1,self.a.snapshot.hp2),(GAME_OVER,2,0))
        self.a.start();self.assertEqual((self.a.snapshot.state,self.a.snapshot.wins1,self.a.snapshot.hp2),(COUNTDOWN,0,100))
    def test_no_damage_outside_fight(self):
        self.a.hits(2,2);self.assertEqual(self.a.snapshot.hp1,100)
    def test_trade_double_ko_draw(self):
        self.fight()
        for _ in range(9):self.a.hits(2,2)
        self.assertEqual((self.a.snapshot.hp1,self.a.snapshot.hp2,self.a.snapshot.winner),(0,0,0))
    def test_block_damage(self):
        self.fight();self.a.hits(3,4)
        self.assertEqual((self.a.snapshot.hp1,self.a.snapshot.hp2),(98,97))
    def test_reset_changes_round_id(self):
        self.fight();old=self.a.snapshot.round_id;self.a.reset()
        self.assertNotEqual(old,self.a.snapshot.round_id)

class CombatTests(unittest.TestCase):
    def setUp(self):
        self.arena=Arena();self.auth=LocalAuthority();self.auth.start();self.auth.advance(3)
        self.arena.synchronize(self.auth.snapshot)
    def simulate(self,frames,ca=Controls(),cb=Controls()):
        result=[]
        for i in range(frames):
            hit=self.arena.step(STEP,[ca if i==0 else ca.without_edges(),cb if i==0 else cb.without_edges()],self.auth.snapshot)
            if any(hit):result.append(hit)
        return result
    def near(self):self.arena.fighters[0].x=550;self.arena.fighters[1].x=665
    def test_whiff_no_damage(self):self.assertEqual(self.simulate(100,Controls(punch=True)),[])
    def test_one_hit_per_attack(self):
        self.near();self.assertEqual(self.simulate(100,Controls(punch=True)),[(0,1)])
    def test_kick_reach(self):
        self.arena.fighters[0].x=500;self.arena.fighters[1].x=650
        self.assertEqual(self.simulate(100,Controls(kick=True)),[(0,2)])
    def test_block(self):
        self.near();self.assertEqual(self.simulate(100,Controls(punch=True),Controls(BLOCK)),[(0,3)])
    def test_down_is_block(self):
        self.near();self.assertEqual(self.simulate(100,Controls(kick=True),Controls(DOWN)),[(0,4)])
    def test_trade(self):
        self.near();self.assertEqual(self.simulate(100,Controls(punch=True),Controls(punch=True)),[(1,1)])
    def test_simultaneous_move_attack(self):
        x=self.arena.fighters[0].x;self.simulate(20,Controls(RIGHT,punch=True))
        self.assertGreater(self.arena.fighters[0].x,x)
        self.assertEqual(self.arena.fighters[0].attack,'punch')
    def test_left_right_neutral(self):
        x=self.arena.fighters[0].x;self.simulate(100,Controls(LEFT|RIGHT))
        self.assertEqual(self.arena.fighters[0].x,x)
    def test_jump_and_land(self):
        self.simulate(20,Controls(jump=True));self.assertLess(self.arena.fighters[0].y,FLOOR)
        self.simulate(200);self.assertEqual(self.arena.fighters[0].y,FLOOR)
    def test_no_midair_jump(self):
        f=self.arena.fighters[0];self.simulate(20,Controls(jump=True));vy=f.vy
        self.simulate(1,Controls(jump=True));self.assertGreater(f.vy,vy)
    def test_body_collision(self):
        self.simulate(500,Controls(RIGHT),Controls(LEFT))
        self.assertGreaterEqual(abs(self.arena.fighters[0].x-self.arena.fighters[1].x),BODY_W-.01)
    def test_walls(self):
        self.simulate(1000,Controls(LEFT),Controls(RIGHT))
        self.assertEqual(self.arena.fighters[0].x,48)
        self.assertEqual(self.arena.fighters[1].x,WIDTH-48)
    def test_no_fight_no_motion(self):
        before=self.arena.fighters[0].x
        self.arena.step(STEP,[Controls(RIGHT,punch=True),Controls()],replace(self.auth.snapshot,state=ROUND_OVER))
        self.assertEqual(before,self.arena.fighters[0].x)
    def test_round_reset_positions(self):
        self.simulate(30,Controls(RIGHT));self.arena.synchronize(replace(self.auth.snapshot,round_id=8))
        self.assertEqual(self.arena.fighters[0].x,360)

class ComputerTests(unittest.TestCase):
    def setUp(self):
        self.arena=Arena();self.auth=LocalAuthority();self.cpu=ComputerOpponent()
        self.auth.start();self.auth.advance(3)
        self.arena.synchronize(self.auth.snapshot)

    def test_chases_and_attacks_without_second_player(self):
        landed = False
        for _ in range(120 * 20):
            snap = self.auth.snapshot
            command = self.cpu.decide(self.arena,snap,STEP)
            hits = self.arena.step(STEP,[Controls(),command],snap)
            if hits[0]: landed=True
            self.auth.hits(*hits)
            self.auth.advance(STEP)
            if snap.state != FIGHT: break
        self.assertTrue(landed, 'Computer should reach and hit a stationary player')
        self.assertLess(self.auth.snapshot.hp1,100)
        self.assertEqual(self.auth.snapshot.hp2,100)
        self.assertEqual(self.auth.snapshot.wins2,1)

    def test_does_not_act_outside_fight(self):
        self.assertEqual(self.cpu.decide(self.arena,replace(self.auth.snapshot,state=COUNTDOWN)).mask,0)
        self.assertFalse(self.cpu.decide(self.arena,replace(self.auth.snapshot,state=GAME_OVER)).punch)

    def test_restarts_for_new_round(self):
        self.cpu.decide(self.arena,self.auth.snapshot)
        self.cpu.cooldown=100
        self.cpu.decide(self.arena,replace(self.auth.snapshot,round_id=self.auth.snapshot.round_id+1))
        self.assertLess(self.cpu.cooldown,1)

    def test_can_block_an_incoming_kick(self):
        self.arena.fighters[0].x=550
        self.arena.fighters[1].x=665
        self.arena.fighters[0].attack='kick'
        self.cpu.random.random=lambda: 0.0
        masks=[self.cpu.decide(self.arena,self.auth.snapshot,STEP).mask for _ in range(20)]
        self.assertIn(BLOCK,masks)


if __name__=='__main__':unittest.main()
