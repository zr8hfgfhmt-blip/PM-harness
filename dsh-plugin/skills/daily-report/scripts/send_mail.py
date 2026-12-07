# -*- coding: utf-8 -*-
"""用本机 Outlook 创建日报邮件（默认只 Display，绝不自动发送）。

用法:
  python send_mail.py --to a@b.com --cc c@d.com --subject-file subj.txt --html body.html
  python send_mail.py ... --send        # 确认无误后显式要求自动发送
"""
from __future__ import annotations

import sys
from pathlib import Path


def log(msg: str) -> None:
    try:
        sys.stdout.write(str(msg).encode("gbk", "replace").decode("gbk") + "\n")
    except Exception:
        sys.stdout.write("[log skipped]\n")


def create_mail(to: list[str], cc: list[str], subject: str, html: str,
                auto_send: bool = False, attachments: list[str] | None = None) -> None:
    import win32com.client as win32  # type: ignore

    outlook = win32.Dispatch("Outlook.Application")
    mail = outlook.CreateItem(0)
    mail.To = ";".join(to)
    if cc:
        mail.CC = ";".join(cc)
    mail.Subject = subject
    mail.HTMLBody = html
    for att in attachments or []:
        if Path(att).exists():
            mail.Attachments.Add(str(Path(att).resolve()))
    mail.Display(False)
    if auto_send:
        mail.Send()
        log("MAIL SENT")
    else:
        log("MAIL DISPLAYED (not sent)")


def main() -> None:
    args = sys.argv[1:]
    if "--html" not in args or "--to" not in args:
        log("usage: send_mail.py --to <a;b> [--cc <c;d>] --subject-file <f> "
            "--html <file> [--send]")
        return

    def val(flag: str, default: str = "") -> str:
        return args[args.index(flag) + 1] if flag in args else default

    to = [x.strip() for x in val("--to").replace(",", ";").split(";") if x.strip()]
    cc = [x.strip() for x in val("--cc").replace(",", ";").split(";") if x.strip()]
    subj = val("--subject")
    sf = val("--subject-file")
    if sf and Path(sf).exists():
        subj = Path(sf).read_text(encoding="utf-8").strip()
    html = Path(val("--html")).read_text(encoding="utf-8")
    create_mail(to, cc, subj, html, auto_send="--send" in args)


if __name__ == "__main__":
    main()
