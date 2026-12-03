"""Bhutta vs Junho / Deokho easter-egg story (2026-12-02)."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import random
import unittest
from types import SimpleNamespace
import pygame as pg
from common.settings import WIDTH, HEIGHT
from game1 import flow as F
from game1 import easter_egg as E
from game1.menu_input import CONFIRM, BACK
from game1.roster import ROSTER

BY_ID = {c.id: c for c in ROSTER}


def to_story(player, opponent, stage_select=True):
    flow = F.Flow(rng=random.Random(4), stage_select=stage_select, easter_egg_story=True)
    flow.mode = F.TWO_PLAYER_MODE
    flow.index = flow.roster.index(BY_ID[player])
    flow.update(.01, {CONFIRM})                                   # P1 picks
    flow.index = flow.roster.index(BY_ID[opponent])
    intent = flow.update(.01, {CONFIRM})                          # P2 picks
    if stage_select:
        intent = flow.update(.01, {CONFIRM})                      # stage (RANDOM)
    return flow, intent


class StoryFlowTests(unittest.TestCase):
    def test_matchups_that_trigger_it(self):
        for a, b, student in (('professor_bhutta', 'junho', 'junho'), ('junho', 'professor_bhutta', 'junho'),
                              ('professor_bhutta', 'deokho_kim', 'deokho'), ('deokho_kim', 'professor_bhutta', 'deokho')):
            with self.subTest(a=a, b=b):
                flow, intent = to_story(a, b)
                self.assertEqual((intent, flow.state, flow.story), ('story', F.EASTER_EGG, student))

    def test_other_matchups_go_straight_to_vs(self):
        for a, b in (('professor_bhutta', 'professor_benoit'), ('junho', 'deokho_kim'), ('professor_fatemeh', 'junho')):
            with self.subTest(a=a, b=b):
                flow, intent = to_story(a, b)
                self.assertEqual((intent, flow.state), ('vs', F.VS_INTRO))

    def test_disabled_unless_enabled(self):
        flow = F.Flow(rng=random.Random(4), stage_select=True)
        flow.player, flow.cpu = BY_ID['professor_bhutta'], BY_ID['junho']
        self.assertEqual(flow.begin_story_or_vs(), 'vs')

    def test_plays_every_scene_then_vs(self):
        flow, _ = to_story('professor_bhutta', 'junho')
        seen = []
        for _ in range(4000):
            if flow.state != F.EASTER_EGG:
                break
            seen.append(flow.story_scene)
            flow.update(1 / 60, set())
        self.assertEqual(flow.state, F.VS_INTRO)
        self.assertEqual(sorted(set(seen)), list(range(len(E.SCENE_SECONDS))))
        self.assertAlmostEqual(len(seen) / 60, sum(E.SCENE_SECONDS), delta=.2)

    def test_confirm_steps_and_back_skips(self):
        flow, _ = to_story('junho', 'professor_bhutta')
        self.assertIsNone(flow.update(.1, {CONFIRM}))             # too early: a held confirm
        self.assertEqual(flow.update(.3, {CONFIRM}), 'story_next')
        self.assertEqual(flow.story_scene, 1)
        self.assertEqual(flow.update(.01, {BACK}), 'vs')
        self.assertEqual(flow.state, F.VS_INTRO)

    def test_without_stage_select_too(self):
        flow, intent = to_story('professor_bhutta', 'deokho_kim', stage_select=False)
        self.assertEqual(intent, 'story')

    def test_rematch_does_not_replay(self):
        flow, _ = to_story('professor_bhutta', 'junho')
        flow.update(.01, {BACK})                                  # skip to VS
        flow.state = F.MATCH_OVER
        self.assertEqual(flow.update(.01, {CONFIRM}), 'vs')
        self.assertEqual(flow.state, F.VS_INTRO)


class StoryRenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init(); pg.font.init()
        pg.display.set_mode((WIDTH, HEIGHT))

    def test_every_scene_and_the_card_draw(self):
        from common.ui import UI
        renderer = E.StoryRenderer(UI())
        out = os.environ.get('EASTER_EGG_PREVIEW')
        for student, player in (('junho', BY_ID['junho']), ('deokho', BY_ID['deokho_kim'])):
            self.assertTrue(E.available(student))
            for scene, seconds in enumerate(E.SCENE_SECONDS):
                flow = SimpleNamespace(story=student, story_scene=scene, story_ms=seconds * 650,
                                       player=player, cpu=BY_ID['professor_bhutta'])
                surface = pg.Surface((WIDTH, HEIGHT))
                renderer.draw(surface, flow, 0.0)
                self.assertNotEqual(surface.get_at((WIDTH // 2, HEIGHT // 3))[:3], (0, 0, 0))
                if out:
                    pg.image.save(surface, os.path.join(out, f'egg_{student}_{scene}.png'))


if __name__ == '__main__':
    unittest.main()
