# -*- coding: utf-8 -*-
"""统计被排除标签命中的 issue：标签频次、标签组合、状态分布。

用法:
  python analyze_excluded.py --project QDH --metric fr_total
  python analyze_excluded.py --project QDH --metric block_sr4a
可选: --date YYYY-MM-DD（fr_done_today 等候选集需要）
"""
from __future__ import annotations

import json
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

    key = val("--project", "").upper()
    metric = val("--metric", "fr_total")
    phase = val("--phase", "SR4A").upper()
    day = val("--date", "")
    if not key:
        print("usage: analyze_excluded.py --project <KEY> [--metric fr_total] "
              "[--phase SR4A] [--date YYYY-MM-DD]")
        return

    cfg = config_manager.load(key)
    if cfg is None:
        print("NO CONFIG: %s" % key)
        return
    token = fetch_jira.get_token()
    jqls = fetch_jira.build_jqls(cfg, phase, day or "2026-01-01")
    jql = jqls.get(metric)
    if not jql:
        print("METRIC NOT FOUND: %s" % metric)
        return

    issues = fetch_jira.rest_all_issues(jql, token, fields="status,labels,components")
    excluded = [i for i in issues
                if fetch_jira.is_excluded((i.get("fields") or {}).get("labels"), cfg)]

    lines = ["project=%s metric=%s total=%d excluded=%d" % (
        key, metric, len(issues), len(excluded))]

    label_freq: Counter = Counter()
    combo_freq: Counter = Counter()
    status_freq: Counter = Counter()
    for issue in excluded:
        labels = sorted(str(x) for x in ((issue.get("fields") or {}).get("labels") or []))
        for label in labels:
            if fetch_jira.is_excluded([label], cfg):
                label_freq[label] += 1
        combo_freq[" + ".join(labels) or "(无标签)"] += 1
        status_freq[(issue["fields"].get("status") or {}).get("name", "")] += 1

    lines.append("\n[被排除 issue 的标签频次]")
    for label, count in label_freq.most_common():
        lines.append("  %-50s %d" % (label, count))
    lines.append("\n[标签组合分布]")
    for combo, count in combo_freq.most_common():
        lines.append("  %3d x %s" % (count, combo))
    lines.append("\n[状态分布]")
    for status, count in status_freq.most_common():
        lines.append("  %-20s %d" % (status, count))

    out = Path(__file__).resolve().parents[1] / "output" / (
        "excluded_labels_%s_%s.txt" % (key, metric))
    out.write_text("\n".join(lines), encoding="utf-8")
    sys.stdout.buffer.write(("\n".join(lines) + "\n").encode("utf-8"))
    print("\nSAVED -> %s" % out)


if __name__ == "__main__":
    main()
