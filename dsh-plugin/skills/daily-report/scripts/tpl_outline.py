# -*- coding: utf-8 -*-
"""查看邮件模板骨架的文字结构/统计，辅助确认表格行列。

用法:
  python tpl_outline.py fc            # 输出 fc 模板的文字骨架
  python tpl_outline.py sr5 --stats   # 只输出统计信息
  python tpl_outline.py fc --max 3000 # 限制文字输出长度
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
TPL_DIR = SKILL_DIR / "assets" / "templates"


def stats(html: str) -> str:
    tables = len(re.findall(r"<table", html, re.I))
    trs = len(re.findall(r"<tr", html, re.I))
    cells = len(re.findall(r"<t[dh]", html, re.I))
    styles = [len(s) for s in re.findall(r"<style[^>]*>.*?</style>", html, re.I | re.S)]
    return "len=%d tables=%d tr=%d cells=%d style_blocks=%s" % (
        len(html), tables, trs, cells, styles[:8])


def outline(html: str) -> str:
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.I | re.S)
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.I)
    t = re.sub(r"</t[dhr]>", "\t", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"&nbsp;", " ", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    return t.strip()


def main() -> None:
    if len(sys.argv) < 2:
        print("usage: tpl_outline.py <phase> [--stats] [--max N]")
        return
    phase = sys.argv[1]
    only_stats = "--stats" in sys.argv
    if phase.endswith(".html") or "/" in phase or "\\" in phase:
        p = Path(phase)
        if not p.is_absolute():
            p = (Path.cwd() / p).resolve()
        if not p.exists():
            print("NOT FOUND: %s" % p)
            return
        html = p.read_text(encoding="utf-8", errors="replace")
        print(stats(html))
        if not only_stats:
            sys.stdout.buffer.write(("\n---- TEXT ----\n" + outline(html)[:4000]).encode("utf-8"))
        return
    max_chars = 4000
    if "--max" in sys.argv:
        max_chars = int(sys.argv[sys.argv.index("--max") + 1])

    p = TPL_DIR / ("%s.skeleton.html" % phase)
    if not p.exists():
        p = TPL_DIR / ("%s.html" % phase)
    if not p.exists():
        print("NOT FOUND: %s" % p)
        return
    html = p.read_text(encoding="utf-8", errors="replace")
    print(stats(html))
    if not only_stats:
        text = outline(html)
        sys.stdout.buffer.write(("\n---- TEXT OUTLINE ----\n" + text[:max_chars]).encode("utf-8"))


if __name__ == "__main__":
    main()
