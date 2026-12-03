"""Stage (map) select between fighter select and VS — 2026-12-01."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import random
import unittest
from types import SimpleNamespace
import pygame as pg
from common.settings import WIDTH, HEIGHT
from game1 import flow as F
from game1.menu_input import CONFIRM, BACK, MENU_LEFT, MENU_RIGHT
from game1.school_stage import SchoolStage, STAGES


class StageSelectFlowTests(unittest.TestCase):
    def make(self, mode=F.VERSUS_MODE):
        flow = F.Flow(rng=random.Random(3), stage_select=True)
        flow.mode = mode
        return flow

    def lock_versus(self, flow):
        self.assertEqual(flow.update(.01, {CONFIRM}, True), 'confirm')
        self.assertEqual(flow.update(.7, set(), True), 'stage')
        self.assertEqual(flow.state, F.STAGE_SELECT)

    def test_versus_goes_through_stage_select(self):
        flow = self.make()
        self.lock_versus(flow)
        self.assertEqual(flow.highlighted_stage, F.RANDOM_STAGE)
        self.assertEqual(flow.update(.01, {MENU_RIGHT}), 'navigate')
        self.assertEqual(flow.highlighted_stage, STAGES[0])
        self.assertEqual(flow.update(.01, {CONFIRM}), 'vs')
        self.assertEqual(flow.state, F.VS_INTRO)
        self.assertEqual(flow.stage, STAGES[0])

    def test_left_wraps_and_random_resolves_to_a_real_stage(self):
        flow = self.make()
        self.lock_versus(flow)
        flow.update(.01, {MENU_LEFT})
        self.assertEqual(flow.highlighted_stage, STAGES[-1])
        flow.update(.01, {MENU_RIGHT})
        self.assertEqual(flow.highlighted_stage, F.RANDOM_STAGE)
        flow.update(.01, {CONFIRM})
        self.assertIn(flow.stage, STAGES)

    def test_back_returns_to_fighter_select(self):
        flow = self.make()
        self.lock_versus(flow)
        self.assertEqual(flow.update(.01, {BACK}), 'selection')
        self.assertEqual(flow.state, F.CHARACTER_SELECT)
        self.assertIsNone(flow.player)

    def test_two_player_goes_through_stage_select(self):
        flow = self.make(F.TWO_PLAYER_MODE)
        self.assertEqual(flow.update(.01, {CONFIRM}), 'p2_select')
        self.assertEqual(flow.update(.01, {CONFIRM}), 'stage')
        self.assertEqual(flow.state, F.STAGE_SELECT)

    def test_choice_is_remembered_for_next_match(self):
        flow = self.make()
        self.lock_versus(flow)
        flow.update(.01, {MENU_RIGHT}); flow.update(.01, {MENU_RIGHT})
        flow.update(.01, {CONFIRM})
        flow.to_selection()
        self.lock_versus(flow)
        self.assertEqual(flow.highlighted_stage, STAGES[1])

    def test_training_skips_stage_select(self):
        flow = self.make(F.TRAINING_MODE)
        flow.update(.01, {CONFIRM})
        self.assertEqual(flow.update(.5, set()), 'training')

    def test_disabled_by_default(self):
        flow = F.Flow(rng=random.Random(1))
        flow.update(.01, {CONFIRM}, True)
        self.assertEqual(flow.update(.7, set(), True), 'vs')


class StageRenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init()
        pg.display.set_mode((WIDTH, HEIGHT))

    @classmethod
    def tearDownClass(cls):
        pg.quit()

    def test_forced_stage_is_used_for_every_arena(self):
        stage = SchoolStage(random.Random(5))
        stage.forced = STAGES[-1]
        for _ in range(3):
            stage.update(SimpleNamespace(fighters=()), 1, 0.0)
            self.assertEqual(stage.stage_id, STAGES[-1])

    def test_stage_select_screen_draws(self):
        from game1.screens import Screens
        from game1.roster import ROSTER
        screens = Screens(ROSTER, SimpleNamespace(visuals={}))
        flow = F.Flow(rng=random.Random(2), stage_select=True)
        flow.update(.01, {CONFIRM}, True); flow.update(.7, set(), True)
        surface = pg.Surface((WIDTH, HEIGHT))
        for i in range(len(flow.stages)):
            flow.stage_index = i
            screens.draw(surface, flow, 1.0)
        out = os.environ.get('STAGE_SELECT_PREVIEW')
        if out:
            flow.stage_index = 1
            screens.draw(surface, flow, 1.0)
            pg.image.save(surface, out)


if __name__ == '__main__':
    unittest.main()
