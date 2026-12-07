# -*- coding: utf-8 -*-
"""将权威JSON历史同步为History data.xlsx人工镜像。"""
from __future__ import annotations

import os
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

HEADERS = [
    "时间", "项目名称", "JIRA KEY", "日报阶段",
    "实际完成FR数量", "实际验证FR数量", "实际完成FC Checklist数量（SW)",
    "实际完成FC Checklist数量（VAL)", "实际解决Defect数量", "当日DSI",
    "计划完成FR数量", "计划验证FR数量", "计划Checklist数量（SW)",
    "计划Checklist数量（VAL)", "计划解决Defect数量", "计划消减DSI",
    "FR总数", "未开发FR数量", "已验证FR总数", "FC Checklist总数",
    "FC Checklist SW未完成数量", "FC Checklist VAL未完成数量",
    "未解决Block数量", "DSI Gap", "JIRA数据源", "DSI数据源",
    "记录时间", "Schema版本",
]

WIDTHS = {
    "时间": 14, "项目名称": 20, "JIRA KEY": 12, "日报阶段": 12,
    "JIRA数据源": 18, "DSI数据源": 22, "记录时间": 26,
}


def _new_book():
    wb = Workbook()
    ws = wb.active
    ws.title = "History Data"
    return wb


def _ensure_headers(ws) -> None:
    for col, header in enumerate(HEADERS, start=1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="4472C4")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[cell.column_letter].width = WIDTHS.get(header, 18)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = "A1:%s1" % ws.cell(row=1, column=len(HEADERS)).column_letter


def _drop_empty_rows(ws) -> int:
    rows = []
    for row in range(2, ws.max_row + 1):
        if all(ws.cell(row=row, column=col).value is None
               for col in range(1, max(ws.max_column, len(HEADERS)) + 1)):
            rows.append(row)
    for row in reversed(rows):
        ws.delete_rows(row)
    return len(rows)


def _parse_date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.replace("/", "-"))
        except ValueError:
            return None
    return None


def _row_values(record: dict) -> list:
    actual = record.get("actual") or {}
    plan = record.get("plan") or {}
    snapshot = record.get("snapshot") or {}
    source = record.get("source") or {}
    project = record.get("project") or {}
    return [
        record.get("date"), project.get("name"), project.get("jira_key"), record.get("phase"),
        actual.get("fr_developed"), actual.get("fr_verified"),
        actual.get("checklist_sw_completed"), actual.get("checklist_val_completed"),
        actual.get("block_resolved"), actual.get("dsi"),
        plan.get("fr_development"), plan.get("fr_verification"),
        plan.get("checklist_sw"), plan.get("checklist_val"),
        plan.get("block_resolution"), plan.get("dsi_reduction"),
        snapshot.get("fr_total"), snapshot.get("fr_undeveloped"),
        snapshot.get("fr_verified_total"), snapshot.get("checklist_total"),
        snapshot.get("checklist_sw_remaining"), snapshot.get("checklist_val_remaining"),
        snapshot.get("block_remaining"), snapshot.get("dsi_gap"),
        source.get("jira"), source.get("dsi"), record.get("recorded_at"),
        record.get("schema_version"),
    ]


def _find_row(ws, project_key: str, day: date) -> int | None:
    key_col = HEADERS.index("JIRA KEY") + 1
    date_col = HEADERS.index("时间") + 1
    for row in range(2, ws.max_row + 1):
        if str(ws.cell(row=row, column=key_col).value or "").upper() != project_key.upper():
            continue
        if _parse_date(ws.cell(row=row, column=date_col).value) == day:
            return row
    return None


def _prune_rows(ws, project_key: str, reference_day: date, retention_days: int) -> int:
    cutoff = reference_day - timedelta(days=retention_days - 1)
    key_col = HEADERS.index("JIRA KEY") + 1
    date_col = HEADERS.index("时间") + 1
    rows = []
    for row in range(2, ws.max_row + 1):
        if str(ws.cell(row=row, column=key_col).value or "").upper() != project_key.upper():
            continue
        row_day = _parse_date(ws.cell(row=row, column=date_col).value)
        if row_day is not None and row_day < cutoff:
            rows.append(row)
    for row in reversed(rows):
        ws.delete_rows(row)
    return len(rows)


def _atomic_save(wb, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.stem + "_", suffix=".xlsx", dir=str(path.parent))
    os.close(fd)
    try:
        wb.save(temp_name)
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def initialise(path: Path) -> Path:
    path = Path(path)
    wb = load_workbook(path) if path.exists() else _new_book()
    ws = wb.worksheets[0]
    ws.title = "History Data"
    _ensure_headers(ws)
    _drop_empty_rows(ws)
    _atomic_save(wb, path)
    wb.close()
    return path


def upsert_record(path: Path, record: dict, retention_days: int = 7) -> tuple[int, int]:
    """同步单条JSON记录；返回(写入行号, 删除过期行数)。"""
    if retention_days < 1:
        raise ValueError("retention_days must be >= 1")
    path = Path(path)
    wb = load_workbook(path) if path.exists() else _new_book()
    ws = wb.worksheets[0]
    ws.title = "History Data"
    _ensure_headers(ws)
    _drop_empty_rows(ws)
    project_key = record["project"]["jira_key"]
    day = date.fromisoformat(record["date"])
    row = _find_row(ws, project_key, day) or (ws.max_row + 1)
    for col, value in enumerate(_row_values(record), start=1):
        cell = ws.cell(row=row, column=col)
        cell.value = value
        cell.font = Font(name="Microsoft YaHei", size=10)
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    deleted = _prune_rows(ws, project_key, day, retention_days)
    _atomic_save(wb, path)
    wb.close()
    return row, deleted
