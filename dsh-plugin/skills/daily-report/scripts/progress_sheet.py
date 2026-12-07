# -*- coding: utf-8 -*-
"""项目 FR&Defect 历史进度表读写。

保留原有 7 列不变，向后追加 5 列计划值（供计划滚动使用）:
  时间 | 实际完成FR数量 | 实际验证FR数量 | 实际完成FC Checklist数量（SW) |
  实际完成FC Checklist数量（VAL) | 实际解决Defect数量 | 当日DSI |
  计划完成FR数量 | 计划验证FR数量 | 计划Checklist数量 | 计划解决Defect数量 | 计划消减DSI

同一天重复写入 = 覆盖（不会新增重复行）。
用法:
  python progress_sheet.py --show
  python progress_sheet.py --read 2026-09-09
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook

SKILL_DIR = Path(__file__).resolve().parents[1]
WS_DIR = SKILL_DIR.parents[2]

BASE_HEADERS = ["时间", "实际完成FR数量", "实际验证FR数量",
                "实际完成FC Checklist数量（SW)", "实际完成FC Checklist数量（VAL)",
                "实际解决Defect数量", "当日DSI"]
EXTRA_HEADERS = ["项目", "计划完成FR数量", "计划验证FR数量", "计划Checklist数量",
                 "计划Checklist数量（SW)", "计划Checklist数量（VAL)",
                 "计划解决Defect数量", "计划消减DSI"]
ALL_HEADERS = BASE_HEADERS + EXTRA_HEADERS

DEFAULT_XLSX = "项目FR&Defect历史进度.xlsx"


def log(msg: str) -> None:
    try:
        sys.stdout.write(str(msg).encode("gbk", "replace").decode("gbk") + "\n")
    except Exception:
        sys.stdout.write("[log skipped]\n")


def find_xlsx(name: str = DEFAULT_XLSX) -> Path | None:
    for base in [WS_DIR, WS_DIR.parent / "6-项目日报推送skill"]:
        p = base / name
        if p.exists():
            return p
    return None


def _create(path: Path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    for i, h in enumerate(ALL_HEADERS, start=1):
        ws.cell(row=1, column=i, value=h)
    wb.save(path)
    wb.close()
    return load_workbook(path), path


def open_sheet(path: Path | None = None):
    if path is not None:
        path = Path(path)
        if not path.exists():
            return _create(path)
        return load_workbook(path), path
    found = find_xlsx()
    if found is None:
        return _create(WS_DIR / DEFAULT_XLSX)
    return load_workbook(found), found


def ensure_headers(ws) -> None:
    for i, h in enumerate(ALL_HEADERS, start=1):
        cur = ws.cell(row=1, column=i).value
        if cur != h:
            ws.cell(row=1, column=i, value=h)


def parse_date(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if not isinstance(v, str):
        return None
    s = v.strip().replace("年", "-").replace("月", "-").replace("日", "")
    s = s.replace("/", "-").replace(".", "-")
    if "XXXX" in s or not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _rows(ws):
    for r in range(2, ws.max_row + 1):
        d = parse_date(ws.cell(row=r, column=1).value)
        if d is None:
            continue
        yield r, d


def find_row(ws, d: date, project: str | None = None) -> int | None:
    for r, rd in _rows(ws):
        if rd != d:
            continue
        if project and (ws.cell(row=r, column=ALL_HEADERS.index("项目") + 1).value
                        or "").strip().upper() != project.upper():
            continue
        return r
    return None


def read_row(ws, d: date, project: str | None = None) -> dict | None:
    r = find_row(ws, d, project)
    if r is None:
        return None
    return read_row_at(ws, r)


def read_row_at(ws, r: int) -> dict:
    out = {}
    for i, h in enumerate(ALL_HEADERS, start=1):
        out[h] = ws.cell(row=r, column=i).value
    return out


def prev_row(ws, d: date, project: str | None = None):
    """返回严格早于 d 的最近一行 (row_idx, dict)，可按项目过滤。"""
    best = None
    for r, rd in _rows(ws):
        if rd >= d:
            continue
        if project and (ws.cell(row=r, column=ALL_HEADERS.index("项目") + 1).value
                        or "").strip().upper() != project.upper():
            continue
        if best is None or rd > best[1]:
            best = (r, rd)
    if best is None:
        return None, None
    return best[0], read_row_at(ws, best[0])


def upsert(ws, d: date, values: dict) -> int:
    """按日期写入（存在则覆盖，否则追加）。values 的键是列名。"""
    ensure_headers(ws)
    r = find_row(ws, d)
    if r is None:
        r = ws.max_row + 1
        ws.cell(row=r, column=1, value=d.strftime("%Y/%m/%d"))
    for h, v in values.items():
        if h not in ALL_HEADERS:
            continue
        # 必须显式赋值；ws.cell(..., value=None) 不会清除已有单元格内容。
        ws.cell(row=r, column=ALL_HEADERS.index(h) + 1).value = v
    return r


def main() -> None:
    args = sys.argv[1:]
    wb, path = open_sheet()
    ws = wb.worksheets[0]
    ensure_headers(ws)
    if "--show" in args:
        log("FILE: %s" % path)
        for r in range(1, ws.max_row + 1):
            vals = []
            for c in range(1, len(ALL_HEADERS) + 1):
                v = ws.cell(row=r, column=c).value
                vals.append("" if v is None else str(v))
            log("  R%02d: %s" % (r, " | ".join(vals)))
    if "--read" in args:
        d = parse_date(args[args.index("--read") + 1])
        row = read_row(ws, d) if d else None
        log(json.dumps(row, ensure_ascii=False, default=str))
    if "--show" in args or "--read" in args:
        wb.close()
        return
    log("usage: progress_sheet.py --show | --read YYYY-MM-DD")


if __name__ == "__main__":
    main()
