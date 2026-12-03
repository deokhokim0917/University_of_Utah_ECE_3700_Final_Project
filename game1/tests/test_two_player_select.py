"""2 PLAYERS fighter select: P1's pick on the left, P2's on the right (2026-12-02)."""
import os
import unittest
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame as pg
from game1.flow import Flow, TWO_PLAYER_MODE, VERSUS_MODE
from game1.menu_input import CONFIRM, MENU_RIGHT, BACK
from game1.renderer import Renderer
from game1.roster import ROSTER
from game1.screens import Screens


class TwoPlayerSelectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        pg.display.set_mode((1280, 720))
        cls.screens = Screens(ROSTER, Renderer())

    def panels(self, flow):
        """What each panel shows: {player number: (character, locked)}."""
        shown, real = {}, self.screens.player_panel
        self.screens.player_panel = lambda s, rect, n, c, locked, t: (
            shown.update({n: (c, locked)}), self.assertEqual(rect.centerx < 640, n == 1), real(s, rect, n, c, locked, t))
        try:
            self.screens.draw(pg.Surface((1280, 720)).convert(), flow, 1.0)
        finally:
            del self.screens.player_panel
        return shown

    def test_each_player_has_a_side(self):
        flow = Flow(main_menu=True, stage_select=True)
        flow.mode = TWO_PLAYER_MODE
        flow.to_selection()
        first = flow.highlighted
        self.assertEqual(self.panels(flow), {1: (first, False), 2: (None, False)})
        flow.update(.016, {CONFIRM})
        flow.update(.016, {MENU_RIGHT})
        second = flow.highlighted
        self.assertNotEqual(first, second)
        self.assertEqual(self.panels(flow), {1: (first, True), 2: (second, False)})   # P1's pick stays
        flow.update(.016, {BACK})
        self.assertEqual(self.panels(flow)[2], (None, False))
        flow.update(.016, {CONFIRM}); flow.update(.016, {CONFIRM})
        self.assertEqual((flow.player, flow.cpu), (second, second))

    def test_versus_cpu_keeps_its_own_screen(self):
        flow = Flow(main_menu=True)
        flow.mode = VERSUS_MODE
        flow.to_selection()
        self.assertEqual(self.panels(flow), {})


if __name__ == '__main__':
    unittest.main()
