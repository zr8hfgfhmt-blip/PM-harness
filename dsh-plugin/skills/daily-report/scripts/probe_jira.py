# -*- coding: utf-8 -*-
"""Step 0: 探测 JIRA 元数据，生成字段/状态映射快照。

解决三个必须实测的不确定项:
  1) main CEA Comment / additional CEA comment 对应的 customfield id
  2) FR / FC Checklist / Defect 在本项目里的 issuetype 名称
  3) 状态名 -> status id 映射（JQL 中中文/保留词状态名要用 id）

用法:
  python probe_jira.py --list-projects A03        # 按关键字找项目 KEY
  python probe_jira.py --project A03              # 输出该项目的 issue 类型与状态映射
  python probe_jira.py --fields                   # 输出含 CEA/Block/模块 等关键字的自定义字段
  python probe_jira.py --project A03 --fields     # 全部来一遍（推荐）

token 默认从 ~/.codebuddy/mcp.json 的 JIRA_PERSONAL_TOKEN 读取。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import requests
import urllib3

urllib3.disable_warnings()

SKILL_DIR = Path(__file__).resolve().parents[1]
OUT_DIR = SKILL_DIR / "output"
JIRA_BASE = "https://jira.tcl.com/rest/api/2"

FIELD_KEYWORDS = ["CEA", "Block", "模块", "分类", "模块分类", "DSI", "Comment"]


def log(msg: str) -> None:
    try:
        sys.stdout.write(str(msg).encode("gbk", "replace").decode("gbk") + "\n")
    except Exception:
        sys.stdout.write("[log skipped]\n")


def get_token() -> str:
    mcp = Path.home() / ".codebuddy" / "mcp.json"
    try:
        data = json.loads(mcp.read_text(encoding="utf-8"))
        tok = (data.get("mcpServers", {})
               .get("mcp-atlassian", {})
               .get("env", {})
               .get("JIRA_PERSONAL_TOKEN", ""))
        if tok:
            return tok
    except Exception:
        pass
    return ""


def jira_get(path: str, token: str, params: dict | None = None) -> dict | list:
    r = requests.get(JIRA_BASE + path, headers={
        "Authorization": "Bearer %s" % token,
        "Accept": "application/json",
    }, params=params or {}, verify=False, timeout=60)
    r.raise_for_status()
    return r.json()


def main() -> None:
    args = sys.argv[1:]
    token = get_token()
    if not token:
        log("NO TOKEN: pass --token <bearer> or configure mcp.json")
        return
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    project = None
    do_fields = "--fields" in args
    if "--project" in args:
        project = args[args.index("--project") + 1]
    list_kw = None
    if "--list-projects" in args:
        list_kw = args[args.index("--list-projects") + 1]
    jql = None
    if "--jql" in args:
        jql = args[args.index("--jql") + 1]

    lines = []
    result: dict = {}

    if list_kw:
        projects = jira_get("/project", token)
        lines.append("== PROJECTS total=%d, filter='%s' ==" % (len(projects), list_kw))
        if list_kw in ("*", "ALL", "all"):
            hit = projects
        else:
            hit = [p for p in projects
                   if list_kw.lower() in (p.get("key", "") + p.get("name", "")).lower()]
        for p in hit[:200]:
            lines.append("  %-14s %s" % (p.get("key"), p.get("name")))
        log("projects matched: %d" % len(hit))

    if do_fields:
        fields = jira_get("/field", token)
        hit = [f for f in fields
               if any(k.lower() in (f.get("name", "") + f.get("id", "")).lower()
                      for k in FIELD_KEYWORDS)]
        lines.append("== CANDIDATE FIELDS ==")
        for f in hit:
            lines.append("  %-22s %-40s type=%s" % (
                f.get("id"), f.get("name"),
                (f.get("schema") or {}).get("type")))
        result["candidate_fields"] = [
            {"id": f.get("id"), "name": f.get("name"),
             "type": (f.get("schema") or {}).get("type")} for f in hit]
        log("candidate fields: %d" % len(hit))

    if jql:
        res = jira_get("/search", token, {
            "jql": jql, "maxResults": 5,
            "fields": "summary,status,issuetype,project,components,labels,"
                      "customfield_11539,customfield_11518,customfield_11531"})
        total = res.get("total")
        lines.append("== JQL: %s ==" % jql)
        lines.append("  total=%s" % total)
        for it in res.get("issues", [])[:5]:
            f = it.get("fields", {})
            lines.append("  %-14s [%s] %s | project=%s(%s)" % (
                it.get("key"),
                (f.get("issuetype") or {}).get("name"),
                f.get("summary"),
                (f.get("project") or {}).get("key"),
                (f.get("project") or {}).get("name")))
            lines.append("      status=%s | components=%s | labels=%s | "
                         "cf11539(mainCEA)=%s | cf11518(addCEA)=%s" % (
                             (f.get("status") or {}).get("name"),
                             [c.get("name") for c in (f.get("components") or [])],
                             f.get("labels"),
                             f.get("customfield_11539"),
                             f.get("customfield_11518")))
        log("jql total=%s" % total)

    if project:
        meta = jira_get("/project/%s" % project, token)
        lines.append("== PROJECT %s ==" % project)
        lines.append("  name=%s" % meta.get("name"))
        types = []
        for it in meta.get("issueTypes", []):
            types.append({"id": it.get("id"), "name": it.get("name"),
                          "subtask": it.get("subtask")})
            lines.append("  ISSUETYPE id=%-6s %s" % (it.get("id"), it.get("name")))
        result["issuetypes"] = types

        st_map: dict[str, list] = {}
        try:
            sts = jira_get("/project/%s/statuses" % project, token)
        except Exception as e:
            lines.append("  STATUS ERROR %r" % e)
            sts = []
        id_to_name = {t["id"]: t["name"] for t in types}
        for s in sts:
            tname = id_to_name.get(s.get("id"), s.get("name"))
            lst = [{"id": st.get("id"), "name": st.get("name")}
                   for st in s.get("statuses", [])]
            st_map[tname] = lst
            lines.append("  STATUS[%s]: %s" % (
                tname, ", ".join("%s=%s" % (x["name"], x["id"]) for x in lst)))
        result["statuses"] = st_map
        log("project %s probed" % project)

    text = "\n".join(lines)
    (OUT_DIR / "jira_probe.txt").write_text(text, encoding="utf-8")
    if result:
        (OUT_DIR / "jira_field_map.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    log("DONE -> %s" % (OUT_DIR / "jira_probe.txt"))


if __name__ == "__main__":
    main()
