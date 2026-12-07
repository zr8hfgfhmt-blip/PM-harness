# -*- coding: utf-8 -*-
"""三个日报落款格式测试：BR，与SPM必须分行。"""
from __future__ import annotations

import json
import re
import unittest
from datetime import date
from pathlib import Path

import daily_report
import render_report

SKILL_DIR = Path(__file__).resolve().parents[1]


class SignatureFormatTest(unittest.TestCase):
    def test_simple_templates_use_line_break(self):
        for phase in ("fc", "sr4a", "sr5"):
            html = (SKILL_DIR / "assets" / "body_templates" / (phase + ".html")).read_text(
                encoding="utf-8")
            self.assertIn("BR，<br>{{SPM}}", html)

    def test_real_template_styled_paragraph_preserves_break(self):
        source = "<p class=MsoNormal><span style='font-size:10pt'>BR，旧姓名</span></p>"
        rendered = render_report.styled_paragraph(source, ("BR，",), "BR，<br>兰林萧")
        self.assertIn("BR，<br>兰林萧", rendered)
        self.assertNotIn("BR，兰林萧", rendered)
        self.assertIn("font-size:10pt", rendered)


if __name__ == "__main__":
    unittest.main()
