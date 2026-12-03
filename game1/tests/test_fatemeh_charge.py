import unittest
from common.settings import STEP
from game1.actions import ActionControls as A
from game1.fatemeh import Fatemeh, ThunderArrow, ARROW_COOLDOWN, ARROW_HOLD_STEP
from game1.roster import ROSTER, SelectedArena


class ChargeTests(unittest.TestCase):
    def setUp(self):
        self.f = Fatemeh(300, 1)
        self.opponent = Fatemeh(900, -1)

    def cast(self, duration):
        self.f.update(STEP, A(skill=True, skill_held=True), self.opponent)
        for _ in range(round(duration / STEP)):
            self.f.update(STEP, A(skill_held=True), self.opponent)
        self.f.update(STEP, A(skill_held=False), self.opponent)

    def test_hold_spends_matching_charges_and_recharges(self):
        for level in (1, 2, 3):
            with self.subTest(level=level):
                self.setUp()
                self.cast((level - 1) * ARROW_HOLD_STEP + .03)
                self.assertEqual(self.f.arrow_level, level)
                self.assertEqual(self.f.arrow_charges, 3 - level)
                self.f.arrow_released = True
                for _ in range(round((ARROW_COOLDOWN + .1) / STEP)):
                    self.f.update(STEP, A(skill_held=False), self.opponent)
                self.assertEqual(self.f.arrow_charges, min(3, 4 - level))

    def test_interrupt_refunds_unreleased_charge(self):
        self.cast(ARROW_HOLD_STEP * 2 + .03)
        self.f.cancel_ability()
        self.assertEqual(self.f.arrow_charges, 3)

    def test_slot_energy_drains_smoothly_and_restores_on_cancel(self):
        self.f.arrow_holding = True
        self.f.arrow_hold_time = .20
        first = self.f.arrow_slot_fill(1)
        self.assertEqual(self.f.arrow_slot_fill(0), 1)
        self.assertEqual(self.f.arrow_slot_fill(2), 0)
        self.f.arrow_hold_time = .40
        self.assertLess(self.f.arrow_slot_fill(1), first)
        self.assertEqual(self.f.charging_level, 1)
        self.f.arrow_hold_time = ARROW_HOLD_STEP * 1.5
        self.assertEqual(self.f.charging_level, 2)
        self.assertAlmostEqual(self.f.arrow_slot_fill(0), .5)
        self.f.arrow_hold_time = ARROW_HOLD_STEP * 2
        self.assertEqual(self.f.charging_level, 3)
        self.assertEqual([self.f.arrow_slot_fill(i) for i in range(3)], [0, 0, 0])
        self.f.arrow_holding = False
        self.assertEqual([self.f.arrow_slot_fill(i) for i in range(3)], [1, 1, 1])

    def test_three_charge_arrow_pierces_guard(self):
        chars = {c.id: c for c in ROSTER}
        for level, expected in ((1, 4), (2, 4), (3, 30)):
            with self.subTest(level=level):
                arena = SelectedArena((chars['professor_fatemeh'], chars['professor_bhutta']))
                arena.reset()
                target = arena.fighters[1]
                target.x = 500
                target.facing = -1
                target.blocking = True
                arrow = ThunderArrow(0, 495, 1, 1, level)
                arrow.update(arena, 0)
                self.assertTrue(arrow.expired)
                self.assertEqual(arena.extra_hits[-1].hp2, expected)
