# -*- coding: utf-8 -*-
"""查看指定 JIRA issue 的状态变更记录。

用法: python inspect_changelog.py B3F-868 [2026-09-09]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import requests
import urllib3

urllib3.disable_warnings()


def token() -> str:
    data = json.loads((Path.home() / ".codebuddy" / "mcp.json").read_text(encoding="utf-8"))
    return data["mcpServers"]["mcp-atlassian"]["env"]["JIRA_PERSONAL_TOKEN"]


def main() -> None:
    if len(sys.argv) < 2:
        print("usage: inspect_changelog.py ISSUE [YYYY-MM-DD]")
        return
    key = sys.argv[1]
    day = sys.argv[2] if len(sys.argv) > 2 else ""
    r = requests.get(
        "https://jira.tcl.com/rest/api/2/issue/%s" % key,
        headers={"Authorization": "Bearer %s" % token(), "Accept": "application/json"},
        params={"fields": "status,summary", "expand": "changelog"},
        verify=False,
        timeout=60,
    )
    r.raise_for_status()
    data = r.json()
    lines = ["%s | current=%s | %s" % (
        key, (data.get("fields", {}).get("status") or {}).get("name"),
        data.get("fields", {}).get("summary"))]
    histories = (data.get("changelog") or {}).get("histories", [])
    lines.append("histories=%d" % len(histories))
    for history in histories:
        created = history.get("created", "")
        if day and not created.startswith(day):
            continue
        for item in history.get("items", []):
            if str(item.get("field", "")).lower() == "status":
                lines.append("%s | %s(%s) -> %s(%s)" % (
                    created, item.get("fromString"), item.get("from"),
                    item.get("toString"), item.get("to")))
    sys.stdout.buffer.write(("\n".join(lines) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
