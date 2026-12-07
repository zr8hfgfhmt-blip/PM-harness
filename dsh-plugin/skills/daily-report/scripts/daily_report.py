# -*- coding: utf-8 -*-
"""项目软件日报主入口（FC / SR4A / SR5 三日报）。

流程: 配置门控 -> 判定窗口 -> 取数(JIRA+DSI) -> 读取前两天JSON历史 -> 计划滚动
      -> 渲染 HTML -> 预览/发送 -> 原子提交JSON -> 可选同步Excel

用法:
  python daily_report.py --project A3                         # 默认今天, 自动判定相位, dry-run
  python daily_report.py --project A3 --date 2026-09-09 --phase SR4A
  python daily_report.py --project A3 --source mcp            # 用 output/<date>/mcp/*.json
  python daily_report.py --project A3 --source cache          # 复用已生成的 metrics json
  python daily_report.py --project A3 --send                  # 调起 Outlook(仅 Display)
  python daily_report.py --project A3 --record                # 原子提交JSON，并可选同步Excel
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config_manager  # noqa: E402
import fetch_dsi  # noqa: E402
import fetch_jira  # noqa: E402
import history_excel  # noqa: E402
import history_store  # noqa: E402
import plan_engine  # noqa: E402
import progress_sheet as ps  # noqa: E402
import render_report as rr  # noqa: E402
import send_mail  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parents[1]
OUT_DIR = SKILL_DIR / "output"

PHASE_CN = {"FC": "FC软件", "SR4A": "SR4A", "SR5": "SR5"}
BLOCK_KEY = {"FC": "block_fc", "SR4A": "block_sr4a", "SR5": "block_sr5"}
PLAN_KEY = {"FC": "defect_fc", "SR4A": "defect_sr4a", "SR5": "defect_sr5"}


def say(msg: str) -> None:
    try:
        sys.stdout.buffer.write((msg + "\n").encode("utf-8"))
    except Exception:
        try:
            sys.stdout.write(str(msg).encode("gbk", "replace").decode("gbk") + "\n")
        except Exception:
            pass


def parse_iso(s: str) -> date:
    return datetime.strptime(s.strip(), "%Y-%m-%d").date()


def detect_phase(today: date, ms: dict) -> tuple[str, str]:
    fc = parse_iso(ms["FC"])
    sr4a = parse_iso(ms["SR4A"])
    sr5 = parse_iso(ms["SR5"])
    if today <= fc:
        return "FC", ""
    if today <= sr4a:
        return "SR4A", ""
    if today <= sr5:
        return "SR5", ""
    return "", "今天(%s)已超过 SR5(%s)，日报窗口结束" % (today, sr5)


def collect_metrics(cfg: dict, phase: str, day: date, source: str,
                    day_dir: Path) -> dict:
    mfile = day_dir / ("metrics_%s.json" % phase)
    if source == "cache":
        if not mfile.exists():
            raise SystemExit("NO CACHE: %s" % mfile)
        return json.loads(mfile.read_text(encoding="utf-8"))
    if source == "mcp":
        mcp_dir = day_dir / "mcp"
        if not mcp_dir.exists():
            raise SystemExit("NO MCP DIR: %s" % mcp_dir)
        result = fetch_jira.run_from_mcp(mcp_dir, cfg)
    else:
        token = fetch_jira.get_token()
        if not token:
            raise SystemExit("NO JIRA TOKEN")
        jqls = fetch_jira.build_jqls(cfg, phase, day.isoformat())
        result = fetch_jira.run_rest(jqls, cfg, token)
    result.update({"project": cfg["jira_key"], "phase": phase,
                   "date": day.isoformat()})
    day_dir.mkdir(parents=True, exist_ok=True)
    mfile.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main() -> None:
    args = sys.argv[1:]
    if "--project" not in args:
        say("usage: daily_report.py --project <CONFIG_ALIAS> --confirmed [--date YYYY-MM-DD] "
            "[--phase FC|SR4A|SR5] [--source rest|mcp|cache] [--send] [--record]")
        return
    key = args[args.index("--project") + 1].upper()

    def val(flag: str, default: str = "") -> str:
        return args[args.index(flag) + 1] if flag in args else default

    day = parse_iso(val("--date")) if "--date" in args else date.today()
    source = val("--source", "rest").lower()

    cfg = config_manager.load(key)
    if cfg is None:
        say("未找到项目配置，请先执行: python config_manager.py --init")
        raise SystemExit(2)
    miss = config_manager.missing(cfg)
    if miss:
        say("配置缺少必填项: %s" % ", ".join(miss))
        say("请先补全: python config_manager.py --init")
        raise SystemExit(2)

    # 每次执行必须在本轮对话中向用户展示并确认完整参数；配置存在不等于已确认。
    if "--confirmed" not in args:
        say("== 本次日报参数确认（尚未执行取数） ==")
        say(config_manager.confirmation_text(cfg))
        say("请用户确认或重新提供以上参数；确认后才可使用 --confirmed 执行。")
        raise SystemExit(4)

    phase = val("--phase", "").upper()
    if phase:
        if phase not in ("FC", "SR4A", "SR5"):
            raise SystemExit("--phase 必须是 FC / SR4A / SR5")
    else:
        phase, err = detect_phase(day, cfg["milestones"])
        if err:
            say(err)
            raise SystemExit(3)

    fc_date = parse_iso(cfg["milestones"]["FC"])
    if phase == "FC" and day < fc_date - timedelta(days=7) and "--force" not in args:
        say("提示: 今天(%s)早于 FC-7(%s)，日报尚未启动。确认要生成请加 --force"
            % (day, fc_date - timedelta(days=7)))
        raise SystemExit(3)

    day_dir = OUT_DIR / day.isoformat()
    day_dir.mkdir(parents=True, exist_ok=True)

    say("== %s 项目 %s 日报 (%s) ==" % (cfg["project_name"], phase, day))

    metrics = collect_metrics(cfg, phase, day, source, day_dir)
    counts = metrics.get("counts", {})
    cats = metrics.get("categories", {})

    # ---- JSON权威历史: 前一天 / 前两天 ----
    history_dir = cfg.get("history_json_dir", "data")
    data_dir = Path(history_dir)
    if not data_dir.is_absolute():
        data_dir = SKILL_DIR / data_dir
    prev = history_store.previous(cfg["jira_key"], day, 0, data_dir)
    prev2 = history_store.previous(cfg["jira_key"], day, 1, data_dir)

    def num(v, default=0):
        try:
            if v is None or v == "":
                return default
            return float(v)
        except (TypeError, ValueError):
            return default

    plans = cfg["plans"]
    prev_plan = (prev or {}).get("plan") or {}
    prev_actual = (prev or {}).get("actual") or {}
    prev2_actual = (prev2 or {}).get("actual") or {}
    prev_plan_fr = num(prev_plan.get("fr_development"), None)
    prev_plan_ck_sw = num(prev_plan.get("checklist_sw"), None)
    prev_plan_ck_val = num(prev_plan.get("checklist_val"), None)
    prev_plan_df = num(prev_plan.get("block_resolution"), None)
    prev_plan_ds = num(prev_plan.get("dsi_reduction"), None)
    prev_plan_vf = num(prev_plan.get("fr_verification"), None)

    fr_total = int(counts.get("fr_total") or 0)
    fr_undev = int(counts.get("fr_undev") or 0)
    fr_verified = int(counts.get("fr_verified") or 0)
    ck_total = int(counts.get("ck_total") or 0)
    ck_sw_left = int(counts.get("ck_sw_left") or 0)
    ck_val_left = int(counts.get("ck_val_left") or 0)
    block_count = int(counts.get(BLOCK_KEY[phase]) or 0)

    plan_fr_dev = plan_engine.today_plan(plans["fr_dev"], prev_plan_fr,
                                         num(prev_actual.get("fr_developed"), None),
                                         fr_undev)
    plan_fr_verify = plan_engine.today_plan(
        plans["fr_verify"], prev_plan_vf,
        num(prev_actual.get("fr_verified"), None), fr_total - fr_verified)
    plan_ck_sw = plan_engine.today_plan(
        plans["checklist"], prev_plan_ck_sw,
        num(prev_actual.get("checklist_sw_completed"), None), ck_sw_left)
    plan_ck_val = plan_engine.today_plan(
        plans["checklist"], prev_plan_ck_val,
        num(prev_actual.get("checklist_val_completed"), None), ck_val_left)
    plan_block = plan_engine.today_plan(
        plans[PLAN_KEY[phase]], prev_plan_df,
        num(prev_actual.get("block_resolved"), None), block_count)

    dsi = None
    if phase in ("SR4A", "SR5"):
        try:
            dsi = fetch_dsi.get_dsi(cfg["jira_key"])
            if dsi is None and cfg.get("project_name") != cfg["jira_key"]:
                # DSI接口部分项目只存中文项目名，不存JIRA KEY（如QDH/千岛湖）。
                dsi = fetch_dsi.get_dsi(cfg["project_name"])
        except Exception as e:
            say("DSI 获取失败: %r" % e)
    dsi_prev = num(prev_actual.get("dsi"), None) if prev else None
    dsi_prev2 = num(prev2_actual.get("dsi"), None) if prev2 else None
    if dsi is not None and dsi_prev is not None:
        dsi_reduce_today = round(dsi_prev - dsi, 2)
    else:
        dsi_reduce_today = 0
    prev_dsi_actual = None
    if dsi_prev is not None and dsi_prev2 is not None:
        prev_dsi_actual = round(dsi_prev2 - dsi_prev, 2)
    dsi_target = cfg["targets"].get("dsi_%s" % phase.lower())
    dsi_remaining = (None if (dsi is None or dsi_target is None) else
                     max(0.0, round(dsi - dsi_target, 2)))
    plan_dsi = plan_engine.today_plan(plans["dsi_reduce"], prev_plan_ds,
                                      prev_dsi_actual, dsi_remaining)

    fr_done_today = int(counts.get("fr_done_today") or 0)
    fr_verify_done_today = int(counts.get("fr_verify_done_today") or 0)
    ck_sw_done = int(counts.get("ck_sw_done_today") or 0)
    ck_val_done = int(counts.get("ck_val_done_today") or 0)
    block_solved = int(counts.get("block_solved_today") or 0)

    milestone = parse_iso(cfg["milestones"][phase])
    ctx = {
        "project": cfg["project_name"],
        "project_short": cfg.get("project_short") or cfg["project_name"],
        "spm": cfg["spm"], "vpm": cfg["vpm"],
        "idh": cfg.get("idh_name", "IDH"),
        "phase": phase,
        "date_full": "%d年%d月%d日" % (day.year, day.month, day.day),
        "date_md": "%d/%d" % (day.month, day.day),
        "date_md_cn": "%d月%d日" % (day.month, day.day),
        "milestone_md": "%d/%d" % (milestone.month, milestone.day),
        "targets": cfg["targets"],
        "sr4a_gate_mode": cfg.get("sr4a_gate_mode", "spec"),
        "template_mode": cfg.get("template_mode", "msg"),
        "fr_total": fr_total, "fr_undev": fr_undev,
        "fr_dev_rate": plan_engine.pct(fr_total - fr_undev, fr_total),
        "fr_done_today": fr_done_today,
        "plan_fr_dev": plan_fr_dev,
        "tomorrow_fr_dev": plan_engine.tomorrow_plan(plans["fr_dev"], plan_fr_dev,
                                                     fr_done_today, fr_undev),
        "fr_verified": fr_verified,
        "fr_verify_rate": plan_engine.pct(fr_verified, fr_total),
        "fr_verify_done_today": fr_verify_done_today,
        "plan_fr_verify": plan_fr_verify,
        "tomorrow_fr_verify": plan_engine.tomorrow_plan(
            plans["fr_verify"], plan_fr_verify, fr_verify_done_today,
            fr_total - fr_verified),
        "ck_total": ck_total,
        "ck_sw_left": ck_sw_left,
        "ck_sw_rate": plan_engine.pct(ck_total - ck_sw_left, ck_total),
        "ck_sw_done_today": ck_sw_done,
        "ck_val_left": ck_val_left,
        "ck_val_rate": plan_engine.pct(ck_total - ck_val_left, ck_total),
        "ck_val_done_today": ck_val_done,
        "plan_ck_sw": plan_ck_sw,
        "tomorrow_ck_sw": plan_engine.tomorrow_plan(
            plans["checklist"], plan_ck_sw, ck_sw_done, ck_sw_left),
        "plan_ck_val": plan_ck_val,
        "tomorrow_ck_val": plan_engine.tomorrow_plan(
            plans["checklist"], plan_ck_val, ck_val_done, ck_val_left),
        "dsi": dsi, "dsi_reduce_today": dsi_reduce_today, "plan_dsi": plan_dsi,
        "tomorrow_dsi": plan_engine.tomorrow_plan(
            plans["dsi_reduce"], plan_dsi, dsi_reduce_today, dsi_remaining),
        "block_count": block_count,
        "block_categories": cats.get(BLOCK_KEY[phase], {}),
        "block_category_map": cfg.get("block_category_map", {}),
        "block_solved_today": block_solved,
        "plan_block": plan_block,
        "tomorrow_block": plan_engine.tomorrow_plan(plans[PLAN_KEY[phase]],
                                                    plan_block, block_solved,
                                                    block_count),
        "open_defects": int(counts.get("open_defects") or 0),
    }

    html = rr.render(phase, ctx)
    out_html = day_dir / ("%s_report.html" % phase)
    out_html.write_text(html, encoding="utf-8")
    subj = rr.subject(ctx)
    (day_dir / "subject.txt").write_text(subj, encoding="utf-8")

    # ---- 控制台摘要 ----
    say("来源: %s | 历史数据: JSON (%s) | Excel镜像: %s" % (
        metrics.get("source", source), data_dir,
        "启用" if cfg.get("sync_excel", True) else "关闭"))
    say("FR开发: %s/%s = %s%% | 今日完成 %s / 计划 %s | 明日计划 %s" % (
        fr_total - fr_undev, fr_total, ctx["fr_dev_rate"], fr_done_today,
        plan_fr_dev, ctx["tomorrow_fr_dev"]))
    if phase in ("FC", "SR4A") and phase != "SR5":
        say("Checklist SW: 剩%s/%s = %s%% | 今日%s/计划%s/明日%s | "
            "VAL: 剩%s = %s%% | 今日%s/计划%s/明日%s"
            % (ctx["ck_sw_left"], ck_total, ctx["ck_sw_rate"], ck_sw_done,
               plan_ck_sw, ctx["tomorrow_ck_sw"], ctx["ck_val_left"],
               ctx["ck_val_rate"], ck_val_done, plan_ck_val,
               ctx["tomorrow_ck_val"])
            if phase == "FC" or cfg.get("sr4a_gate_mode") == "template"
            else "FR验证: %s/%s = %s%% | 今日验证 %s / 计划 %s" % (
                fr_verified, fr_total, ctx["fr_verify_rate"], fr_verify_done_today,
                plan_fr_verify))
    if phase in ("SR4A", "SR5"):
        say("DSI: %s (目标≤%s) | 今日消减 %s / 计划 %s | 明日计划 %s" % (
            ctx["dsi"], cfg["targets"]["dsi_%s" % phase.lower()],
            dsi_reduce_today, plan_dsi, ctx["tomorrow_dsi"]))
    say("Block %s: %s 个 | 今日解决 %s | 明日计划 %s | 分类:\n%s" % (
        phase, block_count, block_solved, ctx["tomorrow_block"],
        rr.cat_text(ctx["block_categories"], ctx["block_category_map"], html=False)))
    say("HTML -> %s" % out_html)
    say("SUBJECT -> %s" % subj)

    ctx_path = day_dir / ("ctx_%s.json" % phase)
    ctx_path.write_text(json.dumps(ctx, ensure_ascii=False, indent=2), encoding="utf-8")

    if "--send" in args or "--auto-send" in args:
        send_mail.create_mail(cfg["to"], cfg.get("cc", []), subj, html,
                              auto_send="--auto-send" in args)
        say("已调起 Outlook，请人工确认后发送。")

    if "--record" in args:
        actual = {
            "fr_developed": fr_done_today,
            "fr_verified": fr_verify_done_today if phase == "SR4A" else None,
            "checklist_sw_completed": ck_sw_done if phase == "FC" else None,
            "checklist_val_completed": ck_val_done if phase == "FC" else None,
            "block_resolved": block_solved,
            "dsi": dsi,
        }
        plan = {
            "fr_development": plan_fr_dev,
            "fr_verification": plan_fr_verify if phase == "SR4A" else None,
            "checklist_sw": plan_ck_sw if phase == "FC" else None,
            "checklist_val": plan_ck_val if phase == "FC" else None,
            "block_resolution": plan_block,
            "dsi_reduction": plan_dsi if phase in ("SR4A", "SR5") else None,
        }
        snapshot = {
            "fr_total": fr_total,
            "fr_undeveloped": fr_undev,
            "fr_verified_total": fr_verified if phase == "SR4A" else None,
            "checklist_total": ck_total if phase == "FC" else None,
            "checklist_sw_remaining": ck_sw_left if phase == "FC" else None,
            "checklist_val_remaining": ck_val_left if phase == "FC" else None,
            "block_remaining": block_count,
            "dsi_gap": dsi_remaining,
        }
        record = history_store.make_record(
            project_name=cfg["project_name"], jira_key=cfg["jira_key"], day=day,
            phase=phase, actual=actual, plan=plan, snapshot=snapshot,
            source={"jira": metrics.get("source", source),
                    "dsi": "get_project_dsi2" if dsi is not None else None})
        json_path, backup = history_store.commit(record, data_dir)
        say("已原子提交JSON历史: %s" % json_path)
        if backup:
            say("已备份覆盖前版本: %s" % backup)
        retention_days = int(cfg.get("history_retention_days", 7))
        deleted = history_store.prune(cfg["jira_key"], day, retention_days, data_dir)
        say("JSON历史保留最近%s天，本次自动删除%s个过期文件。" % (
            retention_days, len(deleted)))

        if cfg.get("sync_excel", True):
            px = cfg.get("history_excel") or "History data.xlsx"
            xp = Path(px)
            if not xp.is_absolute():
                xp = ps.WS_DIR / px
            try:
                row, removed_rows = history_excel.upsert_record(
                    xp, record, retention_days)
                say("已同步History data.xlsx镜像第 %d 行，并清理%d行过期数据: %s" % (
                    row, removed_rows, xp))
            except Exception as exc:
                say("警告: JSON已提交，但History data.xlsx镜像同步失败: %r" % exc)


if __name__ == "__main__":
    main()
