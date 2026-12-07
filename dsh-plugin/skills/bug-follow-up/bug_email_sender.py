#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI 项目任务跟催 - Python 自动推送脚本（与 AI 项目任务跟催 Skill 的 MCP 方式逻辑对齐）

本脚本是本 Skill 唯一的 Python 入口（V2.9 起合并全部历史脚本）：
    跟催(follow) + 日报(daily) 双模式；发送支持 notify MCP / Outlook / SMTP 三通道。

功能：
    1. 调用 JIRA REST API 查询指定项目的待解决 Defect 与未完成 FR
    2. 按 Block 维度筛选重点问题（SR4A: Additional CEA Comment 含 "Block SR4A"；
       TA: Additional CEA Comment 含 "Block TA"（不要求 Main CEA Comment="Block"）；
       SR5: Main CEA Comment="Block" 且 Additional CEA Comment 含 "Block TA"，均不区分大小写）
    3. 按责任人分组，构建 HTML 邮件（含 FR 表 + Block 表 + 其他 + 一周以上）
    4. 通过 notify MCP / 本机 Outlook / SMTP 发送邮件（支持正式发送 / 测试发送 / 仅打印）

与 SKILL.md（V2.9）的对应关系：
    - Step 0 阶段判定（AI 层）：读 Confluence SR 时间点 → today<SR4A 用 sr4a；SR4A≤today<SR5 用 ta；
      调用本脚本时通过 --block-type 传入判定结果
    - Step 2 查询 Defect：JQL = project = {项目名} AND issuetype = Defect AND status in (Assigned, Opened, Resolve)
                      排除 Verified_SW 状态
    - Step 2b 查询 FR：JQL = project = {项目名} AND issuetype = FR AND status in ("Assigned", "Defined", "In Work")（严格三状态，全部加引号）
    - Step 3 筛选：Block SR4A / Block TA / Block SR5 判定（见 is_block）
    - Step 4 分组：按 assignee 分组（Defect 与 FR 分别入 block/other/weekly 与 fr 桶）
    - Step 6 HTML：与 SKILL.md 模板一致；统计数字严格等于各表格实际行数；第2/3/4节问题表（Block/其他/一周以上）均含截止日期/超期列
    - 一周以上：今日日期 - 创建日期 > 7 天；超期：今日日期 - 创建日期 > 3 天
    - 日报（daily）：Block 统计列名随 --block-type 动态切换（解决/剩余 Block{标签}问题数量）

JIRA 鉴权解析链（Bearer）：
    环境变量 JIRA_BASIC_TOKEN → ~/.workbuddy/mcp.json 中 mcpServers[*].env.JIRA_PERSONAL_TOKEN

用法：
    python bug_email_sender.py --project B3F                          # 正式发送（Outlook）
    python bug_email_sender.py --project B3F --method notify          # 通过 notify MCP 发送
    python bug_email_sender.py --project B3F --test                   # 仅发测试邮箱
    python bug_email_sender.py --project B3F --dry-run                # 只打印统计，不发送不落盘
    python bug_email_sender.py --project B3F --block-type sr5         # Block 维度选 SR5
    python bug_email_sender.py --project B3F --block-type ta          # Block 维度选 TA（SR4A~SR5 阶段）
    python bug_email_sender.py --project B3F --mode daily             # Bug 日报模式
"""

import argparse
import base64
import datetime as dt
import html
import json
import os
import re
import smtplib
import sys
import urllib.request
import uuid
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Dict, List, Optional

import requests

try:
    import win32com.client
    HAS_WIN32COM = True
except ImportError:
    HAS_WIN32COM = False

# =============================================================================
# CONFIG —— 请按需填写（也可通过同名环境变量覆盖）
# =============================================================================
CONFIG = {
    # ---- JIRA ----
    "JIRA_BASE_URL": os.getenv("JIRA_BASE_URL", "https://jira.tcl.com"),
    # JIRA Cloud 常用 Basic Auth：邮箱 + API Token
    "JIRA_EMAIL": os.getenv("JIRA_EMAIL", "your_email@tcl.com"),
    "JIRA_API_TOKEN": os.getenv("JIRA_API_TOKEN", "your_api_token"),
    # 若使用 Bearer Token 方式，填下方并在 AUTH_TYPE 设为 "bearer"
    "JIRA_BEARER_TOKEN": os.getenv("JIRA_BEARER_TOKEN", ""),
    "JIRA_BASIC_TOKEN": os.getenv("JIRA_BASIC_TOKEN", ""),  # 直接作为 Bearer 凭证的原始 token（如 mcp-atlassian 的 JIRA_PERSONAL_TOKEN）
    "JIRA_API_VERSION": os.getenv("JIRA_API_VERSION", "2"),  # JIRA Cloud 用 3，Server 用 2
    "JIRA_AUTH_TYPE": os.getenv("JIRA_AUTH_TYPE", "basic"),  # "basic" 或 "bearer"

    # ---- 待查询字段（与 SKILL.md Step 2 一致）----
    "JIRA_FIELDS": "summary,status,created,assignee,customfield_11539,customfield_11518,customfield_11550",

    # ---- Block SR4A 判定关键字（不区分大小写）----
    "BLOCK_SR4A_KEYWORD": "block sr4a",

    # ---- Block TA 判定关键字（SR4A~SR5 阶段使用）：仅看 Additional CEA Comment(11518)，不要求 Main CEA Comment ----
    "BLOCK_TA_KEYWORD": "block ta",

    # ---- Block SR5 判定：Main CEA Comment(11539) 等于 "Block" 且 Additional CEA Comment(11518) 含 "block ta" ----
    "BLOCK_SR5_MAIN_KEYWORD": "block",   # Main CEA Comment 精确等于（不区分大小写）
    "BLOCK_SR5_ADD_KEYWORD": "block ta",  # Additional CEA Comment 含此串（不区分大小写）

    # ---- Block 维度标签（用于邮件标题/列名，随 --block-type 切换）----
    "BLOCK_LABELS": {"sr4a": "Block SR4A", "ta": "Block TA", "sr5": "Block SR5"},

    # ---- 未完成 FR（issuetype = FR）：严格限定 Assigned/Defined/In Work 三状态，不含其他 ----
    # 三者全部加引号写入 JQL：Defined 是 JQL 保留词、In Work 含空格，否则报 400。
    "FR_STATUSES": ["Assigned", "Defined", "In Work"],  # 严格限定的「未完成 FR」三状态（全部加引号写入 JQL）

    # ---- 问题截止日期 / 超期（第2/3/4节缺陷表）----
    # 若缺陷已设置 Deadline（customfield_11550），则截止日期=Deadline、超期=今日>Deadline；
    # 否则回退以下规则：截止日期=创建日期+DEADLINE_DAYS 天、超期=今日-创建日期>OVERDUE_DAYS 天。
    "DEADLINE_DAYS": 3,
    "OVERDUE_DAYS": 3,

    # ---- 一周以上阈值（天）----
    "WEEKLY_PLUS_DAYS": 7,

    # ---- 日报模式：视为"解决"的终止状态（status CHANGED TO 这些状态 且 变更发生在当天）----
    "RESOLVED_STATUSES": ["Verified_SW", "Verified", "Delivered", "已关闭"],

    # ---- 日报模式查询字段 ----
    "DAILY_FIELDS": "summary,status,created,assignee,customfield_11518,customfield_11539,updated",

    # ---- SMTP ----
    "SMTP_HOST": os.getenv("SMTP_HOST", "smtp.tcl.com"),
    "SMTP_PORT": int(os.getenv("SMTP_PORT", "465")),
    "SMTP_USE_SSL": os.getenv("SMTP_USE_SSL", "true").lower() in ("1", "true", "yes"),
    "SMTP_USER": os.getenv("SMTP_USER", "your_email@tcl.com"),
    "SMTP_PASSWORD": os.getenv("SMTP_PASSWORD", "your_smtp_password"),
    "FROM_ADDR": os.getenv("FROM_ADDR", "your_email@tcl.com"),

    # ---- notify MCP（--method notify 时使用，SKILL.md Step 7a/7b 的脚本化实现）----
    "NOTIFY_URL": os.getenv("NOTIFY_URL", "http://10.145.4.116:5235/gateway/ump-notification/mcp"),
    "NOTIFY_TIMEOUT": int(os.getenv("NOTIFY_TIMEOUT", "30")),

    # ---- 固定抄送人（与 SKILL.md 一致）----
    "FIXED_CC": ["ry@incartech.cn", "sunming@incartech.cn", "linxiao.lan@tcl.com"],

    # ---- 测试邮箱（--test 时使用）----
    "TEST_EMAIL": os.getenv("TEST_EMAIL", "linxiao.lan@tcl.com"),
}

JIRA_DOMAIN = "https://jira.tcl.com/browse/"


# =============================================================================
# JIRA 查询
# =============================================================================
_TOKEN_CACHE: Optional[str] = None


def _resolve_basic_token() -> str:
    """解析 JIRA Bearer token（带缓存）：
    1. 环境变量 JIRA_BASIC_TOKEN（CONFIG 已从 env 读入）；
    2. 回退读取 ~/.workbuddy/mcp.json 中 mcpServers[*].env.JIRA_PERSONAL_TOKEN
       （即 mcp-atlassian 配置的 JIRA_PERSONAL_TOKEN）。
    """
    global _TOKEN_CACHE
    if _TOKEN_CACHE is not None:
        return _TOKEN_CACHE
    token = CONFIG["JIRA_BASIC_TOKEN"]
    if not token:
        cfg_path = os.path.expanduser("~/.workbuddy/mcp.json")
        try:
            with open(cfg_path, encoding="utf-8") as fh:
                data = json.load(fh)
            for srv in (data.get("mcpServers") or {}).values():
                env = srv.get("env") or {}
                if env.get("JIRA_PERSONAL_TOKEN"):
                    token = env["JIRA_PERSONAL_TOKEN"]
                    break
        except Exception as exc:
            print(f"[WARN] 读取 {cfg_path} 失败: {exc}")
    _TOKEN_CACHE = token or ""
    return _TOKEN_CACHE


def _jira_headers() -> Dict[str, str]:
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if _resolve_basic_token():
        headers["Authorization"] = f"Bearer {_resolve_basic_token()}"
    elif CONFIG["JIRA_AUTH_TYPE"] == "bearer" and CONFIG["JIRA_BEARER_TOKEN"]:
        headers["Authorization"] = f"Bearer {CONFIG['JIRA_BEARER_TOKEN']}"
    elif CONFIG["JIRA_EMAIL"] and CONFIG["JIRA_API_TOKEN"]:
        token = base64.b64encode(
            f"{CONFIG['JIRA_EMAIL']}:{CONFIG['JIRA_API_TOKEN']}".encode()
        ).decode()
        headers["Authorization"] = f"Basic {token}"
    return headers


def jira_search(project: str) -> List[dict]:
    """分页拉取全部待解决 Defect，并排除 Verified_SW。"""
    url = f"{CONFIG['JIRA_BASE_URL'].rstrip('/')}/rest/api/{CONFIG['JIRA_API_VERSION']}/search"
    jql = (
        f"project = {project} AND issuetype = Defect "
        f"AND status in (Assigned, Opened, Resolve)"
    )
    all_issues: List[dict] = []
    start_at = 0
    max_results = 50
    while True:
        payload = {
            "jql": jql,
            "fields": [f.strip() for f in CONFIG["JIRA_FIELDS"].split(",")],
            "startAt": start_at,
            "maxResults": max_results,
        }
        resp = requests.post(url, headers=_jira_headers(), json=payload, timeout=120)
        resp.raise_for_status()
        data = resp.json()
        issues = data.get("issues", [])
        for it in issues:
            # 排除 Verified_SW 状态（SKILL.md Step 2 要求）
            status_name = (it.get("fields", {}).get("status") or {}).get("name", "")
            if status_name == "Verified_SW":
                continue
            all_issues.append(it)
        if len(issues) < max_results:
            break
        start_at += max_results
    return all_issues


def jira_search_fr(project: str) -> List[dict]:
    """分页拉取未完成 FR（issuetype = FR，严格限定为 Assigned / Defined / In Work）。

    说明：按用户定义，「未完成 FR」仅指这三个状态的 FR，不包含其他状态
    （如 Delivered / Postponed / 已关闭 等）。三个状态名全部加引号——
    \"Defined\" 是 JQL 保留词、\"In Work\" 含空格，不加引号会导致 400。
    """
    url = f"{CONFIG['JIRA_BASE_URL'].rstrip('/')}/rest/api/{CONFIG['JIRA_API_VERSION']}/search"
    statuses = ", ".join(f'"{s}"' for s in CONFIG["FR_STATUSES"])
    jql = (
        f"project = {project} AND issuetype = FR "
        f"AND status in ({statuses})"
    )
    all_issues: List[dict] = []
    start_at = 0
    max_results = 50
    while True:
        payload = {
            "jql": jql,
            "fields": [f.strip() for f in CONFIG["JIRA_FIELDS"].split(",")],
            "startAt": start_at,
            "maxResults": max_results,
        }
        resp = requests.post(url, headers=_jira_headers(), json=payload, timeout=120)
        resp.raise_for_status()
        issues = resp.json().get("issues", [])
        all_issues.extend(issues)
        if len(issues) < max_results:
            break
        start_at += max_results
    return all_issues


def jira_search_jql(jql: str, fields: List[str]) -> List[dict]:
    """按任意 JQL 分页查询（日报模式使用，如 status CHANGED TO ... AFTER startOfDay()）。"""
    url = f"{CONFIG['JIRA_BASE_URL'].rstrip('/')}/rest/api/{CONFIG['JIRA_API_VERSION']}/search"
    all_issues: List[dict] = []
    start_at = 0
    max_results = 50
    while True:
        payload = {
            "jql": jql,
            "fields": [f.strip() for f in fields],
            "startAt": start_at,
            "maxResults": max_results,
        }
        resp = requests.post(url, headers=_jira_headers(), json=payload, timeout=120)
        resp.raise_for_status()
        issues = resp.json().get("issues", [])
        all_issues.extend(issues)
        if len(issues) < max_results:
            break
        start_at += max_results
    return all_issues


def _mcp_issue_to_rest(it: dict) -> dict:
    """将 JIRA MCP 返回的扁平 issue 归一化为脚本期望的 REST 结构（含 fields）。

    兼容多种扁平格式：
    - status: dict{name}/str；assignee: dict{display_name,email}/str/None
    - 经办人别名：assignee_display / assignee_email；CEA 别名：cea_comment / main_cea_comment
    """
    if "fields" in it:
        return it
    a = it.get("assignee")
    if isinstance(a, dict):
        assignee = {
            "displayName": a.get("display_name") or a.get("displayName"),
            "emailAddress": a.get("email") or a.get("emailAddress"),
        }
    elif isinstance(a, str):
        assignee = {
            "displayName": a,
            "emailAddress": it.get("email") or it.get("assignee_email") or "",
        }
    else:
        assignee = {
            "displayName": it.get("assignee_display") or it.get("assignee_name"),
            "emailAddress": it.get("email") or it.get("assignee_email") or "",
        }

    s = it.get("status")
    if isinstance(s, dict):
        status_name = s.get("name") or s.get("value")
    else:
        status_name = s

    def cf(*names):
        for n in names:
            v = it.get(n)
            if v is not None:
                if isinstance(v, dict):
                    val = v.get("value")
                    if isinstance(val, dict):
                        return val.get("value") or val.get("displayName")
                    return val
                return v
        return None

    return {
        "key": it.get("key") or it.get("issue_key"),
        "fields": {
            "summary": it.get("summary"),
            "status": {"name": status_name},
            "created": it.get("created"),
            "updated": it.get("updated"),
            "assignee": assignee,
            "customfield_11518": cf("customfield_11518", "cea_comment"),
            "customfield_11539": cf("customfield_11539", "main_cea_comment"),
        },
    }


def _normalize_issues(items) -> List[dict]:
    return [_mcp_issue_to_rest(x) for x in items]


def build_resolved_jql(project: str, target_date: str = None) -> str:
    """指定报告日（YYYY-MM-DD）解决的 JQL：当天从待解决状态变更为任一终止状态。

    target_date 缺省为今天（用 startOfDay() 到当前）。
    指定历史日期时用日期字面量框定 [target_date 00:00, next_day 00:00) 时间窗。
    """
    if target_date:
        next_day = (dt.date.fromisoformat(target_date) + dt.timedelta(days=1)).isoformat()
        window = f'AFTER "{target_date}" BEFORE "{next_day}"'
    else:
        window = "AFTER startOfDay()"
    terms = " OR ".join(
        f'status CHANGED TO "{s}" {window}' for s in CONFIG["RESOLVED_STATUSES"]
    )
    return (
        f"project = {project} AND issuetype = Defect "
        f'AND status WAS IN (Assigned, Opened, Resolve) BEFORE startOfDay() '
        f"AND ({terms})"
    )


def jira_get_issue_changelog(issue_key: str) -> List[dict]:
    """取单个 issue 的完整 changelog histories。（expand=changelog 在 search 接口不可用）"""
    url = f"{CONFIG['JIRA_BASE_URL'].rstrip('/')}/rest/api/{CONFIG['JIRA_API_VERSION']}/issue/{issue_key}"
    resp = requests.get(url, headers=_jira_headers(),
                        params={"expand": "changelog"}, timeout=120)
    resp.raise_for_status()
    return (resp.json().get("changelog") or {}).get("histories", [])


def verify_resolved_by_changelog(issues: List[dict], target_date: str = None) -> List[dict]:
    """用 changelog 精确校验「当天解决」集合，剔除 build_resolved_jql() 的虚高结果。

    build_resolved_jql() 依赖的 `status WAS IN (...) BEFORE startOfDay()` 是「历史曾经」
    语义（曾处于该状态），而非「截至某时点处于该状态」，会把早已解决的 issue 一并捞回。
    本函数逐条读取 changelog，只保留当天存在
        from ∈ (Assigned, Opened, Resolve) → to ∈ RESOLVED_STATUSES
    状态流转的 issue。
    """
    open_statuses = {"Assigned", "Opened", "Resolve"}
    done_statuses = set(CONFIG["RESOLVED_STATUSES"])
    day = target_date or dt.date.today().isoformat()

    verified, dropped = [], []
    for it in issues:
        key = it.get("key")
        try:
            histories = jira_get_issue_changelog(key)
        except Exception as exc:  # 读取失败时保守保留，避免漏报
            print(f"[WARN] 读取 {key} changelog 失败，按原结果保留：{exc}")
            verified.append(it)
            continue
        hit = False
        for h in histories:
            if (h.get("created") or "")[:10] != day:
                continue
            for item in h.get("items") or []:
                if item.get("field") != "status":
                    continue
                if item.get("fromString") in open_statuses and item.get("toString") in done_statuses:
                    hit = True
                    break
            if hit:
                break
        if hit:
            verified.append(it)
        else:
            dropped.append(key)

    if dropped:
        print(f"[INFO] changelog 校验：剔除 {len(dropped)} 条非当日解决 "
              f"（{', '.join(dropped[:10])}{' ...' if len(dropped) > 10 else ''}）")
    print(f"[INFO] changelog 校验后当天解决 {len(verified)} 条（原 {len(issues)} 条）")
    return verified


def build_fr_dev_jql(project: str, target_date: str = None) -> str:
    """当天 FR 开发完成（走到 Verified_SW 及之后状态）的 JQL。

    定义：当天从 Assigned/Defined/In Work 状态走到 Verified_SW 及之后
    （即 RESOLVED_STATUSES：Verified_SW/Verified/Delivered/已关闭）状态的 FR。
    FR_STATUSES 三者全部加引号（Defined 是 JQL 保留词、In Work 含空格）。
    """
    if target_date:
        next_day = (dt.date.fromisoformat(target_date) + dt.timedelta(days=1)).isoformat()
        window = f'AFTER "{target_date}" BEFORE "{next_day}"'
        before = f'BEFORE "{target_date}"'
    else:
        window = "AFTER startOfDay()"
        before = "BEFORE startOfDay()"
    fr_statuses = ", ".join(f'"{s}"' for s in CONFIG["FR_STATUSES"])
    terms = " OR ".join(
        f'status CHANGED TO "{s}" {window}' for s in CONFIG["RESOLVED_STATUSES"]
    )
    return (
        f"project = {project} AND issuetype = FR "
        f"AND status WAS IN ({fr_statuses}) {before} "
        f"AND ({terms})"
    )


# =============================================================================
# 筛选规则
# =============================================================================
def _parse_created(created_iso: str) -> dt.date:
    """解析 JIRA ISO 时间（兼容 Z 结尾及 +0800 无冒号偏移）。"""
    s = created_iso.replace("Z", "+00:00")
    s = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", s)
    return dt.datetime.fromisoformat(s).date()


def _parse_deadline(raw) -> Optional[dt.date]:
    """解析 JIRA Deadline 字段（customfield_11550）。

    Deadline 一般是日期选择器的纯日期串（如 "2026-07-25"），也可能带时间/时区。
    解析失败或为空返回 None（调用方回退到"创建+3天"规则）。
    """
    if not raw:
        return None
    s = str(raw).strip()
    if not s:
        return None
    if "T" in s or ("+" in s and s.count(":") < 2) or s.endswith("Z"):
        s = s.replace("Z", "+00:00")
        s = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", s)
        try:
            return dt.datetime.fromisoformat(s).date()
        except ValueError:
            pass
    try:
        return dt.date.fromisoformat(s[:10])
    except ValueError:
        return None


def is_block_sr4a(issue: dict) -> bool:
    """Block SR4A 判定：Additional CEA Comment (customfield_11518) 含关键字（不区分大小写）。"""
    val = _cf(issue.get("fields", {}), "customfield_11518", "Additional CEA Comment")
    if not val:
        return False
    return CONFIG["BLOCK_SR4A_KEYWORD"] in str(val).lower()


def _assignee_name(issue: dict) -> str:
    """取 issue 经办人显示名（缺省 '未分配'）。"""
    return (issue.get("fields", {}).get("assignee") or {}).get("displayName")


def _get_cf_value(raw):
    """从 JIRA custom field 值中提取实际值。

    JIRA REST API 返回的 customfield_11539（Main CEA Comment）是 dict 类型
    如 {'value': 'BLOCK', 'id': '11515', ...}，不是纯字符串。
    需提取 value 字段后再做比较，否则 str(dict) 永远不等于 'block'。
    """
    if raw is None:
        return None
    if isinstance(raw, dict):
        val = raw.get("value")
        if isinstance(val, dict):
            return val.get("value") or val.get("displayName")
        return val
    return raw


def _cf(f: dict, *names):
    """按候选字段名依次取值并解包 {value:...} 结构。

    同时兼容 customfield_11518/11539（原始 JIRA key）与
    'Additional CEA Comment' / 'Main CEA Comment'（display name，MCP 数据可能出现）。
    """
    for n in names:
        if n in f and f[n] is not None:
            return _get_cf_value(f[n])
    return None


def is_block_sr5(issue: dict) -> bool:
    """Block SR5 判定：Main CEA Comment(11539) 等于 'Block' 且 Additional CEA Comment(11518) 含 'block ta'（不区分大小写）。

    注意：customfield_11539 从 JIRA REST API 返回时是 dict 类型
    如 {'value': 'BLOCK', 'id': '11515', ...}，需用 _get_cf_value() 提取 value 字段。
    """
    f = issue.get("fields", {})
    main = _cf(f, "customfield_11539", "Main CEA Comment")
    add = _cf(f, "customfield_11518", "Additional CEA Comment")
    main_ok = (str(main).strip().lower() == CONFIG["BLOCK_SR5_MAIN_KEYWORD"]) if main else False
    add_ok = (CONFIG["BLOCK_SR5_ADD_KEYWORD"] in str(add).lower()) if add else False
    return main_ok and add_ok


def is_block_ta(issue: dict) -> bool:
    """Block TA 判定（SR4A~SR5 阶段）：Additional CEA Comment(11518) 含 'block ta'（不区分大小写），
    不要求 Main CEA Comment='Block'（与 Block SR5 定义的差别）。"""
    val = _cf(issue.get("fields", {}), "customfield_11518", "Additional CEA Comment")
    if not val:
        return False
    return CONFIG["BLOCK_TA_KEYWORD"] in str(val).lower()


def is_block(issue: dict, block_type: str = "sr4a") -> bool:
    """按展示维度选择 Block 判定（sr4a / ta / sr5），block_type 由 Step 0 阶段判定结果传入。"""
    if block_type == "sr5":
        return is_block_sr5(issue)
    if block_type == "ta":
        return is_block_ta(issue)
    return is_block_sr4a(issue)


def is_weekly_plus(issue: dict, today: dt.date) -> bool:
    created_raw = issue["fields"].get("created")
    if not created_raw:
        return False
    return (today - _parse_created(created_raw)).days > CONFIG["WEEKLY_PLUS_DAYS"]


# =============================================================================
# 分组
# =============================================================================
def group_defects(issues: List[dict], block_type: str = "sr4a") -> Dict[str, dict]:
    groups: Dict[str, dict] = {}
    for it in issues:
        f = it["fields"]
        assignee = f.get("assignee") or {}
        name = assignee.get("displayName") or "未分配"
        email = assignee.get("emailAddress") or assignee.get("email") or ""
        g = groups.setdefault(
            name, {"email": email, "block": [], "other": [], "weekly": [], "fr": []}
        )
        if is_block(it, block_type):
            g["block"].append(it)
        else:
            g["other"].append(it)
        if is_weekly_plus(it, dt.date.today()):
            g["weekly"].append(it)
    return groups


def group_fr(fr_issues: List[dict]) -> Dict[str, dict]:
    groups: Dict[str, dict] = {}
    for it in fr_issues:
        f = it["fields"]
        assignee = f.get("assignee") or {}
        name = assignee.get("displayName") or "未分配"
        email = assignee.get("emailAddress") or assignee.get("email") or ""
        g = groups.setdefault(
            name, {"email": email, "block": [], "other": [], "weekly": [], "fr": []}
        )
        g["fr"].append(it)
    return groups


def merge_groups(defect_groups: Dict[str, dict], fr_groups: Dict[str, dict]) -> Dict[str, dict]:
    for name, g in fr_groups.items():
        target = defect_groups.setdefault(
            name, {"email": g["email"], "block": [], "other": [], "weekly": [], "fr": []}
        )
        target["fr"] = g["fr"]
        if not target["email"] and g["email"]:
            target["email"] = g["email"]
    return defect_groups


# =============================================================================
# HTML 构建（与 SKILL.md Step 6 模板一致）
# =============================================================================
def _row(issue: dict, with_deadline: bool = False) -> str:
    f = issue["fields"]
    key = issue["key"]
    created_raw = f.get("created")
    if created_raw:
        created_date = _parse_created(created_raw)
        created = created_date.strftime("%Y-%m-%d")
    else:
        created_date = None
        created = ""
    summary = html.escape(f.get("summary") or "")
    status = html.escape((f.get("status") or {}).get("name") or "")
    assignee = html.escape((f.get("assignee") or {}).get("displayName") or "")
    link = f"{JIRA_DOMAIN}{key}"
    cells = (
        f"<td><a href='{link}'>{key}</a></td>"
        f"<td>{created}</td>"
        f"<td>{summary}</td>"
        f"<td>{status}</td>"
        f"<td>{assignee}</td>"
    )
    if with_deadline:
        dl = _parse_deadline(f.get("customfield_11550"))
        if dl is not None:
            # 已有 Deadline：截止日期以 Deadline 为准，超期以是否超过 Deadline 判定
            deadline = dl.strftime("%Y-%m-%d")
            overdue = (dt.date.today() - dl).days > 0
        elif created_date is not None:
            # 未设置 Deadline：回退为创建日期 + 3 天（原规则）
            deadline = (created_date + dt.timedelta(days=CONFIG["DEADLINE_DAYS"])).strftime("%Y-%m-%d")
            overdue = (dt.date.today() - created_date).days > CONFIG["OVERDUE_DAYS"]
        else:
            deadline = ""
            overdue = False
        overdue_cell = "<span class='highlight-red'>已超期</span>" if overdue else "未超期"
        cells += f"<td>{deadline}</td><td>{overdue_cell}</td>"
    return f"<tr>{cells}</tr>"


def _table(rows: List[str], with_deadline: bool = False) -> str:
    extra = "<th>问题截止日期</th><th>是否超期</th>" if with_deadline else ""
    head = (
        "<thead><tr>"
        "<th>问题关键字</th><th>创建时间</th><th>概要</th>"
        "<th>状态</th><th>经办人</th>"
        f"{extra}"
        "</tr></thead>"
    )
    body = "<tbody>" + "".join(rows) + "</tbody>" if rows else ""
    return f"<table>{head}{body}</table>"


def build_html(project: str, name: str, g: dict,
               block_title: str = "当前重点Block SR4A问题",
               block_label: str = "Block SR4A",
               with_deadline: bool = True) -> str:
    f_count = len(g.get("fr", []))
    y = len(g["block"]) + len(g["other"])
    x = len(g["block"])
    z = len(g["weekly"])

    fr_rows = [_row(it) for it in g.get("fr", [])]
    block_rows = [_row(it, with_deadline=with_deadline) for it in g["block"]]
    other_rows = [_row(it, with_deadline=with_deadline) for it in g["other"]]
    weekly_rows = [_row(it, with_deadline=with_deadline) for it in g["weekly"]]

    fr_section = (
        _table(fr_rows)
        if fr_rows
        else "<p>当前无未完成FR。</p>"
    )
    block_section = (
        _table(block_rows, with_deadline=with_deadline)
        if block_rows
        else f"<p>当前无{block_label}问题。</p>"
    )
    other_section = (
        _table(other_rows, with_deadline=with_deadline)
        if other_rows
        else "<p>当前无其他未解问题。</p>"
    )
    weekly_section = (
        _table(weekly_rows, with_deadline=with_deadline)
        if weekly_rows
        else "<p>当前无一周以上未解决问题。</p>"
    )

    return f"""<!DOCTYPE html>
<html lang='zh-CN'>
<head><meta charset='UTF-8'>
<style>
body{{padding:25px 35px;line-height:1.8;font-size:15px;font-family:'Microsoft YaHei','微软雅黑',sans-serif;color:#222}}
.highlight-red{{color:#ff0000;font-weight:bold}}
h2{{font-size:16px;margin:22px 0 10px;background-color:#f6f6f6;padding:6px 12px}}
table{{border-collapse:collapse;width:100%;margin-top:10px;margin-bottom:15px;font-size:14px}}
th,td{{border:1px solid #ccc;padding:8px 10px;text-align:left;vertical-align:top}}
th{{background-color:#f6f6f6;font-weight:bold;text-align:center}}
.footer{{margin-top:30px;color:#888;font-size:13px}}
</style></head>
<body>
<p>{html.escape(name)}您好，</p>
<p>以下为<span class='highlight-red'>{html.escape(project)}</span>项目分配给您的待完成FR和Defect。当前未完成FR共<span class='highlight-red'>{f_count}</span>个；未解决问题共<span class='highlight-red'>{y}</span>个，其中未解{block_label}问题共<span class='highlight-red'>{x}</span>个，一周以上未解决问题共<span class='highlight-red'>{z}</span>个，请您尽快处理相关软件需求和问题。</p>
<h2>1. 当前未完成FR</h2>
{fr_section}
<h2>2. 当前重点{block_label}问题<span class='highlight-red'>（优先解决）</span></h2>
{block_section}
<h2>3. 其他未解问题</h2>
{other_section}
<h2>4. 一周以上未解决问题</h2>
{weekly_section}
<div class='footer'><p>此邮件由AI 项目任务跟踪系统自动发送。</p></div>
</body></html>"""


def build_subject(project: str) -> str:
    today = dt.date.today()
    return f"{project}项目今日待解决FR & Defect信息-{today.month}/{today.day}"


def build_daily_subject(project: str, target_date: str = None) -> str:
    d = dt.date.fromisoformat(target_date) if target_date else dt.date.today()
    return f"{project}项目FR开发&Bug日报-{d.month}/{d.day}"


def compute_daily_stats(resolved: List[dict], remaining: List[dict], block_type: str = "sr4a") -> dict:
    """按经办人统计：当天解决数 / 解决Block数（维度由 block_type 决定），以及该经办人当前剩余数 / 剩余Block数。"""
    per_assignee: Dict[str, dict] = {}
    for it in resolved:
        f = it.get("fields", {})
        name = (f.get("assignee") or {}).get("displayName") or "未分配"
        d = per_assignee.setdefault(
            name, {"resolved_total": 0, "resolved_block": 0, "rem_total": 0, "rem_block": 0}
        )
        d["resolved_total"] += 1
        if is_block(it, block_type):
            d["resolved_block"] += 1
    for it in remaining:
        f = it.get("fields", {})
        name = (f.get("assignee") or {}).get("displayName") or "未分配"
        d = per_assignee.setdefault(
            name, {"resolved_total": 0, "resolved_block": 0, "rem_total": 0, "rem_block": 0}
        )
        d["rem_total"] += 1
        if is_block(it, block_type):
            d["rem_block"] += 1
    resolved_total = len(resolved)
    resolved_block = sum(1 for it in resolved if is_block(it, block_type))
    rem_total = len(remaining)
    rem_block = sum(1 for it in remaining if is_block(it, block_type))
    return {
        "per_assignee": per_assignee,
        "resolved_total": resolved_total,
        "resolved_block": resolved_block,
        "rem_total": rem_total,
        "rem_block": rem_block,
    }


def compute_fr_daily_stats(fr_dev_today: List[dict], fr_remaining: List[dict]) -> dict:
    """按经办人统计 FR 开发情况：当天FR开发数量 / 当前剩余待开发FR数量。

    - 当天FR开发数量：当天从 Assigned/Defined/In Work 走到终止状态的 FR 数。
    - 当前剩余待开发FR数量：当前仍处于 Assigned/Defined/In Work 的 FR 数。
    """
    dev_by: Dict[str, int] = {}
    rem_by: Dict[str, int] = {}
    for it in fr_dev_today:
        name = _assignee_name(it) or "未分配"
        dev_by[name] = dev_by.get(name, 0) + 1
    for it in fr_remaining:
        name = _assignee_name(it) or "未分配"
        rem_by[name] = rem_by.get(name, 0) + 1
    assignees = sorted(set(dev_by) | set(rem_by))
    rows = [
        {
            "assignee": a,
            "dev_today": dev_by.get(a, 0),
            "rem_fr": rem_by.get(a, 0),
        }
        for a in assignees
    ]
    return {
        "assignees": assignees,
        "rows": rows,
        "dev_total": sum(dev_by.values()),
        "rem_total": sum(rem_by.values()),
    }


def build_daily_html(project: str, stats: dict, target_date: str = None,
                     fr_stats: dict = None, block_label: str = "Block SR4A") -> str:
    """构建 Bug 日报 HTML，复用原 bug 跟催模板样式（CSS / footer 一致）。

    block_label：Block 维度标签（随 SKILL.md Step 0 阶段判定切换，如 "Block SR4A" / "Block TA"），
    影响表头列名与概览句中的 Block 标签。
    """
    today = dt.date.fromisoformat(target_date) if target_date else dt.date.today()
    if stats["per_assignee"]:
        rows = []
        for name, d in sorted(
            stats["per_assignee"].items(),
            key=lambda kv: (-kv[1]["rem_total"], -kv[1]["resolved_total"]),
        ):
            # 标红规则（两个独立判定）：
            # - 当前剩余问题数量非 0 时，其当天解决 bug 数量若为 0 则加粗标红
            # - 当前剩余 Block 数量非 0 时，其解决 Block 数量若为 0 则加粗标红
            rt = d["resolved_total"]
            rb = d["resolved_block"]
            rt_cell = (f"<span class='highlight-red'>{rt}</span>"
                       if (d["rem_total"] != 0 and rt == 0) else f"{rt}")
            rb_cell = (f"<span class='highlight-red'>{rb}</span>"
                       if (d["rem_block"] != 0 and rb == 0) else f"{rb}")
            rows.append(
                f"<tr>"
                f"<td>{html.escape(name)}</td>"
                f"<td style='text-align:center'>{rb_cell}</td>"
                f"<td style='text-align:center'>{rt_cell}</td>"
                f"<td style='text-align:center'>{d['rem_block']}</td>"
                f"<td style='text-align:center'>{d['rem_total']}</td>"
                f"</tr>"
            )
        tbody = "<tbody>" + "".join(rows) + "</tbody>"
    else:
        tbody = ("<tbody><tr><td colspan='5' style='text-align:center'>"
                 "当前暂无相关 Defect 记录</td></tr></tbody>")
    head = (
        "<thead><tr>"
        f"<th>经办人</th><th>解决{block_label}问题数量</th><th>当天解决bug数量</th>"
        f"<th>当前剩余{block_label}问题数量</th><th>当前剩余问题数量</th>"
        "</tr></thead>"
    )

    # ---- FR 开发情况表（新增于 BUG 解决情况表之上）----
    fr_overview = ""
    fr_table = ""
    if fr_stats:
        fr_overview = (
            f"<p>今日 FR 开发完成 <span class='highlight-red'>{fr_stats['dev_total']}</span> 个；"
            f"当前剩余待开发 FR <span class='highlight-red'>{fr_stats['rem_total']}</span> 个。</p>"
        )
        if fr_stats["rows"]:
            fr_rows = ""
            for r in fr_stats["rows"]:
                dev = r['dev_today']
                # 标红规则：当前剩余待开发FR不为0且当天FR开发数量为0时，加粗标红
                dev_cell = (f"<span class='highlight-red'>{dev}</span>"
                            if (r['rem_fr'] != 0 and dev == 0) else f"{dev}")
                fr_rows += (
                    f"<tr><td>{html.escape(r['assignee'])}</td>"
                    f"<td style='text-align:center'>{dev_cell}</td>"
                    f"<td style='text-align:center'>{r['rem_fr']}</td></tr>"
                )
        else:
            fr_rows = ("<tr><td colspan='3' style='text-align:center'>"
                       "当前无 FR 开发活动</td></tr>")
        fr_table = (
            "<h2>二、FR开发情况</h2>"
            "<table><thead><tr>"
            "<th>经办人</th><th>当天FR开发数量</th><th>当前剩余待开发FR数量</th>"
            "</tr></thead><tbody>" + fr_rows + "</tbody></table>"
        )

    return f"""<!DOCTYPE html>
<html lang='zh-CN'>
<head><meta charset='UTF-8'>
<style>
body{{padding:25px 35px;line-height:1.8;font-size:15px;font-family:'Microsoft YaHei','微软雅黑',sans-serif;color:#222}}
.highlight-red{{color:#ff0000;font-weight:bold}}
h2{{font-size:16px;margin:22px 0 10px;background-color:#f6f6f6;padding:6px 12px}}
table{{border-collapse:collapse;width:100%;margin-top:10px;margin-bottom:15px;font-size:14px}}
th,td{{border:1px solid #ccc;padding:8px 10px;text-align:left;vertical-align:top}}
th{{background-color:#f6f6f6;font-weight:bold;text-align:center}}
.footer{{margin-top:30px;color:#888;font-size:13px}}
</style></head>
<body>
<p>您好，</p>
<p>以下为<span class='highlight-red'>{html.escape(project)}</span>项目（{html.escape(project)}）<b>当日（{today.month}/{today.day}）</b>的 Bug 完成情况日报：</p>
<h2>一、今日解决概览</h2>
<p>今日共解决 Defect <span class='highlight-red'>{stats['resolved_total']}</span> 个（其中 {block_label} <span class='highlight-red'>{stats['resolved_block']}</span> 个）；当前剩余 Defect <span class='highlight-red'>{stats['rem_total']}</span> 个（其中 {block_label} <span class='highlight-red'>{stats['rem_block']}</span> 个）。</p>
{fr_overview}
{fr_table}
<h2>三、BUG解决情况（当天解决 / 当前剩余）</h2>
<table>{head}{tbody}</table>
<div class='footer'><p>此邮件由AI 项目任务跟踪系统自动发送。</p></div>
</body></html>"""


# =============================================================================
# SMTP 发送
# =============================================================================
def send_email_smtp(to_list: List[str], cc_list: List[str], subject: str, html_body: str) -> str:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = CONFIG["FROM_ADDR"]
    msg["To"] = ", ".join(to_list)
    if cc_list:
        msg["Cc"] = ", ".join(cc_list)
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    recipients = to_list + cc_list
    if CONFIG["SMTP_USE_SSL"]:
        with smtplib.SMTP_SSL(CONFIG["SMTP_HOST"], CONFIG["SMTP_PORT"], timeout=30) as server:
            server.login(CONFIG["SMTP_USER"], CONFIG["SMTP_PASSWORD"])
            server.sendmail(CONFIG["FROM_ADDR"], recipients, msg.as_string())
    else:
        with smtplib.SMTP(CONFIG["SMTP_HOST"], CONFIG["SMTP_PORT"], timeout=30) as server:
            server.starttls()
            server.login(CONFIG["SMTP_USER"], CONFIG["SMTP_PASSWORD"])
            server.sendmail(CONFIG["FROM_ADDR"], recipients, msg.as_string())
    return ", ".join(recipients)


def send_email_outlook(to_list: List[str], cc_list: List[str], subject: str, html_body: str) -> str:
    """通过本机 Outlook COM 自动化发送（无需 SMTP 凭据，使用当前 Outlook 账号）。"""
    if not HAS_WIN32COM:
        raise RuntimeError("未安装 pywin32，无法使用 Outlook 发送，请先 pip install pywin32")
    outlook = win32com.client.Dispatch("Outlook.Application")
    mail = outlook.CreateItem(0)  # 0 = olMailItem
    mail.To = "; ".join(to_list)
    if cc_list:
        mail.CC = "; ".join(cc_list)
    mail.Subject = subject
    mail.HTMLBody = html_body
    mail.Send()
    return "; ".join(to_list + cc_list)


# =============================================================================
# notify MCP 发送（SKILL.md Step 7a/7b 的脚本化实现，标准库 HTTP/SSE 直连）
# =============================================================================
def _parse_sse_body(text: str) -> dict:
    """从 POST 返回的 SSE 事件文本中提取第一个 data 字段的 JSON。"""
    for line in text.splitlines():
        if line.startswith("data:"):
            return json.loads(line[5:].strip())
    raise ValueError(f"无法从响应中解析 SSE data: {text[:200]}")


def _http_post_json(url: str, payload: dict, headers: Dict[str, str], timeout: int = 30):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return dict(resp.headers), resp.read().decode("utf-8")


def _notify_session(url: str, timeout: int = 30) -> str:
    """建立 notify MCP 有状态会话：POST initialize，返回 Mcp-Session-Id（响应头大小写兼容）。"""
    init_payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "bug-email-sender", "version": "1.0"},
        },
    }
    headers, body = _http_post_json(
        url, init_payload,
        {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"},
        timeout,
    )
    session_id = next(
        (v for k, v in headers.items() if k.lower() == "mcp-session-id"), None
    )
    if not session_id:
        raise RuntimeError(f"notify MCP initialize 未返回 Mcp-Session-Id: {body[:200]}")
    return session_id


def send_email_notify(to_list: List[str], cc_list: List[str], subject: str, html_body: str) -> str:
    """通过 notify MCP 的 send_email_notification 发送（收件人 = to + cc 去重合并）。"""
    url = CONFIG["NOTIFY_URL"]
    session_id = _notify_session(url, CONFIG["NOTIFY_TIMEOUT"])
    receive_mails: List[str] = []
    seen = set()
    for m in list(to_list) + list(cc_list):
        if m and m not in seen:
            seen.add(m)
            receive_mails.append(m)
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "tools/call",
        "params": {
            "name": "send_email_notification",
            "arguments": {
                "receive_mails": receive_mails,
                "subject": subject,
                "template_params": [html_body],
            },
        },
    }
    headers, body = _http_post_json(
        url, payload,
        {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "Mcp-Session-Id": session_id,
        },
        CONFIG["NOTIFY_TIMEOUT"],
    )
    result = _parse_sse_body(body)
    if isinstance(result, dict) and result.get("error"):
        raise RuntimeError(f"notify MCP 返回错误: {result['error']}")
    inner = result.get("result") if isinstance(result, dict) else None
    msg_id = inner.get("msgId") if isinstance(inner, dict) else None
    suffix = f" (msgId={msg_id})" if msg_id else ""
    return ", ".join(receive_mails) + suffix


# =============================================================================
# 主流程
# =============================================================================
def main():
    parser = argparse.ArgumentParser(description="AI Bug 跟催 - Python 自动推送")
    parser.add_argument("--project", required=True, help="JIRA 项目 Key，如 B3F")
    parser.add_argument("--name", default=None, help="邮件中显示的项目名，缺省用 project")
    parser.add_argument("--mode", choices=["follow", "daily"], default="follow",
                        help="运行模式：follow(跟催, 默认) / daily(Bug日报)")
    parser.add_argument("--date", default=None,
                        help="日报的报告日期 YYYY-MM-DD（缺省为今天）；仅 daily 模式使用")
    parser.add_argument("--yesterday", action="store_true",
                        help="报告日期取昨天（=today-1）；仅 daily 模式使用，与 --date 互斥")
    parser.add_argument("--to", default=None,
                        help="日报收件人，逗号分隔（缺省用测试邮箱）；仅 daily 模式使用")
    parser.add_argument("--method", choices=["outlook", "smtp", "notify"], default="outlook",
                        help="发送方式：outlook(本机Outlook COM, 默认) / smtp / "
                             "notify(notify MCP send_email_notification, SKILL.md 方式A)")
    parser.add_argument("--block-type", choices=["sr4a", "ta", "sr5"], default="sr4a",
                        help="Block 问题展示维度（与 SKILL.md Step 0 阶段判定结果一致）："
                             "sr4a=Block SR4A(默认, today<SR4A) / ta=Block TA(SR4A≤today<SR5, Additional CEA含\"Block TA\")"
                             " / sr5=Block SR5(需Main CEA=Block且Additional含Block TA)")
    parser.add_argument("--input-json", default=None,
                        help="从 JSON 文件读取 issues（跳过 JIRA REST 查询，便于用 MCP 数据驱动）；"
                             "daily 模式期望结构 {\"resolved\":[...], \"remaining\":[...]}")
    parser.add_argument("--test", action="store_true", help="仅发送给测试邮箱，不发给责任人")
    parser.add_argument("--dry-run", action="store_true", help="只打印统计与 HTML，不实际发送")
    args = parser.parse_args()

    project = args.project
    display_name = args.name or project

    # -------------------------------------------------------------------------
    # 日报模式（第二部分）：确认 Bug 实际完成情况
    # -------------------------------------------------------------------------
    if args.mode == "daily":
        if args.yesterday:
            target_date = (dt.date.today() - dt.timedelta(days=1)).isoformat()
        else:
            target_date = args.date
        date_label = target_date or "今天"
        subject = build_daily_subject(display_name, target_date)
        print(f"[INFO] 日报模式：查询项目 {project}（报告日 {date_label}）...")
        if args.input_json:
            with open(args.input_json, encoding="utf-8") as fh:
                data = json.load(fh)
            resolved = _normalize_issues(data.get("resolved", []))
            remaining = _normalize_issues(data.get("remaining", []))
            fr_dev_today = _normalize_issues(data.get("fr_dev_today", []))
            fr_remaining = _normalize_issues(data.get("fr_remaining", []))
            print(f"[INFO] 从 {args.input_json} 读取 resolved={len(resolved)} / remaining={len(remaining)}"
                  f" / fr_dev={len(fr_dev_today)} / fr_rem={len(fr_remaining)}")
        else:
            resolved = jira_search_jql(build_resolved_jql(project, target_date),
                                       [f.strip() for f in CONFIG["DAILY_FIELDS"].split(",")])
            # WAS ... BEFORE startOfDay() 是「历史曾经」语义，会虚高；用 changelog 精确过滤
            resolved = verify_resolved_by_changelog(resolved, target_date)
            remaining = jira_search(project)
            fr_dev_today = jira_search_jql(build_fr_dev_jql(project, target_date),
                                           [f.strip() for f in CONFIG["DAILY_FIELDS"].split(",")])
            fr_remaining = jira_search_fr(project)
            print(f"[INFO] {date_label}解决 {len(resolved)} 条；当前剩余 {len(remaining)} 条；"
                  f"FR开发完成 {len(fr_dev_today)} 个；当前待开发FR {len(fr_remaining)} 个")

        stats = compute_daily_stats(resolved, remaining, block_type=args.block_type)
        fr_stats = compute_fr_daily_stats(fr_dev_today, fr_remaining)
        html_body = build_daily_html(display_name, stats, target_date, fr_stats=fr_stats,
                                     block_label=CONFIG["BLOCK_LABELS"].get(args.block_type, "Block SR4A"))
        print(f"[统计] 当天解决={stats['resolved_total']} ({CONFIG['BLOCK_LABELS'].get(args.block_type, 'Block SR4A')} {stats['resolved_block']}) "
              f"| 当前剩余={stats['rem_total']} ({CONFIG['BLOCK_LABELS'].get(args.block_type, 'Block SR4A')} {stats['rem_block']}) "
              f"| FR开发完成={fr_stats['dev_total']} | 待开发FR={fr_stats['rem_total']}")

        if args.dry_run:
            # 不落盘任何临时文件（V2.8：dry-run 仅打印统计，HTML 不写盘）
            print(f"[DRY-RUN] HTML 已生成（长度 {len(html_body)}，不落盘、未实际发送）")
        else:
            if args.test:
                to_list = [CONFIG["TEST_EMAIL"]]
                cc_list: List[str] = []
            elif args.to:
                to_list = [t.strip() for t in args.to.split(",") if t.strip()]
                cc_list = []
            else:
                # 正式发送：收集所有相关责任人邮箱 + 固定抄送人（V2.5 对齐 SKILL.md）
                seen = set()
                to_list = []
                for it in resolved + remaining + fr_dev_today + fr_remaining:
                    assignee = (it.get("fields") or {}).get("assignee") or {}
                    email = assignee.get("emailAddress") or assignee.get("email") or ""
                    if email and email not in seen:
                        seen.add(email)
                        to_list.append(email)
                cc_list = [e for e in CONFIG["FIXED_CC"] if e not in seen]
            try:
                if args.method == "outlook":
                    sent = send_email_outlook(to_list, cc_list, subject, html_body)
                elif args.method == "notify":
                    sent = send_email_notify(to_list, cc_list, subject, html_body)
                else:
                    sent = send_email_smtp(to_list, cc_list, subject, html_body)
                print(f"[OK] 已发送({args.method}) -> {sent}")
            except Exception as e:
                print(f"[FAIL] 发送失败: {e}", file=sys.stderr)
        print("[DONE]")
        return

    # -------------------------------------------------------------------------
    # 跟催模式（第一部分）
    # -------------------------------------------------------------------------
    block_type = args.block_type
    block_label = CONFIG["BLOCK_LABELS"].get(block_type, "Block SR4A")
    block_title = f"当前重点{block_label}问题"
    print(f"[INFO] 查询项目 {project} 的待解决 Defect 与未完成 FR（Block 维度={block_label}）...")
    if args.input_json:
        with open(args.input_json, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):
            issues = _normalize_issues(data)
            fr_issues = []
        else:
            issues = _normalize_issues(data.get("defects", []))
            fr_issues = _normalize_issues(data.get("fr", data.get("frs", [])))
        print(f"[INFO] 从 {args.input_json} 读取 Defect {len(issues)} 条 / FR {len(fr_issues)} 条")
    else:
        issues = jira_search(project)
        fr_issues = jira_search_fr(project)
        print(f"[INFO] 共获取 Defect {len(issues)} 条（已排除 Verified_SW）；未完成 FR {len(fr_issues)} 条")

    groups = merge_groups(group_defects(issues, block_type), group_fr(fr_issues))
    subject = build_subject(display_name)

    total_fr = sum(len(g.get("fr", [])) for g in groups.values())
    total_block = sum(len(g["block"]) for g in groups.values())
    total_other = sum(len(g["other"]) for g in groups.values())

    print(f"[INFO] 未完成FR {total_fr} 个 | {block_label} 问题 {total_block} 个 | 其他问题 {total_other} 个 | 责任人 {len(groups)} 位")

    for name, g in groups.items():
        y = len(g["block"]) + len(g["other"])
        x = len(g["block"])
        z = len(g["weekly"])
        f_count = len(g.get("fr", []))
        html_body = build_html(display_name, name, g, block_title, block_label, with_deadline=True)

        print("-" * 60)
        print(f"[统计] {name} | F={f_count} Y={y} X={x} Z={z} | 邮箱={g['email']}")

        if args.dry_run:
            # 不落盘任何临时文件（V2.8：dry-run 仅打印统计，HTML 不写盘）
            print(f"[DRY-RUN] {name} HTML 已生成（长度 {len(html_body)}，不落盘、未实际发送）")
            continue

        if args.test:
            to_list = [CONFIG["TEST_EMAIL"]]
            cc_list: List[str] = []
        else:
            if not g["email"]:
                print(f"[WARN] {name} 无邮箱，跳过发送")
                continue
            to_list = [g["email"]]
            cc_list = list(CONFIG["FIXED_CC"])

        try:
            if args.method == "outlook":
                sent = send_email_outlook(to_list, cc_list, subject, html_body)
            elif args.method == "notify":
                sent = send_email_notify(to_list, cc_list, subject, html_body)
            else:
                sent = send_email_smtp(to_list, cc_list, subject, html_body)
            print(f"[OK] 已发送({args.method}) -> {sent}")
        except Exception as e:
            print(f"[FAIL] {name} 发送失败: {e}", file=sys.stderr)

    print("[DONE]")


if __name__ == "__main__":
    main()
