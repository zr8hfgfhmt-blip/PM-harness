# -*- coding: utf-8 -*-
"""三个日报不得生成“当前软件&测试重点HL风险项”段落。"""
from __future__ import annotations

import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]


class NoHlSectionTest(unittest.TestCase):
    def test_simple_templates_have_no_hl_placeholder(self):
        for phase in ("fc", "sr4a", "sr5"):
            html = (SKILL_DIR / "assets" / "body_templates" / (phase + ".html")).read_text(
                encoding="utf-8")
            self.assertNotIn("{{HL_RISK}}", html)
            self.assertNotIn("当前软件&测试重点HL风险项", html)

    def test_runtime_has_no_hl_generator(self):
        for name in ("daily_report.py", "render_report.py", "config_manager.py"):
            source = (SKILL_DIR / "scripts" / name).read_text(encoding="utf-8")
            self.assertNotIn("hl_risk", source.lower())
            self.assertNotIn("重点HL风险项", source)


if __name__ == "__main__":
    unittest.main()
