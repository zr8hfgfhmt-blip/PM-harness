# -*- coding: utf-8 -*-
"""项目日报 JSON 历史存储（程序权威数据源）。

正式记录路径:
  data/<JIRA_KEY>/<YYYY-MM-DD>.json
同日覆盖备份:
  data/<JIRA_KEY>/revisions/<YYYY-MM-DD>_<timestamp>.json

写入使用同目录临时文件 + os.replace 原子提交，避免中途损坏。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from datetime import date, datetime, timezone, timedelta
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = SKILL_DIR / "data"
SCHEMA_VERSION = 1
CST = timezone(timedelta(hours=8))


def safe_project_key(value: str) -> str:
    """将项目标识转为安全目录名；保留中文、英文、数字、点、横线、下划线。"""
    cleaned = re.sub(r"[^0-9A-Za-z_.\-\u4e00-\u9fff]", "_", str(value).strip())
    return cleaned or "UNKNOWN"


def project_dir(project_key: str, data_dir: Path | None = None) -> Path:
    return (data_dir or DATA_DIR) / safe_project_key(project_key)


def record_path(project_key: str, day: date | str,
                data_dir: Path | None = None) -> Path:
    day_text = day.isoformat() if isinstance(day, date) else str(day)
    return project_dir(project_key, data_dir) / (day_text + ".json")


def load(project_key: str, day: date | str,
         data_dir: Path | None = None) -> dict | None:
    path = record_path(project_key, day, data_dir)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def list_records(project_key: str, before: date | None = None,
                 data_dir: Path | None = None) -> list[tuple[date, dict]]:
    base = project_dir(project_key, data_dir)
    result = []
    if not base.exists():
        return result
    for path in base.glob("????-??-??.json"):
        try:
            record_day = date.fromisoformat(path.stem)
            if before is not None and record_day >= before:
                continue
            result.append((record_day, json.loads(path.read_text(encoding="utf-8"))))
        except (ValueError, json.JSONDecodeError):
            continue
    return sorted(result, key=lambda item: item[0], reverse=True)


def previous(project_key: str, before: date, offset: int = 0,
             data_dir: Path | None = None) -> dict | None:
    records = list_records(project_key, before, data_dir)
    return records[offset][1] if offset < len(records) else None


def prune(project_key: str, reference_day: date, retention_days: int = 7,
          data_dir: Path | None = None) -> list[Path]:
    """删除当前项目7天窗口之外的正式记录及修订备份。

    窗口包含 reference_day 当天，例如 reference_day=9/10 时保留9/4~9/10。
    未来日期不删除；文件名不符合严格日期格式的JSON也不删除。
    """
    if retention_days < 1:
        raise ValueError("retention_days must be >= 1")
    base = project_dir(project_key, data_dir)
    if not base.exists():
        return []
    cutoff = reference_day - timedelta(days=retention_days - 1)
    deleted: list[Path] = []

    for path in base.glob("????-??-??.json"):
        try:
            record_day = date.fromisoformat(path.stem)
        except ValueError:
            continue
        if record_day < cutoff:
            path.unlink()
            deleted.append(path)

    revisions = base / "revisions"
    if revisions.exists():
        pattern = re.compile(
            r"^(\d{4}-\d{2}-\d{2})_\d{8}T\d{12}\.json$")
        for path in revisions.glob("*.json"):
            match = pattern.fullmatch(path.name)
            if not match:
                continue
            try:
                record_day = date.fromisoformat(match.group(1))
            except ValueError:
                continue
            if record_day < cutoff:
                path.unlink()
                deleted.append(path)
    return deleted


def validate(record: dict) -> None:
    required = ["schema_version", "project", "date", "phase", "actual", "plan",
                "snapshot", "source", "recorded_at"]
    missing = [key for key in required if key not in record]
    if missing:
        raise ValueError("history record missing fields: %s" % ", ".join(missing))
    date.fromisoformat(str(record["date"]))
    if not (record.get("project") or {}).get("jira_key"):
        raise ValueError("history record missing project.jira_key")


def _backup_existing(path: Path) -> Path | None:
    if not path.exists():
        return None
    revision_dir = path.parent / "revisions"
    revision_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(CST).strftime("%Y%m%dT%H%M%S%f")
    backup = revision_dir / (path.stem + "_" + stamp + ".json")
    shutil.copy2(path, backup)
    return backup


def commit(record: dict, data_dir: Path | None = None) -> tuple[Path, Path | None]:
    """原子提交正式记录；返回 (正式路径, 覆盖前备份路径)。"""
    validate(record)
    key = record["project"]["jira_key"]
    path = record_path(key, record["date"], data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    backup = _backup_existing(path)
    content = json.dumps(record, ensure_ascii=False, indent=2) + "\n"
    fd, temp_name = tempfile.mkstemp(prefix=path.stem + "_", suffix=".tmp",
                                     dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    return path, backup


def make_record(*, project_name: str, jira_key: str, day: date, phase: str,
                actual: dict, plan: dict, snapshot: dict, source: dict) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "project": {"name": project_name, "jira_key": jira_key},
        "date": day.isoformat(),
        "phase": phase,
        "actual": actual,
        "plan": plan,
        "snapshot": snapshot,
        "source": source,
        "recorded_at": datetime.now(CST).isoformat(timespec="seconds"),
    }
