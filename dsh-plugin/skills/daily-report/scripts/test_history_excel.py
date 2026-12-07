# -*- coding: utf-8 -*-
"""History data.xlsx完整JSON镜像测试。"""
from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

import history_excel
import history_store


class HistoryExcelTest(unittest.TestCase):
    def record(self, day: str, project_key: str = "TEST", actual_fr: int = 0) -> dict:
        return history_store.make_record(
            project_name="测试项目", jira_key=project_key, day=date.fromisoformat(day),
            phase="SR4A",
            actual={"fr_developed": actual_fr, "fr_verified": 1,
                    "checklist_sw_completed": None, "checklist_val_completed": None,
                    "block_resolved": 0, "dsi": 600.5},
            plan={"fr_development": 10, "fr_verification": 10,
                  "checklist_sw": None, "checklist_val": None,
                  "block_resolution": 2, "dsi_reduction": 50},
            snapshot={"fr_total": 100, "fr_undeveloped": 20,
                      "fr_verified_total": 50, "checklist_total": None,
                      "checklist_sw_remaining": None, "checklist_val_remaining": None,
                      "block_remaining": 2, "dsi_gap": 56.5},
            source={"jira": "rest-changelog", "dsi": "get_project_dsi2"},
        )

    def test_initialise_creates_complete_headers(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "History data.xlsx"
            history_excel.initialise(path)
            wb = load_workbook(path)
            ws = wb["History Data"]
            headers = [ws.cell(row=1, column=i).value for i in range(1, len(history_excel.HEADERS) + 1)]
            self.assertEqual(history_excel.HEADERS, headers)
            self.assertEqual("A2", ws.freeze_panes)
            self.assertEqual(1, ws.max_row)
            wb.close()

    def test_upsert_preserves_zero_and_null(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "History data.xlsx"
            history_excel.upsert_record(path, self.record("2026-09-10", actual_fr=0))
            wb = load_workbook(path)
            ws = wb["History Data"]
            by_name = {ws.cell(1, c).value: ws.cell(2, c).value
                       for c in range(1, ws.max_column + 1)}
            self.assertEqual(0, by_name["实际完成FR数量"])
            self.assertIsNone(by_name["实际完成FC Checklist数量（SW)"])
            wb.close()

    def test_same_project_and_date_overwrites(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "History data.xlsx"
            history_excel.upsert_record(path, self.record("2026-09-10", actual_fr=1))
            history_excel.upsert_record(path, self.record("2026-09-10", actual_fr=2))
            wb = load_workbook(path)
            ws = wb["History Data"]
            self.assertEqual(2, ws.max_row)
            col = history_excel.HEADERS.index("实际完成FR数量") + 1
            self.assertEqual(2, ws.cell(2, col).value)
            wb.close()

    def test_prune_only_current_project_older_than_seven_days(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "History data.xlsx"
            history_excel.upsert_record(path, self.record("2026-09-03"))
            history_excel.upsert_record(path, self.record("2026-09-04"))
            history_excel.upsert_record(path, self.record("2026-09-03", "OTHER"))
            _, removed = history_excel.upsert_record(path, self.record("2026-09-10"), 7)
            self.assertEqual(1, removed)
            wb = load_workbook(path)
            ws = wb["History Data"]
            keys_dates = {(ws.cell(r, 3).value, ws.cell(r, 1).value)
                          for r in range(2, ws.max_row + 1)}
            self.assertIn(("TEST", "2026-09-04"), keys_dates)
            self.assertIn(("OTHER", "2026-09-03"), keys_dates)
            self.assertNotIn(("TEST", "2026-09-03"), keys_dates)
            wb.close()


if __name__ == "__main__":
    unittest.main()
