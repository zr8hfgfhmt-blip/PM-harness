# -*- coding: utf-8 -*-
"""三个日报进展文案量词测试。"""
from __future__ import annotations

import unittest

import render_report


class ProgressWordingTest(unittest.TestCase):
    def setUp(self):
        self.ctx = {
            "idh": "IDH",
            "targets": {"fr_dev_fc": 90, "checklist_sw": 95, "checklist_val": 95,
                        "dsi_sr4a": 544, "dsi_sr5": 136},
            "fr_dev_rate": 80, "fr_total": 100, "fr_undev": 20,
            "fr_done_today": 0, "plan_fr_dev": 10, "tomorrow_fr_dev": 20,
            "fr_verify_rate": 50, "fr_verified": 50, "fr_verify_done_today": 1,
            "plan_fr_verify": 10, "tomorrow_fr_verify": 19,
            "ck_total": 100, "ck_sw_left": 10, "ck_sw_rate": 90,
            "ck_sw_done_today": 1, "plan_ck_sw": 5, "tomorrow_ck_sw": 9,
            "ck_val_left": 10, "ck_val_rate": 90, "ck_val_done_today": 2,
            "plan_ck_val": 5, "tomorrow_ck_val": 8,
            "block_count": 3, "block_solved_today": 1,
            "plan_block": 3, "tomorrow_block": 3,
        }

    def assert_no_duplicate_measure_word(self, html: str):
        self.assertNotIn("个个", html)
        self.assertNotIn("条条", html)

    def test_fr_development_wording(self):
        gate = render_report.gate_fr_dev(self.ctx, 90, "FC软件", "≧")
        self.assertIn("FR完成", gate[5])
        self.assertIn("0个", gate[5])
        self.assert_no_duplicate_measure_word(gate[5])

    def test_fr_verification_wording(self):
        gate = render_report.gate_fr_verify(self.ctx)
        self.assertIn("FR验证完成", gate[5])
        self.assertIn("1个", gate[5])
        self.assert_no_duplicate_measure_word(gate[5])

    def test_checklist_sw_and_val_wording(self):
        for kind in ("SW", "VAL"):
            gate = render_report.gate_checklist(self.ctx, kind, 2, 95)
            self.assertIn("点检项完成", gate[5])
            self.assert_no_duplicate_measure_word(gate[5])

    def test_block_wording(self):
        gate = render_report.gate_block(self.ctx, 3, "SR5", "SR5")
        self.assert_no_duplicate_measure_word(gate[5])


if __name__ == "__main__":
    unittest.main()
