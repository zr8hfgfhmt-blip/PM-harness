# -*- coding: utf-8 -*-
"""计划滚动边界测试。"""
from __future__ import annotations

import unittest

import plan_engine


class PlanEngineTest(unittest.TestCase):
    def test_block_plan_is_capped_by_remaining(self):
        self.assertEqual(4, plan_engine.today_plan(5, None, None, 4))
        self.assertEqual(4, plan_engine.tomorrow_plan(5, 4, 0, 4))

    def test_rolling_debt_still_capped(self):
        self.assertEqual(4, plan_engine.today_plan(5, 7, 3, 4))
        self.assertEqual(2, plan_engine.tomorrow_plan(5, 4, 0, 2))

    def test_zero_remaining_means_zero_plan(self):
        self.assertEqual(0, plan_engine.today_plan(25, 25, 0, 0))
        self.assertEqual(0, plan_engine.tomorrow_plan(25, 25, 0, 0))

    def test_plan_resets_to_initial_when_target_met(self):
        self.assertEqual(5, plan_engine.today_plan(5, 7, 7, 20))
        self.assertEqual(5, plan_engine.tomorrow_plan(5, 7, 7, 20))

    def test_dsi_plan_supports_decimal_gap(self):
        self.assertEqual(43.3, plan_engine.today_plan(50, None, None, 43.3))
        self.assertEqual(43.3, plan_engine.tomorrow_plan(50, 43.3, 0, 43.3))

    def test_no_remaining_limit_keeps_original_formula(self):
        self.assertEqual(7, plan_engine.today_plan(5, 5, 3, None))
        self.assertEqual(7, plan_engine.tomorrow_plan(5, 5, 3, None))


if __name__ == "__main__":
    unittest.main()
