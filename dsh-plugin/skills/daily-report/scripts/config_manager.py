# -*- coding: utf-8 -*-
"""项目配置管理 + 9 项必填输入门控。

配置落盘位置: config/project_<JIRA_KEY>.json

必填 9 项:
  1) 收件人邮箱(to)        2) 抄送邮箱(cc, 可为空但需确认)
  3) 项目名(project_name)  4) JIRA KEY(jira_key)
  5) FC 日期               6) SR4A 日期              7) SR5 日期
  8) SPM / VPM 姓名
  9) 每日初始计划: 完成FR数 / 验证FR数 / FC Checklist数 / 解决Defect数(FC,SR4A,SR5) / 消减DSI值

用法:
  python config_manager.py --init            # 交互式创建/补全配置
  python config_manager.py --show A3         # 查看配置
  python config_manager.py --check A3        # 校验 9 项是否齐全（缺项返回非零）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
CONFIG_DIR = SKILL_DIR / "config"
SAMPLE = {
    "project_name": "Alcatel A03 GL",
    "project_short": "A03",
    "jira_key": "A3",
    "to": ["ning7.xiao@tcl.com"],
    "cc": [],
    "milestones": {"FC": "2026-06-24", "SR4A": "2026-08-14", "SR5": "2026-09-30"},
    "spm": "兰林萧",
    "vpm": "梅延妍",
    "idh_name": "IDH",
    "plans": {
        "fr_dev": 5, "fr_verify": 5, "checklist": 25,
        "defect_fc": 3, "defect_sr4a": 5, "defect_sr5": 5,
        "dsi_reduce": 50,
    },
    "targets": {
        "fr_dev_fc": 90, "checklist_sw": 95, "checklist_val": 95,
        "dsi_sr4a": 544, "dsi_sr5": 136,
    },
    "fields": {
        "block_main": "customfield_11539",
        "block_phase": "customfield_11518",
        "category": "components",
    },
    "issue_types": {"fr": "FR", "checklist": "FC Checklist", "defect": "Defect"},
    "exclude_labels": ["DSI-Excepted"],
    "status_ids": {
        "assigned": 10531, "defined": 11781, "in_work": 11782, "delivered": 11770,
        "verified": 11771, "closed": 10535, "rejected": 10103, "deleted": 11772,
        "postponed": 10528, "verified_sw": 11769, "se_assess": 21203,
        "opened": 11767, "resolve": 11768,
        "not_start": 13000, "pass": 12725, "fail": 11908, "na": 16111,
        "val_pass": 18916, "val_block": 18918, "val_na": 18919
    },
    "sr4a_gate_mode": "spec",
    "history_json_dir": "data",
    "history_retention_days": 7,
    "sync_excel": True,
    "history_excel": "History data.xlsx",
    "progress_xlsx": "项目FR&Defect历史进度.xlsx",
}


def log(msg: str) -> None:
    try:
        sys.stdout.write(str(msg).encode("gbk", "replace").decode("gbk") + "\n")
    except Exception:
        sys.stdout.write("[log skipped]\n")


def _say(msg: str) -> None:
    try:
        sys.stdout.buffer.write((msg + "\n").encode("utf-8"))
    except Exception:
        log(msg)


def path_for(jira_key: str) -> Path:
    return CONFIG_DIR / ("project_%s.json" % jira_key.upper())


def load(jira_key: str) -> dict | None:
    p = path_for(jira_key)
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def save(cfg: dict) -> Path:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    p = path_for(cfg["jira_key"])
    p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def confirmation_text(cfg: dict) -> str:
    """生成每次执行前必须展示给用户确认的完整参数。"""
    milestones = cfg.get("milestones") or {}
    plans = cfg.get("plans") or {}
    return "\n".join([
        "收件人：%s" % (", ".join(cfg.get("to") or []) or "无"),
        "抄送：%s" % (", ".join(cfg.get("cc") or []) or "无"),
        "项目名称：%s" % (cfg.get("project_name") or ""),
        "项目简称：%s" % (cfg.get("project_short") or ""),
        "JIRA KEY：%s" % (cfg.get("jira_key") or ""),
        "FC：%s" % (milestones.get("FC") or ""),
        "SR4A：%s" % (milestones.get("SR4A") or ""),
        "SR5：%s" % (milestones.get("SR5") or ""),
        "SPM：%s" % (cfg.get("spm") or ""),
        "VPM：%s" % (cfg.get("vpm") or ""),
        "完成FR：%s" % plans.get("fr_dev"),
        "验证FR：%s" % plans.get("fr_verify"),
        "FC Checklist：%s" % plans.get("checklist"),
        "解决Defect（FC/SR4A/SR5）：%s/%s/%s" % (
            plans.get("defect_fc"), plans.get("defect_sr4a"), plans.get("defect_sr5")),
        "消减DSI：%s" % plans.get("dsi_reduce"),
        "排除标签：%s" % (", ".join(cfg.get("exclude_labels") or []) or "无"),
    ])


def missing(cfg: dict) -> list[str]:
    miss = []
    if not cfg.get("to"):
        miss.append("收件人邮箱(to)")
    if cfg.get("cc") is None:
        miss.append("抄送邮箱(cc)")
    if not cfg.get("project_name"):
        miss.append("项目名")
    if not cfg.get("jira_key"):
        miss.append("JIRA KEY")
    for k in ("FC", "SR4A", "SR5"):
        if not (cfg.get("milestones") or {}).get(k):
            miss.append("%s 日期" % k)
    if not cfg.get("spm"):
        miss.append("SPM 姓名")
    if not cfg.get("vpm"):
        miss.append("VPM 姓名")
    plans = cfg.get("plans") or {}
    for k in ("fr_dev", "fr_verify", "checklist", "defect_fc", "defect_sr4a",
              "defect_sr5", "dsi_reduce"):
        if plans.get(k) is None:
            miss.append("每日初始计划: %s" % k)
    return miss


def _ask(prompt: str, default: str = "") -> str:
    tip = "%s%s: " % (prompt, (" [%s]" % default) if default else "")
    _say(tip)
    try:
        val = input().strip()
    except EOFError:
        val = ""
    return val or default


def interactive(base: dict | None = None) -> dict:
    cfg = json.loads(json.dumps(SAMPLE if base is None else base))
    _say("== 项目日报配置（9 项必填）==")
    cfg["project_name"] = _ask("1/9 项目名", cfg.get("project_name", ""))
    cfg["project_short"] = _ask("   项目简称(邮件正文用)", cfg.get("project_short", ""))
    cfg["jira_key"] = _ask("2/9 JIRA KEY", cfg.get("jira_key", "")).upper()
    to = _ask("3/9 收件人邮箱(多个用逗号分隔)", ",".join(cfg.get("to", [])))
    cfg["to"] = [x.strip() for x in to.split(",") if x.strip()]
    cc = _ask("4/9 抄送邮箱(多个用逗号分隔, 可留空)", ",".join(cfg.get("cc", [])))
    cfg["cc"] = [x.strip() for x in cc.split(",") if x.strip()]
    ms = cfg.get("milestones", {})
    for k in ("FC", "SR4A", "SR5"):
        ms[k] = _ask("5/9 %s 日期(YYYY-MM-DD)" % k, ms.get(k, ""))
    cfg["milestones"] = ms
    cfg["spm"] = _ask("6/9 SPM 姓名", cfg.get("spm", ""))
    cfg["vpm"] = _ask("7/9 VPM 姓名", cfg.get("vpm", ""))
    cfg["idh_name"] = _ask("   IDH/供应商称谓", cfg.get("idh_name", "IDH"))
    plans = cfg.get("plans", {})
    _say("8/9 每日初始计划值（整数，DSI 可为小数）")
    for k, label in [("fr_dev", "每日计划完成FR数量"),
                     ("fr_verify", "每日计划验证FR数量"),
                     ("checklist", "每日计划完成FC Checklist数量"),
                     ("defect_fc", "每日计划解决Defect数量(FC)"),
                     ("defect_sr4a", "每日计划解决Defect数量(SR4A)"),
                     ("defect_sr5", "每日计划解决Defect数量(SR5)"),
                     ("dsi_reduce", "每日计划消减DSI值")]:
        v = _ask("   %s" % label, str(plans.get(k, 0)))
        try:
            plans[k] = float(v) if "." in v else int(v)
        except ValueError:
            plans[k] = 0
    cfg["plans"] = plans
    _say("9/9 目标阈值（直接回车用默认值）")
    tg = cfg.get("targets", {})
    for k, label in [("fr_dev_fc", "FC FR开发完成率(%)"),
                     ("checklist_sw", "FC Checklist SW通过率(%)"),
                     ("checklist_val", "FC Checklist VAL通过率(%)"),
                     ("dsi_sr4a", "SR4A DSI目标"),
                     ("dsi_sr5", "SR5 DSI目标")]:
        v = _ask("   %s" % label, str(tg.get(k, 0)))
        try:
            tg[k] = float(v)
        except ValueError:
            pass
    cfg["targets"] = tg
    return cfg


def main() -> None:
    args = sys.argv[1:]
    if "--init" in args:
        cfg = interactive()
        miss = missing(cfg)
        if miss:
            _say("仍缺少: %s" % ", ".join(miss))
        p = save(cfg)
        _say("已保存: %s" % p)
        return
    key = None
    if "--show" in args:
        key = args[args.index("--show") + 1]
    elif "--check" in args:
        key = args[args.index("--check") + 1]
    if not key:
        log("usage: config_manager.py --init | --show <KEY> | --check <KEY>")
        return
    cfg = load(key)
    if cfg is None:
        log("NO CONFIG for %s" % key)
        sys.exit(1)
    if "--show" in args:
        _say(json.dumps(cfg, ensure_ascii=False, indent=2))
    miss = missing(cfg)
    if miss:
        _say("MISSING: %s" % ", ".join(miss))
        sys.exit(2)
    _say("OK: config complete")


if __name__ == "__main__":
    main()
