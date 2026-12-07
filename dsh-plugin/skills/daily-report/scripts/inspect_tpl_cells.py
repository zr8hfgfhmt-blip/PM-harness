# -*- coding: utf-8 -*-
"""分析 .msg 导出的真实邮件模板的表格/单元格结构，供渲染器定位门禁行。

用法: python inspect_tpl_cells.py [fc|sr4a|sr5]
输出: output/tpl_cells_<phase>.txt
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
TPL_DIR = SKILL_DIR / "assets" / "templates"
OUT_DIR = SKILL_DIR / "output"


def strip_history(html: str) -> str:
    """截断 Outlook 转发/回复链，只保留最新一封正文。"""
    idx = html.find("发件人")
    if idx > 0:
        cut = max(html.rfind("<div", 0, idx), html.rfind("<p", 0, idx))
        if cut > 0:
            return html[:cut]
        return html[:idx]
    return html


def cell_text(inner: str) -> str:
    t = re.sub(r"<[^>]+>", "", inner)
    t = t.replace("&nbsp;", " ").replace("&amp;", "&")
    return re.sub(r"\s+", " ", t).strip()


def main() -> None:
    phases = [a for a in sys.argv[1:] if a in ("fc", "sr4a", "sr5")] or ["fc", "sr4a", "sr5"]
    for phase in phases:
        p = TPL_DIR / ("%s.html" % phase)
        if not p.exists():
            print("MISSING %s" % p)
            continue
        raw = p.read_text(encoding="utf-8", errors="replace")
        body = strip_history(raw)
        lines = ["PHASE=%s raw=%d after_strip=%d" % (phase, len(raw), len(body))]
        tables = re.findall(r"<table[^>]*>.*?</table>", body, re.S | re.I)
        lines.append("tables=%d" % len(tables))
        for ti, tb in enumerate(tables):
            rows = re.findall(r"<tr[^>]*>.*?</tr>", tb, re.S | re.I)
            txt = cell_text(tb)
            if "门禁" not in txt and "目标" not in txt:
                continue
            lines.append("== TABLE %d rows=%d ==" % (ti, len(rows)))
            for ri, rw in enumerate(rows):
                cells = re.findall(r"(<t[dh][^>]*>)(.*?)(</t[dh]>)", rw, re.S | re.I)
                preview = " || ".join(cell_text(c[1])[:26] for c in cells)
                lines.append("  R%02d n=%d: %s" % (ri, len(cells), preview))
        # 正文开头与段落（替换日期/负责人用）
        head = cell_text(body)[:600]
        lines.append("---- HEAD TEXT ----")
        lines.append(head)
        out = OUT_DIR / ("tpl_cells_%s.txt" % phase)
        out.write_text("\n".join(lines), encoding="utf-8")
        print("WROTE %s" % out)


if __name__ == "__main__":
    main()
