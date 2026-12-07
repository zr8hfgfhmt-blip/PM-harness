# -*- coding: utf-8 -*-
"""JQL 构造与本地标签过滤测试。"""
from __future__ import annotations

import unittest

import fetch_jira


class LabelFilterTest(unittest.TestCase):
    def setUp(self):
        self.cfg = {
            "jira_key": "QDH",
            "exclude_labels": ["DSI-Excepted"],
            "issue_types": {"fr": "FR", "checklist": "FC Checklist", "defect": "Defect"},
            "status_ids": {"deleted": 11772, "postponed": 10528, "rejected": 10103,
                           "assigned": 10531, "opened": 11767, "resolve": 11768},
        }

    def test_variant_labels_are_excluded_by_substring(self):
        cases = {
            "DSI-Excepted": True,
            "DSI-Excepted(Continuous_maintenance)": True,
            "DSI-Excepted-XXX": True,
            "dsi-excepted": True,
            "云诊-成功": False,
            None: False,
        }
        for label, expected in cases.items():
            self.assertEqual(expected, fetch_jira.is_excluded([label], self.cfg), label)

    def test_empty_config_has_no_exclusion(self):
        self.assertFalse(fetch_jira.is_excluded(["DSI-Excepted"], {}))
        self.assertFalse(fetch_jira.is_excluded(["DSI-Excepted"], {"exclude_labels": []}))

    def test_keep_issues_filters_and_preserves_order(self):
        issues = [
            {"key": "A", "fields": {"labels": ["DSI-Excepted(Continuous_maintenance)"]}},
            {"key": "B", "fields": {"labels": []}},
            {"key": "C", "fields": {}},
        ]
        kept = fetch_jira.keep_issues(issues, self.cfg)
        self.assertEqual(["B", "C"], [i["key"] for i in kept])

    def test_jql_has_no_label_clause(self):
        # 过滤在 REST 拉取后本地执行，JQL 层不得出现 labels 子句。
        jqls = fetch_jira.build_jqls(self.cfg, "SR5", "2026-09-15")
        for name, jql in jqls.items():
            self.assertNotIn("labels", jql, name)

    def test_changelog_candidate_inherits_phase_and_no_current_status(self):
        jqls = fetch_jira.build_jqls(self.cfg, "SR5", "2026-09-15")
        self.assertIn("(cf[11518] ~ TA OR cf[11518] ~ SR5)", jqls["block_solved_today"])
        self.assertNotIn("AND status IN", jqls["block_solved_today"])


if __name__ == "__main__":
    unittest.main()
