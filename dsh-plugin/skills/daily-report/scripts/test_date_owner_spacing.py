# -*- coding: utf-8 -*-
"""三个日报日期与负责人间距测试。"""
from __future__ import annotations

import unittest
from pathlib import Path

import render_report

SKILL_DIR = Path(__file__).resolve().parents[1]


class DateOwnerSpacingTest(unittest.TestCase):
    def test_simple_templates_have_twelve_nonbreaking_spaces(self):
        expected = "{{DATE_FULL}}" + "&nbsp;" * 12 + "负责人"
        for phase in ("fc", "sr4a", "sr5"):
            html = (SKILL_DIR / "assets" / "body_templates" / (phase + ".html")).read_text(
                encoding="utf-8")
            self.assertIn(expected, html)

    def test_real_template_cell_preserves_nonbreaking_spacing(self):
        source = "<p class=MsoNormal><span style='font-size:10pt'>日期：旧日期 负责人：旧姓名</span></p>"
        content = "日期：2026年9月9日%s负责人：_______兰林萧&amp;梅延妍________" % (
            "&nbsp;" * 12)
        rendered = render_report.fill_cell(source, content)
        self.assertIn("2026年9月9日" + "&nbsp;" * 12 + "负责人", rendered)
        self.assertIn("font-size:10pt", rendered)


if __name__ == "__main__":
    unittest.main()
