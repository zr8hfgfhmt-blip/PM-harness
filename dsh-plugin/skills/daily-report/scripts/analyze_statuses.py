# -*- coding: utf-8 -*-
"""统计项目issue状态分布，可选Block阶段过滤。

用法:
  python analyze_statuses.py --project AVTPNPNAOM --issue-type Defect_new
  python analyze_statuses.py --project AVTPNPNAOM --issue-type Defect_new --block SR4A
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config_manager  # noqa: E402
import fetch_jira  # noqa: E402


def main() -> None:
    args = sys.argv[1:]

    def val(flag: str, default: str = "") -> str:
        return args[args.index(flag) + 1] if flag in args else default

    alias = val("--project", "").upper()
    issue_type = val("--issue-type", "Defect_new")
    block = val("--block", "").upper()
    if not alias:
        print("usage: analyze_statuses.py --project <ALIAS> --issue-type <TYPE> [--block SR4A|SR5]")
        return
    cfg = config_manager.load(alias)
    if cfg is None:
        print("NO CONFIG: %s" % alias)
        return
    project_key = cfg["jira_key"]
    jql = 'project = %s AND issuetype = "%s"' % (project_key, issue_type)
    if block:
        main_cf = (cfg.get("fields") or {}).get("block_main", "customfield_11539").replace(
            "customfield_", "")
        phase_cf = (cfg.get("fields") or {}).get("block_phase", "customfield_11518").replace(
            "customfield_", "")
        jql += " AND cf[%s] = BLOCK" % main_cf
        if block == "SR4A":
            jql += " AND (cf[%s] ~ HOMO OR cf[%s] ~ SR4A)" % (phase_cf, phase_cf)
        elif block == "SR5":
            jql += " AND (cf[%s] ~ TA OR cf[%s] ~ SR5)" % (phase_cf, phase_cf)
    issues = fetch_jira.rest_all_issues(
        jql, fetch_jira.get_token(), fields="status,labels,components,customfield_11539,customfield_11518")
    kept = fetch_jira.keep_issues(issues, cfg)
    excluded = len(issues) - len(kept)
    states = Counter((issue.get("fields", {}).get("status") or {}).get("name", "")
                     for issue in kept)
    lines = ["project=%s issue_type=%s block=%s total=%d excluded_labels=%d kept=%d" % (
        project_key, issue_type, block or "NO", len(issues), excluded, len(kept)),
             "[状态分布]"]
    for name, count in states.most_common():
        lines.append("  %-24s %d" % (name, count))
    out = Path(__file__).resolve().parents[1] / "output" / (
        "status_distribution_%s_%s_%s.txt" % (project_key, issue_type, block or "ALL"))
    out.write_text("\n".join(lines), encoding="utf-8")
    sys.stdout.buffer.write(("\n".join(lines) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
