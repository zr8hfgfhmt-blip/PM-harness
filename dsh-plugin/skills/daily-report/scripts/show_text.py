# -*- coding: utf-8 -*-
"""按 UTF-8 读取文本文件并按 UTF-8 字节输出到 stdout（绕开 GBK 控制台编码问题）。

用法: python show_text.py <file> [max_chars]
"""
from __future__ import annotations

import sys
from pathlib import Path


def main() -> None:
    if len(sys.argv) < 2:
        sys.stdout.buffer.write(b"usage: show_text.py <file> [max_chars]\n")
        return
    p = Path(sys.argv[1])
    if not p.exists():
        sys.stdout.buffer.write(("NOT FOUND: %s" % p).encode("utf-8"))
        return
    text = p.read_text(encoding="utf-8", errors="replace")
    if len(sys.argv) > 2:
        text = text[: int(sys.argv[2])]
    sys.stdout.buffer.write(text.encode("utf-8", errors="replace"))


if __name__ == "__main__":
    main()
