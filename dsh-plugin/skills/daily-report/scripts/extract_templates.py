# -*- coding: utf-8 -*-
"""把 日报模板/*.msg 的邮件正文导出为 HTML 模板。

产物:
  assets/templates/<phase>.html          原始 HTMLBody
  assets/templates/<phase>.skeleton.html 去掉 base64 内嵌图片的骨架（便于查看/复用表格结构）

用法:
  python extract_templates.py                 # 导出全部
  python extract_templates.py --phase fc      # 只导 FC
  python extract_templates.py --msg-dir <dir> # 指定 .msg 目录
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
WS_DIR = SKILL_DIR.parents[2]
ASSETS_DIR = SKILL_DIR / "assets" / "templates"
OUT_DIR = SKILL_DIR / "output"

MSG_PHASE = {
    "fc": "项目FC软件日报.msg",
    "sr4a": "项目SR4A软件日报.msg",
    "sr5": "项目SR5软件日报.msg",
}

IMG_RE = re.compile(r"<img[^>]*>", re.I)
VML_RE = re.compile(r"<(v:|o:|w:)[^>]*>.*?</\1[^>]*>|<(v:|o:|w:)[^>]*/>", re.I | re.S)
BASE64_RE = re.compile(r"data:image/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=\s]+")


def log(msg: str) -> None:
    try:
        sys.stdout.write(str(msg).encode("gbk", "replace").decode("gbk") + "\n")
    except Exception:
        sys.stdout.write("[log skipped]\n")


def find_msg_dir(user_dir: str | None) -> Path | None:
    if user_dir:
        p = Path(user_dir)
        return p if p.exists() else None
    for cand in [WS_DIR / "日报模板", WS_DIR.parent / "6-项目日报推送skill" / "日报模板"]:
        if cand.exists():
            return cand
    return None


def to_skeleton(html: str) -> str:
    s = VML_RE.sub("", html)
    s = BASE64_RE.sub("", s)
    s = IMG_RE.sub("", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s


def main() -> None:
    phase_arg = None
    msg_dir_arg = None
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if a == "--phase" and i + 1 < len(args):
            phase_arg = args[i + 1].lower()
        if a == "--msg-dir" and i + 1 < len(args):
            msg_dir_arg = args[i + 1]

    msg_dir = find_msg_dir(msg_dir_arg)
    if msg_dir is None:
        log("template dir not found")
        return

    try:
        import win32com.client as win32  # type: ignore
    except ImportError:
        log("pywin32 NOT INSTALLED: pip install pywin32")
        return

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    outlook = win32.Dispatch("Outlook.Application")
    info = []
    for phase, fname in MSG_PHASE.items():
        if phase_arg and phase != phase_arg:
            continue
        p = msg_dir / fname
        if not p.exists():
            info.append("%s: MISSING %s" % (phase, fname))
            continue
        try:
            item = outlook.Session.OpenSharedItem(str(p))
            subject = getattr(item, "Subject", "")
            html = getattr(item, "HTMLBody", "") or ""
            (ASSETS_DIR / ("%s.html" % phase)).write_text(html, encoding="utf-8")
            sk = to_skeleton(html)
            (ASSETS_DIR / ("%s.skeleton.html" % phase)).write_text(sk, encoding="utf-8")
            info.append("%s: %s | raw=%d | skeleton=%d" % (phase, subject, len(html), len(sk)))
            try:
                item.Close(1)
            except Exception:
                pass
            log("exported %s (skeleton %d chars)" % (phase, len(sk)))
        except Exception as e:
            info.append("%s: ERROR %r" % (phase, e))
            log("error %s" % phase)
    (OUT_DIR / "templates_info.txt").write_text("\n".join(info), encoding="utf-8")
    log("DONE")


if __name__ == "__main__":
    main()
