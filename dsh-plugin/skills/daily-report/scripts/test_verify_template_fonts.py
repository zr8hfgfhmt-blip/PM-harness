# -*- coding: utf-8 -*-
"""模板字体校验器健壮性测试。"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import verify_template_fonts


class VerifyTemplateFontsTest(unittest.TestCase):
    def test_missing_report_is_skipped_not_crashed(self):
        with tempfile.TemporaryDirectory() as root:
            verify_template_fonts.OUT_DIR = Path(root)
            lines = verify_template_fonts.check_phase("sr5", "2026-09-11")
            self.assertEqual(1, len(lines))
            self.assertIn("SKIP", lines[0])


if __name__ == "__main__":
    unittest.main()
