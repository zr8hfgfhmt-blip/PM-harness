# -*- coding: utf-8 -*-
"""JIRA 指标取数（FC / SR4A / SR5 三日报通用）。

两种取数方式:
  1) REST 直连（默认, 全自动）: python fetch_jira.py --project A3 --phase FC --date 2026-09-09
  2) MCP 为主（推荐流程）:
       python fetch_jira.py --project A3 --phase FC --date 2026-09-09 --emit-jql
       -> 输出 output/<date>/jql_<phase>.json, Agent 用 mcp-atlassian 逐条执行,
          结果存 output/<date>/mcp/<metric>.json ({"total":N} 或 {"total":N,"issues":[...]})
       python fetch_jira.py --project A3 --phase FC --date 2026-09-09 --from-mcp

输出: output/<date>/metrics_<PHASE>.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import urllib3

urllib3.disable_warnings()

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None  # type: ignore

SKILL_DIR = Path(__file__).resolve().parents[1]
OUT_DIR = SKILL_DIR / "output"
JIRA_BASE = "https://jira.tcl.com/rest/api/2"

# 状态名（A3 实测; 其它项目可用 status id 覆盖）
S = {
    "assigned": "Assigned", "defined": "Defined", "in_work": "In Work",
    "verified_sw": "Verified_SW", "delivered": "Delivered", "verified": "Verified",
    "closed": "已关闭", "deleted": "Deleted", "postponed": "Postponed",
    "rejected": "Rejected", "opened": "Opened", "resolve": "Resolve",
    "not_start": "Not Start", "pass": "Pass", "fail": "Fail",
    "na": "NA(不适用)", "val_pass": "VAL PASS", "val_block": "VAL BLOCK",
    "val_na": "VAL NA",
}


def log(msg: str) -> None:
    try:
        sys.stdout.write(str(msg).encode("gbk", "replace").decode("gbk") + "\n")
    except Exception:
        sys.stdout.write("[log skipped]\n")


def q(name: str) -> str:
    """JQL 里给状态名加引号（中文/含空格/保留词必须加）。"""
    return '"%s"' % name


def jql_in(names: list[str]) -> str:
    return "(%s)" % ", ".join(q(n) for n in names)


def excluded_labels(cfg: dict) -> list[str]:
    """读取排除标签关键字列表（config exclude_labels）。"""
    return [str(x).strip().lower() for x in (cfg.get("exclude_labels") or [])
            if str(x).strip()]


def is_excluded(labels, cfg: dict) -> bool:
    """labels 含任一排除关键字（大小写不敏感的子串匹配）即排除。

    采用包含语义而非精确匹配：DSI-Excepted(Continuous_maintenance)、
    DSI-Excepted-XXX 等变体全部命中 DSI-Excepted。JIRA 的 labels 精确
    JQL 无法覆盖带括号变体（实测 labels = "...(...)" 返回 400，
    labels ~ 返回 400），因此过滤必须在 REST 拉取后本地执行。
    """
    excludes = excluded_labels(cfg)
    if not excludes:
        return False
    for label in labels or []:
        value = str(label).lower()
        if any(keyword in value for keyword in excludes):
            return True
    return False


def keep_issues(issues: list, cfg: dict) -> list:
    return [issue for issue in issues
            if not is_excluded((issue.get("fields") or {}).get("labels"), cfg)]


def build_jqls(cfg: dict, phase: str, date: str) -> dict:
    """按相位生成全部 JQL。

    重要: 中文状态名（如 已关闭）在 jira.tcl.com 的 JQL 中会静默匹配 0 条，
    因此优先使用 config 里的 status_ids（状态 ID），没有才退回状态名。
    """
    key = cfg["jira_key"]
    ids = cfg.get("status_ids") or {}

    def st(name: str) -> str:
        return str(ids.get(name) or q(S[name]))

    def jin(names: list[str]) -> str:
        return "(%s)" % ", ".join(st(n) for n in names)

    it = cfg.get("issue_types") or {}
    fr = it.get("fr", "FR")
    ck = it.get("checklist", "FC Checklist")
    de = it.get("defect", "Defect")
    fd = cfg.get("fields") or {}
    main_cf = "cf[%s]" % str(fd.get("block_main", "customfield_11539")).replace("customfield_", "")
    add_cf = "cf[%s]" % str(fd.get("block_phase", "customfield_11518")).replace("customfield_", "")
    win = 'DURING ("%s 00:00", "%s 23:59")' % (date, date)

    # JIRA KEY/项目标识含中文、空格或特殊字符时必须加引号。
    project_value = key if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", key) else q(key)
    p = 'project = %s' % project_value
    j: dict = {}

    # ---- FR ----
    # DSI-Excepted 等排除标签在 REST 拉取后本地过滤（JQL 无法覆盖带括号变体）。
    j["fr_total"] = "%s AND issuetype = %s AND status NOT IN %s" % (
        p, fr, jin(["deleted", "postponed", "rejected"]))
    j["fr_undev"] = "%s AND status IN %s" % (
        j["fr_total"], jin(["assigned", "defined", "in_work"]))
    # 当天状态流转数由 run_rest() 读取 changelog 精算；这里仅定义当天更新候选集。
    j["fr_done_today"] = "%s AND updated >= \"%s\"" % (j["fr_total"], date)
    j["fr_verified"] = "%s AND status IN %s" % (
        j["fr_total"], jin(["verified", "closed"]))
    j["fr_verify_done_today"] = "%s AND updated >= \"%s\"" % (j["fr_total"], date)

    # ---- FC Checklist ----
    j["ck_total"] = '%s AND issuetype = "%s" AND status NOT IN %s' % (
        p, ck, jin(["deleted", "na", "val_na"]))
    j["ck_sw_left"] = "%s AND status IN %s" % (
        j["ck_total"], jin(["not_start", "fail"]))
    j["ck_sw_done_today"] = "%s AND updated >= \"%s\"" % (j["ck_total"], date)
    j["ck_val_left"] = "%s AND status IN %s" % (
        j["ck_total"], jin(["not_start", "fail", "pass", "val_block"]))
    j["ck_val_done_today"] = "%s AND updated >= \"%s\"" % (j["ck_total"], date)

    # ---- Defect / Block ----
    # DSI-Excepted 等排除标签在 REST 拉取后本地过滤。
    un_resolved = jin(["assigned", "opened", "resolve"])
    solved_states = jin(["verified_sw", "delivered", "verified", "closed"])
    j["open_defects"] = "%s AND issuetype = %s AND status IN %s" % (p, de, un_resolved)
    block_base = "%s AND issuetype = %s AND %s = BLOCK" % (p, de, main_cf)
    block_sr4a_base = "%s AND (%s ~ HOMO OR %s ~ SR4A)" % (
        block_base, add_cf, add_cf)
    block_sr5_base = "%s AND (%s ~ TA OR %s ~ SR5)" % (
        block_base, add_cf, add_cf)
    # 当前未解决数需要限制当前状态；当天解决数不能叠加此限制，否则与 TO 已解决状态冲突。
    j["block_fc"] = "%s AND status IN %s" % (block_base, un_resolved)
    j["block_sr4a"] = "%s AND status IN %s" % (block_sr4a_base, un_resolved)
    j["block_sr5"] = "%s AND status IN %s" % (block_sr5_base, un_resolved)
    solved_base = {"FC": block_base, "SR4A": block_sr4a_base, "SR5": block_sr5_base}[phase]
    j["block_solved_today"] = "%s AND updated >= \"%s\"" % (
        solved_base, date)

    # 按相位裁剪
    if phase == "FC":
        keep = ["fr_total", "fr_undev", "fr_done_today", "ck_total", "ck_sw_left",
                "ck_sw_done_today", "ck_val_left", "ck_val_done_today", "open_defects",
                "block_fc", "block_solved_today"]
    elif phase == "SR4A":
        keep = ["fr_total", "fr_undev", "fr_done_today", "fr_verified",
                "fr_verify_done_today", "open_defects", "block_sr4a", "block_solved_today"]
    else:
        keep = ["fr_total", "fr_undev", "fr_done_today", "open_defects", "block_sr5",
                "block_solved_today"]
    return {k: j[k] for k in keep}


def get_token() -> str:
    mcp = Path.home() / ".codebuddy" / "mcp.json"
    try:
        data = json.loads(mcp.read_text(encoding="utf-8"))
        return (data.get("mcpServers", {}).get("mcp-atlassian", {})
                .get("env", {}).get("JIRA_PERSONAL_TOKEN", ""))
    except Exception:
        return ""


def rest_search(jql: str, token: str, max_results: int = 0,
                fields: str = "", start_at: int = 0) -> dict:
    params = {"jql": jql, "maxResults": max_results, "startAt": start_at}
    if fields:
        params["fields"] = fields
    r = requests.get(JIRA_BASE + "/search", headers={
        "Authorization": "Bearer %s" % token,
        "Accept": "application/json",
    }, params=params, verify=False, timeout=120)
    r.raise_for_status()
    return r.json()


def rest_all_issues(jql: str, token: str, fields: str = "status") -> list:
    issues = []
    start = 0
    while True:
        res = rest_search(jql, token, max_results=100, fields=fields, start_at=start)
        page = res.get("issues", [])
        issues.extend(page)
        start += len(page)
        if not page or start >= int(res.get("total", 0)):
            return issues


def issue_changelog(issue_key: str, token: str) -> list:
    r = requests.get(JIRA_BASE + "/issue/%s" % issue_key, headers={
        "Authorization": "Bearer %s" % token,
        "Accept": "application/json",
    }, params={"fields": "status", "expand": "changelog"},
        verify=False, timeout=120)
    r.raise_for_status()
    return (r.json().get("changelog") or {}).get("histories", [])


def count_status_transitions(issues: list, token: str, day: str,
                             from_ids: set[str], to_ids: set[str]) -> int:
    """对（已过滤labels的）候选单逐单读取 changelog；同一 issue 当天命中多次只计 1。"""
    count = 0
    for issue in issues:
        matched = False
        for history in issue_changelog(issue["key"], token):
            if not str(history.get("created", "")).startswith(day):
                continue
            for item in history.get("items", []):
                if str(item.get("field", "")).lower() != "status":
                    continue
                if str(item.get("from")) in from_ids and str(item.get("to")) in to_ids:
                    matched = True
                    break
            if matched:
                break
        if matched:
            count += 1
    return count


def categorise(issues: list, cfg: dict) -> dict:
    cat_field = (cfg.get("fields") or {}).get("category", "components")
    out: dict = {}
    for it in issues:
        f = it.get("fields", {}) if isinstance(it, dict) else {}
        val = f.get(cat_field)
        if isinstance(val, list):
            names = []
            for v in val:
                if isinstance(v, dict):
                    names.append(v.get("name") or v.get("value") or "")
                else:
                    names.append(str(v))
            label = "、".join([n for n in names if n]) or "未分类"
        elif isinstance(val, dict):
            label = val.get("value") or val.get("name") or "未分类"
        elif val:
            label = str(val)
        else:
            label = "未分类"
        out[label] = out.get(label, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def run_rest(jqls: dict, cfg: dict, token: str) -> dict:
    counts: dict = {}
    cats: dict = {}
    issue_fields = "status,labels,components,%s,%s" % (
        (cfg.get("fields") or {}).get("block_main", "customfield_11539"),
        (cfg.get("fields") or {}).get("block_phase", "customfield_11518"))
    ids = {k: str(v) for k, v in (cfg.get("status_ids") or {}).items()}
    transition_sets = {
        "fr_done_today": ({ids["assigned"], ids["defined"], ids["in_work"]},
                          {ids["verified_sw"]}),
        "fr_verify_done_today": (
            {ids["assigned"], ids["defined"], ids["in_work"],
             ids["verified_sw"], ids["delivered"]},
            {ids["verified"], ids["closed"]}),
        "ck_sw_done_today": ({ids["not_start"]}, {ids["pass"]}),
        "ck_val_done_today": ({ids["pass"]}, {ids["val_pass"]}),
        "block_solved_today": (
            {ids["assigned"], ids["opened"], ids["resolve"]},
            {ids["verified_sw"], ids["delivered"], ids["verified"], ids["closed"]}),
    }
    # 这些指标需要本地过滤 DSI-Excepted 等排除标签，必须拉取 issues 计数。
    count_via_issues = {
        "fr_total", "fr_undev", "fr_verified", "open_defects",
        "block_fc", "block_sr4a", "block_sr5",
    } | set(transition_sets)

    day = ""
    for value in jqls.values():
        match = re.search(r'updated\s*>=\s*"(\d{4}-\d{2}-\d{2})', value)
        if match:
            day = match.group(1)
            break

    for name, jql in jqls.items():
        try:
            if name in count_via_issues:
                issues = keep_issues(rest_all_issues(jql, token, issue_fields), cfg)
                counts[name] = len(issues)
                if name.startswith("block_") and name != "block_solved_today":
                    cats[name] = categorise(issues, cfg)
                if name in transition_sets:
                    source_ids, target_ids = transition_sets[name]
                    counts[name] = count_status_transitions(
                        issues, token, day, source_ids, target_ids)
            else:
                res = rest_search(jql, token, max_results=0)
                counts[name] = res.get("total", 0)
            log("  %-22s = %s" % (name, counts[name]))
        except Exception as e:
            raise RuntimeError("JIRA metric %s failed: %r" % (name, e)) from e
    return {"counts": counts, "categories": cats, "source": "rest-changelog"}


def run_from_mcp(mcp_dir: Path, cfg: dict) -> dict:
    counts: dict = {}
    cats: dict = {}
    for name in build_jqls(cfg, "FC", "1970-01-01"):  # 占位, 仅用于保证键顺序
        pass
    for f in sorted(mcp_dir.glob("*.json")):
        name = f.stem
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict):
            total = data.get("total")
            if total is None and isinstance(data.get("issues"), list):
                total = len(data["issues"])
            counts[name] = total
            if isinstance(data.get("issues"), list) and data["issues"]:
                cats[name] = categorise(data["issues"], cfg)
        elif isinstance(data, list):
            counts[name] = len(data)
            cats[name] = categorise(data, cfg)
    return {"counts": counts, "categories": cats, "source": "mcp"}


def main() -> None:
    args = sys.argv[1:]
    if "--project" not in args:
        log("usage: fetch_jira.py --project <KEY> --phase FC|SR4A|SR5 "
            "--date YYYY-MM-DD [--emit-jql|--from-mcp|--rest]")
        return
    key = args[args.index("--project") + 1]
    phase = (args[args.index("--phase") + 1].upper()
             if "--phase" in args else "FC")
    date = args[args.index("--date") + 1] if "--date" in args else ""

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import config_manager  # noqa: E402

    cfg = config_manager.load(key)
    if cfg is None:
        log("NO CONFIG for %s (run config_manager.py --init)" % key)
        return
    if not date:
        from datetime import date as _d
        date = _d.today().isoformat()

    jqls = build_jqls(cfg, phase, date)
    day_dir = OUT_DIR / date
    day_dir.mkdir(parents=True, exist_ok=True)

    if "--emit-jql" in args:
        (day_dir / ("jql_%s.json" % phase)).write_text(
            json.dumps(jqls, ensure_ascii=False, indent=2), encoding="utf-8")
        log("JQL emitted -> %s" % (day_dir / ("jql_%s.json" % phase)))
        for k, v in jqls.items():
            log("%s: %s" % (k, v))
        return

    if "--from-mcp" in args:
        mcp_dir = day_dir / "mcp"
        result = run_from_mcp(mcp_dir, cfg)
    else:
        token = get_token()
        if not token:
            log("NO TOKEN")
            return
        result = run_rest(jqls, cfg, token)

    result.update({"project": key, "phase": phase, "date": date})
    out = day_dir / ("metrics_%s.json" % phase)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    log("METRICS -> %s" % out)


if __name__ == "__main__":
    main()
