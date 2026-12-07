# -*- coding: utf-8 -*-
"""JSON历史存储测试。"""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

import history_store


class HistoryStoreTest(unittest.TestCase):
    def make(self, day: str, actual_fr: int = 0) -> dict:
        return history_store.make_record(
            project_name="测试项目", jira_key="TEST", day=date.fromisoformat(day),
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

    def test_atomic_commit_and_load(self):
        with tempfile.TemporaryDirectory() as root:
            path, backup = history_store.commit(self.make("2026-09-09"), Path(root))
            self.assertTrue(path.exists())
            self.assertIsNone(backup)
            self.assertFalse(list(path.parent.glob("*.tmp")))
            loaded = history_store.load("TEST", "2026-09-09", Path(root))
            self.assertEqual(10, loaded["plan"]["fr_development"])

    def test_overwrite_creates_revision(self):
        with tempfile.TemporaryDirectory() as root:
            history_store.commit(self.make("2026-09-09", 1), Path(root))
            path, backup = history_store.commit(self.make("2026-09-09", 2), Path(root))
            self.assertIsNotNone(backup)
            self.assertTrue(backup.exists())
            old = json.loads(backup.read_text(encoding="utf-8"))
            new = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(1, old["actual"]["fr_developed"])
            self.assertEqual(2, new["actual"]["fr_developed"])

    def test_previous_records(self):
        with tempfile.TemporaryDirectory() as root:
            data_dir = Path(root)
            for day, actual in [("2026-09-07", 1), ("2026-09-08", 2), ("2026-09-09", 3)]:
                history_store.commit(self.make(day, actual), data_dir)
            prev = history_store.previous("TEST", date(2026, 9, 10), 0, data_dir)
            prev2 = history_store.previous("TEST", date(2026, 9, 10), 1, data_dir)
            self.assertEqual(3, prev["actual"]["fr_developed"])
            self.assertEqual(2, prev2["actual"]["fr_developed"])

    def test_zero_and_null_are_distinct(self):
        with tempfile.TemporaryDirectory() as root:
            history_store.commit(self.make("2026-09-09", 0), Path(root))
            loaded = history_store.load("TEST", "2026-09-09", Path(root))
            self.assertEqual(0, loaded["actual"]["fr_developed"])
            self.assertIsNone(loaded["actual"]["checklist_sw_completed"])

    def test_prune_keeps_exactly_seven_day_window(self):
        with tempfile.TemporaryDirectory() as root:
            data_dir = Path(root)
            for day in ("2026-09-02", "2026-09-03", "2026-09-04", "2026-09-10",
                        "2026-09-11"):
                history_store.commit(self.make(day), data_dir)
            deleted = history_store.prune("TEST", date(2026, 9, 10), 7, data_dir)
            self.assertEqual({"2026-09-02.json", "2026-09-03.json"},
                             {path.name for path in deleted})
            self.assertIsNotNone(history_store.load("TEST", "2026-09-04", data_dir))
            self.assertIsNotNone(history_store.load("TEST", "2026-09-10", data_dir))
            self.assertIsNotNone(history_store.load("TEST", "2026-09-11", data_dir))

    def test_prune_deletes_old_revisions_only(self):
        with tempfile.TemporaryDirectory() as root:
            data_dir = Path(root)
            base = history_store.project_dir("TEST", data_dir)
            revisions = base / "revisions"
            revisions.mkdir(parents=True)
            old = revisions / "2026-09-03_20260910T100000123456.json"
            keep = revisions / "2026-09-04_20260910T100000123456.json"
            unknown = revisions / "manual-backup.json"
            for path in (old, keep, unknown):
                path.write_text("{}", encoding="utf-8")
            deleted = history_store.prune("TEST", date(2026, 9, 10), 7, data_dir)
            self.assertIn(old, deleted)
            self.assertFalse(old.exists())
            self.assertTrue(keep.exists())
            self.assertTrue(unknown.exists())

    def test_prune_does_not_touch_other_project(self):
        with tempfile.TemporaryDirectory() as root:
            data_dir = Path(root)
            history_store.commit(self.make("2026-09-01"), data_dir)
            other = self.make("2026-09-01")
            other["project"]["jira_key"] = "OTHER"
            history_store.commit(other, data_dir)
            history_store.prune("TEST", date(2026, 9, 10), 7, data_dir)
            self.assertIsNotNone(history_store.load("OTHER", "2026-09-01", data_dir))

    def test_prune_rejects_invalid_retention(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                history_store.prune("TEST", date(2026, 9, 10), 0, Path(root))


if __name__ == "__main__":
    unittest.main()
