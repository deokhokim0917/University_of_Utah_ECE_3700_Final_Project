"""Campus stage lifecycle, camera direction/bounds and real asset rendering."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import random
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import pygame as pg
from common.settings import WIDTH, HEIGHT
from game1.school_stage import SchoolStage, STAGES, PAN_LIMIT


class SchoolStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init()
        pg.display.set_mode((WIDTH, HEIGHT))

    @classmethod
    def tearDownClass(cls):
        pg.quit()

    def setUp(self):
        self.stage = SchoolStage(random.Random(17))
        self.arena = SimpleNamespace(fighters=[SimpleNamespace(x=360), SimpleNamespace(x=920)])
        self.stage.update(self.arena, 1, 0)

    def test_all_locations_loaded_and_no_loading_during_play(self):
        self.assertEqual(set(self.stage.images), set(STAGES))
        with patch.object(pg.image, 'load', side_effect=AssertionError('loading during play')):
            for i in range(12):
                arena = SimpleNamespace(fighters=self.arena.fighters)
                self.stage.update(arena, 1, i)
                self.assertEqual(self.stage.frame.get_size(), (WIDTH, HEIGHT))

    def test_location_stable_across_rounds_new_match_changes(self):
        first = self.stage.stage_id
        for round_id in range(1, 5):
            self.stage.update(self.arena, round_id, round_id)
            self.assertEqual(self.stage.stage_id, first)
        self.stage.update(SimpleNamespace(fighters=self.arena.fighters), 1, 5)
        self.assertNotEqual(self.stage.stage_id, first)

    def test_moving_right_shifts_visible_room_left(self):
        before = self.stage.frame.copy()
        for fighter in self.arena.fighters:
            fighter.x += 200
        for i in range(1, 121):
            self.stage.update(self.arena, 1, i / 60)
        shift = round(self.stage.offset)
        self.assertGreater(shift, 0)
        self.assertLessEqual(shift, PAN_LIMIT)
        self.assertEqual(pg.image.tostring(before.subsurface((shift, 0, WIDTH-shift, HEIGHT)), 'RGB'),
                         pg.image.tostring(self.stage.frame.subsurface((0, 0, WIDTH-shift, HEIGHT)), 'RGB'))

    def test_bounds_and_full_image_coverage_both_directions(self):
        for x in (-10000, 10000):
            for fighter in self.arena.fighters:
                fighter.x = x
            for i in range(120):
                self.stage.update(self.arena, 1, self.stage._last_time + 1/60)
            self.assertLessEqual(abs(self.stage.offset), PAN_LIMIT)
            self.assertEqual(self.stage.offset > 0, x > 0)
            for pos in ((0, 0), (WIDTH-1, HEIGHT-1)):
                self.assertNotEqual(tuple(self.stage.frame.get_at(pos)[:3]), (0, 0, 0))

    def test_freeze_and_round_reset(self):
        self.arena.fighters[0].x = 800
        self.stage.update(self.arena, 1, .1)
        before = self.stage.offset
        self.stage.update(self.arena, 1, .2, frozen=True)
        self.assertEqual(before, self.stage.offset)
        self.stage.update(self.arena, 2, .3)
        self.assertEqual(self.stage.offset, 0)

    def test_background_does_not_mutate_fighters(self):
        before = [vars(f).copy() for f in self.arena.fighters]
        self.stage.update(self.arena, 1, .1)
        self.assertEqual(before, [vars(f) for f in self.arena.fighters])


if __name__ == '__main__':
    unittest.main()
