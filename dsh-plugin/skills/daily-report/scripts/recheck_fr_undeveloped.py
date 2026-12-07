# -*- coding: utf-8 -*-
"""重新核查项目未开发FR数量，包含本地DSI-Excepted变体过滤。"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config_manager  # noqa: E402
import fetch_jira  # noqa: E402


def main() -> None:
    if len(sys.argv) < 2:
        print("usage: recheck_fr_undeveloped.py <CONFIG_ALIAS>")
        return
    alias = sys.argv[1].upper()
    cfg = config_manager.load(alias)
    if cfg is None:
        raise SystemExit("NO CONFIG: %s" % alias)
    key = cfg["jira_key"]
    fr_type = (cfg.get("issue_types") or {}).get("fr", "FR")
    ids = {str(k): str(v) for k, v in (cfg.get("status_ids") or {}).items()}
    undeveloped_ids = {ids.get("assigned", "10531"), ids.get("defined", "11781"),
                       ids.get("in_work", "11782")}
    jql = fetch_jira.build_jqls(cfg, "SR4A", "2026-01-01")["fr_total"]
    issues = fetch_jira.rest_all_issues(jql, fetch_jira.get_token(), fields="status,labels")
    kept = fetch_jira.keep_issues(issues, cfg)
    unfinished = [issue for issue in kept
                  if str(((issue.get("fields") or {}).get("status") or {}).get("id"))
                  in undeveloped_ids]
    excluded = [issue for issue in issues if issue not in kept]
    statuses = Counter(((issue.get("fields") or {}).get("status") or {}).get("name", "")
                       for issue in unfinished)
    print("项目: %s (%s)" % (cfg.get("project_name"), key))
    print("FR总数(排除DSI-Excepted变体后): %d" % len(kept))
    print("未开发FR数量(Assigned/Defined/In Work): %d" % len(unfinished))
    print("未开发状态分布: %s" % dict(statuses))
    print("排除DSI-Excepted变体数量: %d" % len(excluded))
    matched_labels = sorted({
        label for issue in excluded
        for label in ((issue.get("fields") or {}).get("labels") or [])
        if fetch_jira.is_excluded([label], cfg)
    })
    companion_labels = sorted({
        label for issue in excluded
        for label in ((issue.get("fields") or {}).get("labels") or [])
        if not fetch_jira.is_excluded([label], cfg)
    })
    print("实际命中的排除标签: %s" % matched_labels)
    print("被排除issue上的其他伴随标签: %s" % companion_labels)
    print("未开发FR单号: %s" % ", ".join(issue.get("key", "") for issue in unfinished))


if __name__ == "__main__":
    main()
