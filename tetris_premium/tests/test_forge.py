"""Run with: python -m unittest discover -s tests (no Pygame required)."""
from pathlib import Path
import random
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge_game import (ForgeGame, load_progress, clear_reward, clear_ingredients, stars_for, workshop_level,
                        daily_orders, INTRO_DURATION, HEAT_GOAL)


def play(forge, heat=True, hammer=0.0, quench=0.0, wrap=True):
    """drive a whole craft: a good pumper, strikes at an offset, a dunk at an offset, a clean wrap"""
    assert forge.start()
    for _ in range(2000):
        if forge.phase == 'heat' and forge.done_ms is None and heat:
            lo, hi = forge.heat_zone()
            if forge.temp < (lo + hi) / 2 - .04:
                forge.pump()
        if forge.phase == 'hammer' and not forge.swinging and forge.done_ms is None:
            forge.position = forge.target + hammer
            forge.strike()
        if forge.phase == 'quench' and forge.dunk_ms is None and forge.t >= 600:
            forge.glow = .5 + quench
            forge.dunk()
        if forge.phase == 'wrap' and forge.done_ms is None and forge.t >= 500 and wrap:
            forge.press(forge.seq[forge.seq_i])
        forge.tick(50)
        if forge.phase == 'result':
            return forge.result
    raise AssertionError('craft did not finish: ' + forge.phase)


class ForgeRules(unittest.TestCase):
    def test_perfect_craft_gold_star_and_refund(self):
        p = load_progress()
        f = ForgeGame(p, '2026-12-02', random.Random(1))
        res = play(f)
        self.assertTrue(res['success'])
        self.assertEqual(res['stars'], 3)
        self.assertEqual(res['total'], 18)
        self.assertEqual(p['levels']['frost'], 1)
        self.assertEqual(p['equipped'], 'frost')
        self.assertEqual(p['materials'], 12 - 4 + 2)          # gold star gives half back
        self.assertEqual(p['inv']['coal'], 2)                 # starter kit 4 coal, level 1 uses 2
        self.assertEqual(sum(e[0] == 'finished' for e in f.events), 1)

    def test_failed_craft_costs_half_materials_keeps_ingredients(self):
        p = load_progress({'materials': 30, 'levels': {'frost': 1}, 'inv': {'coal': 5, 'iron': 5}})
        f = ForgeGame(p, '2026-12-02', random.Random(1))
        res = play(f, heat=False, hammer=.45, quench=.4, wrap=False)
        self.assertFalse(res['success'])
        self.assertEqual(p['materials'], 26)
        self.assertEqual(p['levels']['frost'], 1)
        self.assertEqual(p['inv'], {'coal': 5, 'iron': 5, 'ice': 0, 'copper': 0, 'gold': 0, 'mint': 0})

    def test_missing_ingredients_blocks_start(self):
        p = load_progress({'materials': 99, 'levels': {'frost': 2}, 'inv': {'iron': 2, 'ice': 1}})
        f = ForgeGame(p)
        self.assertFalse(f.start())
        self.assertIn('gold nugget', f.message)
        self.assertEqual(f.phase, 'select')

    def test_masterwork_polish_keeps_level(self):
        p = load_progress({'materials': 20, 'levels': {'frost': 3}, 'inv': {'coal': 3}, 'stars': {'frost': 1}})
        f = ForgeGame(p, rng=random.Random(2))
        res = play(f)
        self.assertTrue(res['polish'])
        self.assertEqual(p['levels']['frost'], 3)
        self.assertEqual(p['stars']['frost'], 3)

    def test_hammer_and_quench_scoring(self):
        p = load_progress()
        f = ForgeGame(p, rng=random.Random(3))
        res = play(f, hammer=.11, quench=.1)
        self.assertEqual(res['points']['hammer'], 6)
        self.assertEqual(res['points']['quench'], 2)
        self.assertEqual(stars_for(res['total']), res['stars'])

    def test_pause_and_cancel(self):
        p = load_progress()
        f = ForgeGame(p)
        f.start()
        t = f.temp
        f.paused = True
        f.tick(100)
        self.assertEqual(f.temp, t)
        self.assertFalse(f.pump())
        f.cancel()
        self.assertEqual(f.phase, 'select')
        self.assertEqual(p['materials'], 12)

    def test_hire_elves(self):
        p = load_progress({'materials': 40, 'inv': {'copper': 2}})
        f = ForgeGame(p)
        self.assertTrue(f.hire('bellows'))
        self.assertTrue(p['elves']['bellows'])
        self.assertEqual(p['materials'], 25)
        self.assertFalse(f.hire('bellows'))
        self.assertFalse(f.hire('polish'))

    def test_orders_are_daily_and_deliver(self):
        p = load_progress({'materials': 50, 'inv': {'coal': 9, 'iron': 9}})
        o = daily_orders(p, '2026-12-02')
        q = daily_orders(load_progress(), '2026-12-02')
        self.assertEqual([x['style'] for x in o['list']], [x['style'] for x in q['list']])
        f = ForgeGame(p, '2026-12-02', random.Random(4))
        f.tab = 1
        f.order_sel = 0
        self.assertTrue(f.activate())
        self.assertEqual(f.style, o['list'][0]['style'])
        res = play(f)
        self.assertIn(0, res['delivered'])
        self.assertTrue(p['orders']['done'][0])
        self.assertEqual(p['orders_done'], 1)

    def test_save_migration_and_rewards(self):
        for data in (None, [], {}, 'bad'):
            p = load_progress(data)
            self.assertEqual(p['materials'], 12)
            self.assertEqual(p['equipped'], 'snow')
            self.assertEqual(p['inv']['coal'], 4)
        p = load_progress({'materials': -5, 'levels': {'frost': 100, 'ember': 'bad'}, 'equipped': [], 'inv': {'coal': 'x'}})
        self.assertEqual(p['materials'], 0)
        self.assertEqual(p['levels']['frost'], 3)
        self.assertEqual(p['inv']['coal'], 0)
        self.assertEqual([clear_reward(n) for n in range(5)], [0, 2, 5, 9, 14])
        self.assertEqual(clear_ingredients(4), {'coal': 1, 'iron': 1, 'ice': 1})
        self.assertEqual(workshop_level(load_progress({'levels': {'frost': 3, 'ember': 1}})), 2)
        self.assertEqual(INTRO_DURATION, 23000)
        self.assertGreater(HEAT_GOAL, 0)


if __name__ == '__main__':
    unittest.main()
