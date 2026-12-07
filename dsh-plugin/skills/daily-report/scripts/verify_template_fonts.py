# -*- coding: utf-8 -*-
"""逐单元格核验生成日报是否继承真实 .msg 模板的字体与字号。

用法:
  python verify_template_fonts.py --date 2026-09-09

输出:
  output/<date>/font_verification.txt
返回码:
  0 = 三个日报字体/字号签名全部匹配
  1 = 存在不匹配
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
TPL_DIR = SKILL_DIR / "assets" / "templates"
OUT_DIR = SKILL_DIR / "output"

STYLE_RE = re.compile(
    r"(?:font-size|mso-bidi-font-size|font-family)\s*:\s*[^;\"']+",
    re.I,
)
SIZE_ATTR_RE = re.compile(r"\bsize\s*=\s*[\"']?[^\s>\"']+", re.I)
CLASS_RE = re.compile(r"\bclass\s*=\s*(?:[\"']([^\"']+)[\"']|([^\s>]+))", re.I)


def strip_history(html: str) -> str:
    idx = html.find("发件人")
    if idx > 0:
        cut = max(html.rfind("<div", 0, idx), html.rfind("<p", 0, idx))
        return html[:cut] if cut > 0 else html[:idx]
    return html


def text(fragment: str) -> str:
    value = re.sub(r"<[^>]+>", "", fragment)
    return re.sub(r"\s+", " ", value.replace("&nbsp;", " ").replace("&amp;", "&")).strip()


def signature(fragment: str) -> Counter:
    items = [re.sub(r"\s+", "", x.lower()) for x in STYLE_RE.findall(fragment)]
    items += [re.sub(r"\s+", "", x.lower()) for x in SIZE_ATTR_RE.findall(fragment)]
    for m in CLASS_RE.finditer(fragment):
        classes = (m.group(1) or m.group(2) or "").split()
        items += ["class:" + x.lower() for x in classes]
    return Counter(items)


def gate_table(html: str) -> str:
    for table in re.findall(r"<table[^>]*>.*?</table>", html, re.S | re.I):
        if "门禁项" in text(table):
            return table
    return ""


def rows(table: str) -> list[str]:
    return re.findall(r"<tr[^>]*>.*?</tr>", table, re.S | re.I)


def cells(row: str) -> list[str]:
    return [m.group(0) for m in re.finditer(r"<t[dh][^>]*>.*?</t[dh]>", row, re.S | re.I)]


def original_row_for(generated_row: str, original_rows: list[str], used: set[int]) -> tuple[int, str] | None:
    gtext = text(generated_row)
    # 标题/日期/表头/细节行按语义定位；门禁行按门禁序号定位。
    if "目标每日进展" in gtext:
        key = "目标每日进展"
    elif "日期" in gtext and "负责人" in gtext:
        key = "负责人"
    elif "门禁项" in gtext and "当前实际值" in gtext:
        key = "门禁项"
    elif "细节状态" in gtext:
        key = "细节状态"
    else:
        m = re.search(r"门禁\s*(\d+)", gtext)
        key = "门禁%s" % m.group(1) if m else ""
    for i, row in enumerate(original_rows):
        if i in used:
            continue
        if key and key in text(row).replace(" ", ""):
            used.add(i)
            return i, row
    return None


def check_phase(phase: str, day: str) -> list[str]:
    source = strip_history((TPL_DIR / ("%s.html" % phase)).read_text(
        encoding="utf-8", errors="replace"))
    generated_path = OUT_DIR / day / ("%s_report.html" % phase.upper())
    if not generated_path.exists():
        return ["[%s] SKIP: 未生成 %s（可先运行 daily_report.py --phase %s）" % (
            phase.upper(), generated_path.name, phase.upper())]
    generated = generated_path.read_text(encoding="utf-8", errors="replace")
    src_rows = rows(gate_table(source))
    out_rows = rows(gate_table(generated))
    lines = ["[%s] source_rows=%d generated_rows=%d" % (
        phase.upper(), len(src_rows), len(out_rows))]
    errors = 0
    used: set[int] = set()
    for out_idx, out_row in enumerate(out_rows):
        match = original_row_for(out_row, src_rows, used)
        if not match:
            lines.append("  FAIL row %d: no source row match" % out_idx)
            errors += 1
            continue
        src_idx, src_row = match
        src_cells, out_cells = cells(src_row), cells(out_row)
        if len(src_cells) != len(out_cells):
            lines.append("  FAIL row %d <- %d: cells %d != %d" % (
                out_idx, src_idx, len(out_cells), len(src_cells)))
            errors += 1
            continue
        for col, (src_cell, out_cell) in enumerate(zip(src_cells, out_cells)):
            if not text(out_cell):
                # 主动清空的单元格必须去掉Word列表标签；字号/正文字体取源样式子集即可。
                lower = out_cell.lower()
                if any(x in lower for x in ("mso-list", "supportlists", "wingdings")):
                    lines.append("  FAIL row %d <- %d col %d: empty cell retains list markup" % (
                        out_idx, src_idx, col))
                    errors += 1
                    continue
                src_style = {k for k in signature(src_cell)
                             if k.startswith("font-size:") or k.startswith("mso-bidi-font-size:")}
                out_style = set(signature(out_cell))
                if src_style and not (src_style & out_style):
                    lines.append("  FAIL row %d <- %d col %d: empty cell lost font size" % (
                        out_idx, src_idx, col))
                    errors += 1
                continue
            if signature(src_cell) != signature(out_cell):
                lines.append("  FAIL row %d <- %d col %d: font signature differs" % (
                    out_idx, src_idx, col))
                lines.append("    source=%s" % dict(signature(src_cell)))
                lines.append("    output=%s" % dict(signature(out_cell)))
                errors += 1
    # 正文段落：新正文必须有字号/字体样式，不允许裸 p。
    before_table = generated.split("<table", 1)[0]
    body_ps = re.findall(r"<p\b[^>]*>.*?</p>", before_table, re.S | re.I)
    for i, paragraph in enumerate(body_ps[-3:]):
        if text(paragraph) and not signature(paragraph):
            lines.append("  FAIL body paragraph %d has no font signature" % i)
            errors += 1
    lines.append("  %s: font/style signatures %s" % (
        "PASS" if errors == 0 else "FAIL", "matched" if errors == 0 else "%d errors" % errors))
    return lines


def main() -> None:
    args = sys.argv[1:]
    day = args[args.index("--date") + 1] if "--date" in args else date.today().isoformat()
    all_lines = []
    for phase in ("fc", "sr4a", "sr5"):
        all_lines.extend(check_phase(phase, day))
    report = "\n".join(all_lines)
    out = OUT_DIR / day / "font_verification.txt"
    out.write_text(report, encoding="utf-8")
    sys.stdout.buffer.write((report + "\n").encode("utf-8"))
    if any("FAIL" in line for line in all_lines):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
