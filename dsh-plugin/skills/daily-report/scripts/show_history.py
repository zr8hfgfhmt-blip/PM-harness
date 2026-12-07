# -*- coding: utf-8 -*-
"""查看已提交的JSON历史记录。

用法:
  python show_history.py                 # 列出所有项目的记录
  python show_history.py QDH             # 查看项目记录列表
  python show_history.py QDH 2026-09-14  # 查看指定日期完整记录
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import history_store


def main() -> None:
    args = sys.argv[1:]
    data_dir = history_store.DATA_DIR
    if not data_dir.exists():
        print("NO DATA DIR: %s" % data_dir)
        return
    if not args:
        for project_dir in sorted(data_dir.iterdir()):
            if not project_dir.is_dir():
                continue
            days = sorted(p.stem for p in project_dir.glob("????-??-??.json"))
            print("%s: %s" % (project_dir.name, ", ".join(days) or "(empty)"))
        return

    key = args[0]
    if len(args) == 1:
        days = sorted(p.stem for p in history_store.project_dir(key).glob("????-??-??.json"))
        print("%s: %s" % (key, ", ".join(days) or "(empty)"))
        return

    record = history_store.load(key, args[1])
    if record is None:
        print("NOT FOUND: %s %s" % (key, args[1]))
        return
    sys.stdout.buffer.write(
        (json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
