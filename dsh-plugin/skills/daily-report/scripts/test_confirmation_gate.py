# -*- coding: utf-8 -*-
"""每次执行前必须本轮确认完整项目参数。"""
from __future__ import annotations

import contextlib
import io
import sys
import unittest
from unittest.mock import patch

import config_manager
import daily_report


class ConfirmationGateTest(unittest.TestCase):
    CFG = {
        "project_name": "测试项目", "project_short": "测试", "jira_key": "TEST",
        "to": ["a@example.com"], "cc": [],
        "milestones": {"FC": "2026-09-01", "SR4A": "2026-09-30", "SR5": "2026-11-01"},
        "spm": "SPM", "vpm": "VPM",
        "plans": {"fr_dev": 10, "fr_verify": 10, "checklist": 25,
                  "defect_fc": 20, "defect_sr4a": 20, "defect_sr5": 20,
                  "dsi_reduce": 50},
        "exclude_labels": ["DSI-Excepted"],
    }

    def test_confirmation_text_contains_all_required_parameters(self):
        text = config_manager.confirmation_text(self.CFG)
        for expected in ("收件人：a@example.com", "抄送：无", "项目名称：测试项目",
                         "JIRA KEY：TEST", "FC：2026-09-01", "SR4A：2026-09-30",
                         "SR5：2026-11-01", "SPM：SPM", "VPM：VPM",
                         "完成FR：10", "验证FR：10", "FC Checklist：25",
                         "解决Defect（FC/SR4A/SR5）：20/20/20", "消减DSI：50",
                         "排除标签：DSI-Excepted"):
            self.assertIn(expected, text)

    @patch.object(daily_report.config_manager, "load", return_value=CFG)
    @patch.object(daily_report.config_manager, "missing", return_value=[])
    @patch.object(daily_report, "collect_metrics")
    def test_without_confirmed_exits_before_fetch(self, fetch_mock, _missing, _load):
        with patch.object(sys, "argv", ["daily_report.py", "--project", "TEST"]):
            with self.assertRaises(SystemExit) as raised:
                daily_report.main()
        self.assertEqual(4, raised.exception.code)
        fetch_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
