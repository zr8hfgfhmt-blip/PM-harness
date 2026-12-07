# -*- coding: utf-8 -*-
"""读取项目 DSI 值。

数据源: http://10.74.137.52:8000/get_project_dsi2/  (内网, 不能用 WebFetch, 只能 requests/curl)
取返回列表中 Jira_Full_Name / Project / project_key 命中 JIRA KEY 的那条的 DSI_Value。

用法:
  python fetch_dsi.py --project A3
  python fetch_dsi.py --project A3 --out ..\\output\\2026-09-09\\dsi.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import requests
import urllib3

urllib3.disable_warnings()

DSI_URL = "http://10.74.137.52:8000/get_project_dsi2/"
NAME_KEYS = ["Jira_Full_Name", "Jira_Key", "jira_key", "Project", "project_key",
             "Project_Key", "ProjectKey", "Key", "projectName", "Project_Name"]


def log(msg: str) -> None:
    try:
        sys.stdout.write(str(msg).encode("gbk", "replace").decode("gbk") + "\n")
    except Exception:
        sys.stdout.write("[log skipped]\n")


def fetch_all(url: str = DSI_URL, timeout: int = 60) -> list:
    r = requests.get(url, timeout=timeout)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict):
        for v in data.values():
            if isinstance(v, list):
                return v
        return [data]
    return data


def pick(items: list, jira_key: str) -> dict | None:
    key = (jira_key or "").strip().lower()
    if not key:
        return None
    for it in items:
        if not isinstance(it, dict):
            continue
        for k in NAME_KEYS:
            v = it.get(k)
            if isinstance(v, str) and v.strip().lower() == key:
                return it
    # 退而求其次: 包含匹配
    for it in items:
        if not isinstance(it, dict):
            continue
        for k in NAME_KEYS:
            v = it.get(k)
            if isinstance(v, str) and key in v.strip().lower():
                return it
    return None


def get_dsi(jira_key: str, url: str = DSI_URL) -> float | None:
    items = fetch_all(url)
    hit = pick(items, jira_key)
    if hit is None:
        return None
    val = hit.get("DSI_Value")
    if val is None:
        val = hit.get("DSI")
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def main() -> None:
    project = None
    out = None
    args = sys.argv[1:]
    if "--project" in args:
        project = args[args.index("--project") + 1]
    if "--out" in args:
        out = Path(args[args.index("--out") + 1])
    if not project:
        log("usage: fetch_dsi.py --project <JIRA_KEY> [--out file.json]")
        return
    try:
        items = fetch_all()
        hit = pick(items, project)
    except Exception as e:
        log("DSI FETCH ERROR: %r" % e)
        return
    if hit is None:
        log("DSI: project %s NOT FOUND (total=%d)" % (project, len(items)))
        return
    payload = {"project": project, "dsi": hit.get("DSI_Value"),
               "raw_keys": sorted(hit.keys())[:20]}
    log("DSI(%s) = %s" % (project, hit.get("DSI_Value")))
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
