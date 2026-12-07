# -*- coding: utf-8 -*-
"""Step 0: 探测工作区现有资产。

1) 读取 项目FR&Defect历史进度.xlsx 的 sheet 名、表头、前若干行 -> output/xlsx_structure.txt
2) 用 Outlook COM 打开 日报模板/*.msg，导出 HTMLBody -> assets/templates/<phase>.html

用法: python inspect_assets.py
"""
from __future__ import annotations

import sys
from pathlib import Path

# 路径由文件位置推导，避免命令行传中文路径导致 GBK 乱码
SKILL_DIR = Path(__file__).resolve().parents[1]
WS_DIR = SKILL_DIR.parents[2]  # .../<workspace>/.codebuddy/skills/daily-report/scripts -> workspace
ASSETS_DIR = SKILL_DIR / "assets" / "templates"
OUT_DIR = SKILL_DIR / "output"

MSG_PHASE = {
    "fc": "项目FC软件日报.msg",
    "sr4a": "项目SR4A软件日报.msg",
    "sr5": "项目SR5软件日报.msg",
}


def log(msg: str) -> None:
    """只输出 ASCII 安全的摘要，避免 GBK 控制台 UnicodeEncodeError。"""
    try:
        sys.stdout.write(str(msg).encode("gbk", "replace").decode("gbk") + "\n")
    except Exception:
        sys.stdout.write("[log skipped]\n")


def dump_xlsx() -> None:
    try:
        from openpyxl import load_workbook
    except ImportError:
        (OUT_DIR / "xlsx_structure.txt").write_text(
            "openpyxl NOT INSTALLED: pip install openpyxl", encoding="utf-8"
        )
        log("openpyxl missing")
        return

    files = sorted([p for p in WS_DIR.glob("*.xlsx") if not p.name.startswith("~$")])
    if not files:
        log("no xlsx found")
        return

    lines = []
    for f in files:
        lines.append("=" * 80)
        lines.append("FILE: %s" % f.name)
        try:
            wb = load_workbook(f, data_only=True)
        except Exception as e:
            lines.append("  ERROR: %r" % e)
            continue
        for ws in wb.worksheets:
            lines.append("-" * 70)
            lines.append("SHEET: %s  dims=%s  max_row=%s  max_col=%s"
                         % (ws.title, ws.dimensions, ws.max_row, ws.max_column))
            for r in range(1, min(ws.max_row, 30) + 1):
                vals = []
                for c in range(1, min(ws.max_column, 20) + 1):
                    v = ws.cell(row=r, column=c).value
                    vals.append("" if v is None else str(v).replace("\n", "\\n"))
                lines.append("  R%02d: %s" % (r, " | ".join(vals)))
        wb.close()
        log("xlsx dumped: %s" % f.name)
    (OUT_DIR / "xlsx_structure.txt").write_text("\n".join(lines), encoding="utf-8")


def dump_msg() -> None:
    tpl_dir = None
    for cand in [WS_DIR / "日报模板", WS_DIR.parent / "6-项目日报推送skill" / "日报模板"]:
        if cand.exists():
            tpl_dir = cand
            break
    if tpl_dir is None:
        log("template dir not found")
        return

    try:
        import win32com.client as win32  # type: ignore
    except ImportError:
        log("pywin32 missing")
        (OUT_DIR / "msg_info.txt").write_text("pywin32 NOT INSTALLED: pip install pywin32",
                                              encoding="utf-8")
        return

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    outlook = win32.Dispatch("Outlook.Application")
    info = []
    for phase, fname in MSG_PHASE.items():
        p = tpl_dir / fname
        if not p.exists():
            info.append("%s: MISSING %s" % (phase, fname))
            continue
        try:
            item = outlook.Session.OpenSharedItem(str(p))
            subject = getattr(item, "Subject", "")
            html = getattr(item, "HTMLBody", "")
            (ASSETS_DIR / ("%s.html" % phase)).write_text(html or "", encoding="utf-8")
            info.append("%s: %s | html_len=%d | saved=%s.html"
                        % (phase, subject, len(html or ""), phase))
            try:
                item.Close(1)
            except Exception:
                pass
            log("msg ok: %s" % phase)
        except Exception as e:
            info.append("%s: ERROR %r" % (phase, e))
            log("msg error: %s" % phase)
    (OUT_DIR / "msg_info.txt").write_text("\n".join(info), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    dump_xlsx()
    dump_msg()
    log("DONE -> %s" % OUT_DIR)


if __name__ == "__main__":
    main()
