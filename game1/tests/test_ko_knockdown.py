"""A lethal hit always knocks the loser down (2026-12-02).

A finishing light punch (combo hit 1 / 2) only staggers; at 0 HP it must still end with the
loser falling and lying on the floor, not standing in the defeat pose.
Run from the project root: python -m unittest game1.tests.test_ko_knockdown -v
"""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import unittest
from common import settings as S
from game1.actions import ActionControls as A
from game1.roster import ROSTER
from game1.tests.test_fatemeh import Harness

BEN = next(c for c in ROSTER if c.id == 'professor_benoit')
BHU = next(c for c in ROSTER if c.id == 'professor_bhutta')


class LethalLightHitTests(Harness):
    def finish_with_punches(self, punches):
        self.setup_fight(BEN, BHU)
        self.place(560, 650)
        self.session.health.hp[1] = 1                               # any hit is lethal
        seen = []
        for i in range(int(4 / S.STEP)):
            press = i < 40 and i % 12 == 0 and i // 12 < punches     # combo hit 1 (then 2)
            self.frame(A(punch=press))
            seen.append(self.b.reaction)
            if self.session.authority.snapshot.state != S.FIGHT:
                break
        return seen

    def check_knocked_down(self, seen):
        self.assertNotEqual(self.session.authority.snapshot.state, S.FIGHT)   # round over (KO)
        self.assertIn('fall', seen)                                 # knocked off its feet...
        self.assertIn(self.b.reaction, ('down', 'getup'))           # ...and lying when KO lands
        self.assertEqual(self.b.y, S.FLOOR)

    def test_first_punch_ko_knocks_down(self):
        self.check_knocked_down(self.finish_with_punches(1))

    def test_second_punch_ko_knocks_down(self):
        self.setup_fight(BEN, BHU)
        self.place(560, 650)
        self.frame(A(punch=True))                                   # hit 1 lands, still alive
        self.frame(n=6)
        self.session.health.hp[1] = 1
        seen = []
        for i in range(int(4 / S.STEP)):
            self.frame(A(punch=i == 0))                             # hit 2 of the combo
            seen.append(self.b.reaction)
            if self.session.authority.snapshot.state != S.FIGHT:
                break
        self.check_knocked_down(seen)


if __name__ == '__main__':
    unittest.main()
