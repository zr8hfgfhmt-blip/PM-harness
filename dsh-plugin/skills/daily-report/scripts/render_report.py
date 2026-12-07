# -*- coding: utf-8 -*-
"""按三日报模板渲染邮件正文 HTML（含达标/未达标着色）。

模板来源（ctx["template_mode"]）:
  "msg"    （默认）使用 日报模板/*.msg 导出的真实邮件模板 assets/templates/<phase>.html，
            保留原表格样式，只替换标题/日期/表头/各门禁单元格/Block 细节/正文段落。
  "simple" 使用 assets/body_templates/<phase>.html（自建简化模板，兜底用）。

着色约定:
  达成/已达标   绿色加粗 #00B050
  未达成        红色加粗 #FF0000
  Gap > 0       深红加粗 #C0392B
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
TPL_DIR = SKILL_DIR / "assets" / "templates"
BODY_TPL_DIR = SKILL_DIR / "assets" / "body_templates"

GREEN = "#00B050"
RED = "#FF0000"
DARKRED = "#C0392B"


def log(msg: str) -> None:
    try:
        sys.stdout.write(str(msg).encode("gbk", "replace").decode("gbk") + "\n")
    except Exception:
        sys.stdout.write("[log skipped]\n")


def g(text: str) -> str:
    return '<b><font color="%s">%s</font></b>' % (GREEN, text)


def r(text: str) -> str:
    return '<b><font color="%s">%s</font></b>' % (RED, text)


def dr(text: str) -> str:
    return '<b><font color="%s">%s</font></b>' % (DARKRED, text)


def fmt_num(v) -> str:
    if isinstance(v, float):
        s = ("%.2f" % v).rstrip("0").rstrip(".")
        return s or "0"
    return str(v)


CATEGORY_RULES = [
    (r"key|keyboard|key\s*map|按键", "按键问题"),
    (r"mmi", "工程测试问题"),
    (r"supplementary|(^|\W)ss(\W|$)", "补充业务问题"),
    (r"fm\s*radio|radio", "收音机问题"),
    (r"tp/lcd|lcd|display|backlight|screen", "触摸屏/显示问题"),
    (r"camera|audio|video|multimedia", "音视频/摄像头问题"),
    (r"system\s*ui|launcher|translation|locali[sz]ation", "界面/显示/翻译问题"),
    (r"wifi|wi-fi|vowifi|vpn|network|bluetooth|connect", "网络/连接问题"),
    (r"call|sim|ims|telecom", "通话/SIM卡功能问题"),
    (r"power|battery|consumption", "功耗问题"),
    (r"messag|data", "消息/数据管理问题"),
    (r"install|download|app", "应用安装/下载问题"),
    (r"at\s*command|modem", "AT命令/调制解调器问题"),
    (r"input|ime|language", "输入法/语言设置问题"),
    (r"upgrade|fota|ota", "系统升级问题"),
    (r"rf|radio\s*frequency|hardware", "底层硬件/射频问题"),
]


def chinese_category(name: str, custom_map: dict | None = None) -> str:
    """把 JIRA 英文 components 转为中文问题描述；未命中时归入其他软件问题。"""
    raw = str(name or "").strip()
    mapping = custom_map or {}
    if raw in mapping:
        return str(mapping[raw])
    lower_map = {str(k).lower(): str(v) for k, v in mapping.items()}
    if raw.lower() in lower_map:
        return lower_map[raw.lower()]
    for pattern, label in CATEGORY_RULES:
        if re.search(pattern, raw, re.I):
            return label
    return "其他软件问题"


def translated_categories(cats: dict, custom_map: dict | None = None) -> list[tuple[str, int]]:
    """翻译、合并并按数量降序/中文名称排序。"""
    merged: dict[str, int] = {}
    for name, count in (cats or {}).items():
        label = chinese_category(name, custom_map)
        merged[label] = merged.get(label, 0) + int(count or 0)
    return sorted(merged.items(), key=lambda item: (-item[1], item[0]))


def cat_text(cats: dict, custom_map: dict | None = None, html: bool = True) -> str:
    items = translated_categories(cats, custom_map)
    if not items:
        return "无"
    sep = "<br>" if html else "\n"
    return sep.join("%d. %s：%s个" % (i, name, count)
                    for i, (name, count) in enumerate(items, start=1))


# ---------------------------------------------------------------- 门禁内容

def gate_fr_dev(ctx: dict, target_pct: float, phase_cn: str,
                target_symbol: str = "=") -> tuple:
    rate = ctx["fr_dev_rate"]
    ok = rate >= target_pct
    actual = "FR开发完成率 = %s%%（共%s个，未开发%s个）" % (
        fmt_num(rate), ctx["fr_total"], ctx["fr_undev"])
    gap = g("0") if ctx["fr_undev"] == 0 else dr(str(ctx["fr_undev"]))
    lll = ctx["fr_done_today"]
    if ok:
        support = g("当前FR开发完成率已达标")
        prog = g("当前FR开发完成率已达成%s要求" % phase_cn)
    else:
        support = "IDH今天至少需开发%s个FR".replace("IDH", ctx["idh"], 1) % ctx["plan_fr_dev"]
        if lll >= ctx["plan_fr_dev"]:
            prog = "%s，FR完成%s个。" % (g("今日目标达成"), fmt_num(lll))
        else:
            prog = "%s，FR完成%s，明天需增加共%s个。" % (
                r("今日目标未达成"), r("%s个" % fmt_num(lll)),
                fmt_num(ctx["tomorrow_fr_dev"]))
    return ("门禁1（FR开发完成率）",
            "FR开发完成率 %s %s%%" % (target_symbol, fmt_num(target_pct)),
            actual, gap, support, prog)


def gate_fr_verify(ctx: dict) -> tuple:
    rate = ctx["fr_verify_rate"]
    ok = rate >= 100
    unverified = ctx["fr_total"] - ctx["fr_verified"]
    actual = "FR验证完成率 = %s%%（共%s个，未验证%s个）" % (
        fmt_num(rate), ctx["fr_total"], unverified)
    gap = g("0") if unverified <= 0 else dr(str(unverified))
    lll = ctx["fr_verify_done_today"]
    if ok:
        support = g("当前FR验证完成率已达标")
        prog = g("当前FR验证完成率已达成SR4A节点要求")
    else:
        support = "IDH今天至少需验证%s个FR".replace("IDH", ctx["idh"], 1) % ctx["plan_fr_verify"]
        if lll >= ctx["plan_fr_verify"]:
            prog = "%s，FR验证完成%s个。" % (g("今日目标达成"), fmt_num(lll))
        else:
            prog = "%s，FR验证完成%s，明天需增加共%s个。" % (
                r("今日目标未达成"), r("%s个" % fmt_num(lll)),
                fmt_num(ctx["tomorrow_fr_verify"]))
    return "门禁2（FR验证完成率）", "FR验证完成率 = 100%", actual, gap, support, prog


def gate_checklist(ctx: dict, kind: str, idx: int, target_pct: float) -> tuple:
    if kind == "SW":
        left, rate, done = ctx["ck_sw_left"], ctx["ck_sw_rate"], ctx["ck_sw_done_today"]
        plan, tomorrow = ctx["plan_ck_sw"], ctx["tomorrow_ck_sw"]
        name, label = "门禁%d（FC Checklist SW自测通过率）" % idx, "SW自测"
    else:
        left, rate, done = ctx["ck_val_left"], ctx["ck_val_rate"], ctx["ck_val_done_today"]
        plan, tomorrow = ctx["plan_ck_val"], ctx["tomorrow_ck_val"]
        name, label = "门禁%d（FC Checklist VAL点检通过率）" % idx, "VAL点检"
    ok = rate >= target_pct
    actual = "%s通过率 = %s%%（共%s条，未完成%s条）" % (
        label, fmt_num(rate), ctx["ck_total"], left)
    gap = g("0") if left == 0 else dr(str(left))
    if ok:
        support = g("当前FC Checklist %s通过率已达标" % label)
        prog = g("当前FC Checklist %s通过率已达成FC软件要求" % label)
    else:
        support = "IDH今天至少需完成checklist %s条".replace("IDH", ctx["idh"], 1) % plan
        if done >= plan:
            prog = "%s，FC checklist点检项完成%s个。" % (g("今日目标达成"), fmt_num(done))
        else:
            prog = "%s，FC checklist点检项完成%s，明天需增加共%s个。" % (
                r("今日目标未达成"), r("%s个" % fmt_num(done)),
                fmt_num(tomorrow))
    return name, "FC Checklist %s通过率 ≧ %s%%" % (label, fmt_num(target_pct)), \
        actual, gap, support, prog


def gate_dsi(ctx: dict, target: float, phase_cn: str, idx: int) -> tuple:
    dsi = ctx["dsi"]
    ok = dsi is not None and dsi <= target
    actual = "DSI = %s" % fmt_num(dsi if dsi is not None else "N/A")
    gap = g("0") if ok else dr(fmt_num(round((dsi or 0) - target, 2)))
    lll = ctx["dsi_reduce_today"]
    if ok:
        support = g("DSI指标已达到%s门禁要求" % phase_cn)
        prog = g("当前DSI已达成%s节点要求" % phase_cn)
    else:
        support = "IDH今天需消减DSI %s".replace("IDH", ctx["idh"], 1) % fmt_num(ctx["plan_dsi"])
        if lll >= ctx["plan_dsi"]:
            prog = "%s，消减DSI %s。" % (g("今日目标达成"), fmt_num(lll))
        else:
            prog = "%s，DSI消减%s，明天需增加消减DSI共%s。" % (
                r("今日目标未达成"), r(fmt_num(lll)),
                fmt_num(ctx["tomorrow_dsi"]))
    return "门禁%d（DSI）" % idx, "目标：DSI ≤ %s" % fmt_num(target), \
        actual, gap, support, prog


def gate_block(ctx: dict, idx: int, phase_cn: str, label: str) -> tuple:
    cnt = ctx["block_count"]
    ok = cnt == 0
    if label == "FC":
        name = "门禁%d（Block问题）" % idx
        target = "无功能性Block问题"
        actual = "当前不存在功能性Block问题" if ok else r("当前存在功能性Block问题")
        support = "" if ok else "需尽快消解所有功能性Block问题，确保测试可正常推进。"
        prog = "" if ok else \
            "今日解决%s个，剩余%s个待消解。" % (fmt_num(ctx["block_solved_today"]), dr(str(cnt)))
    else:
        name = "门禁%d（软件未解决Block %s问题）" % (idx, label)
        target = "未解决Block %s问题: 0" % label
        actual = "未解决Block %s问题: %s个" % (label, fmt_num(cnt))
        support = (g("当前Block %s问题已全部消减" % label) if ok else
                   "IDH今天至少需解决%s个Block %s问题".replace(
                       "IDH", ctx["idh"], 1) % (fmt_num(ctx["plan_block"]), label))
        lll = ctx["block_solved_today"]
        if ok:
            prog = g("当前未解Block %s问题指标已满足%s要求" % (label, phase_cn))
        elif lll >= ctx["plan_block"]:
            prog = "%s，解决Block %s问题%s个。" % (g("今日目标达成"), label, fmt_num(lll))
        else:
            prog = "%s，解决Block %s问题%s，明天需增加解决共%s个。" % (
                r("今日目标未达成"), label, r("%s个" % fmt_num(lll)),
                fmt_num(ctx["tomorrow_block"]))
    gap = g("0") if ok else dr(fmt_num(cnt))
    return name, target, actual, gap, support, prog


def build_gates(phase: str, ctx: dict) -> list:
    """返回按模板行顺序排列的门禁内容元组列表。"""
    tg = ctx["targets"]
    if phase == "FC":
        return [gate_fr_dev(ctx, tg.get("fr_dev_fc", 90), "FC软件", "≧"),
                gate_checklist(ctx, "SW", 2, tg.get("checklist_sw", 95)),
                gate_checklist(ctx, "VAL", 3, tg.get("checklist_val", 95)),
                gate_block(ctx, 4, "FC", "FC")]
    if phase == "SR4A":
        if ctx.get("sr4a_gate_mode") == "spec":
            # 规格版: FR开发 / FR验证 / DSI / Block SR4A（少一行，渲染时删除多余行）
            return [gate_fr_dev(ctx, 100, "SR4A节点"),
                    gate_fr_verify(ctx),
                    gate_dsi(ctx, tg.get("dsi_sr4a", 544), "SR4A", 3),
                    gate_block(ctx, 4, "SR4A", "SR4A")]
        return [gate_fr_dev(ctx, 100, "SR4A节点"),
                gate_checklist(ctx, "SW", 2, 100),
                gate_checklist(ctx, "VAL", 3, 100),
                gate_dsi(ctx, tg.get("dsi_sr4a", 544), "SR4A", 4),
                gate_block(ctx, 5, "SR4A", "SR4A")]
    return [gate_fr_dev(ctx, 100, "SR5节点"),
            gate_dsi(ctx, tg.get("dsi_sr5", 136), "SR5", 2),
            gate_block(ctx, 3, "SR5", "SR5")]


# ---------------------------------------------------------------- 简单模板

def row(name: str, target: str, actual: str, gap: str, support: str,
        progress: str) -> str:
    cells = [name, target, actual, gap, support, progress]
    return "  <tr>%s</tr>" % "".join('<td valign="top">%s</td>' % c for c in cells)


def detail_row(name: str, content: str) -> str:
    return ('  <tr><td valign="top">%s</td><td></td>'
            '<td valign="top" colspan="4">%s</td></tr>' % (name, content))


def render_simple(phase: str, ctx: dict) -> str:
    tpl = (BODY_TPL_DIR / ("%s.html" % phase.lower())).read_text(encoding="utf-8")
    gates = build_gates(phase, ctx)
    rows = "\n".join([row(*x) for x in gates])
    detail = detail_row(
        "Block %s问题细节状态" % phase if phase != "FC" else "Block功能细节状态",
        cat_text(ctx.get("block_categories", {}), ctx.get("block_category_map")))
    html = tpl
    for k, v in [("{{PROJECT}}", ctx["project"]),
                 ("{{PROJECT_SHORT}}", ctx.get("project_short") or ctx["project"]),
                 ("{{DATE_FULL}}", ctx["date_full"]),
                 ("{{DATE_MD}}", ctx["date_md"]),
                 ("{{DATE_MD_CN}}", ctx["date_md_cn"]),
                 ("{{MILESTONE_MD}}", ctx["milestone_md"]),
                 ("{{SPM}}", ctx["spm"]), ("{{VPM}}", ctx["vpm"]),
                 ("{{IDH}}", ctx["idh"]),
                 ("{{GATE_ROWS}}", rows),
                 ("{{BLOCK_DETAIL_ROW}}", detail)]:
        html = html.replace(k, v)
    return html


# ------------------------------------------------- 真实 .msg 模板渲染

def strip_history(html: str) -> str:
    """截断 Outlook 转发/回复链，只保留最新一封正文。"""
    idx = html.find("发件人")
    if idx > 0:
        cut = max(html.rfind("<div", 0, idx), html.rfind("<p", 0, idx))
        return html[:cut] if cut > 0 else html[:idx]
    return html


def cell_text(inner: str) -> str:
    t = re.sub(r"<[^>]+>", "", inner)
    return re.sub(r"\s+", " ", t.replace("&nbsp;", " ").replace("&amp;", "&")).strip()


def replace_text_preserve_tags(fragment: str, content: str) -> str:
    """只替换可见文字，完整保留模板的 p/span/b/font 标签及字号、字体样式。"""
    tokens = re.split(r"(<[^>]+>)", fragment)
    visible = []
    plain = []
    for i, token in enumerate(tokens):
        if not token or token.startswith("<"):
            continue
        plain.append(i)
        text = token.replace("&nbsp;", " ").replace("&#160;", " ").strip()
        if text:
            visible.append(i)
    targets = visible or plain
    if not targets:
        return fragment + content
    first = targets[0]
    for i in targets:
        tokens[i] = content if i == first else ""
    return "".join(tokens)


def empty_cell_preserve_font(inner: str) -> str:
    """重建无列表空白段落，继承正文字体/字号并跳过Wingdings列表符号。"""
    declarations = []
    font_matches = re.findall(r"font-family\s*:\s*([^;\"']+)", inner, re.I)
    font = next((value.strip() for value in font_matches
                 if not re.search(r"wingdings|symbol|webdings", value, re.I)), None)
    if font:
        declarations.append("font-family:%s" % font)
    for prop in ("font-size", "mso-bidi-font-size"):
        match = re.search(r"%s\s*:\s*([^;\"']+)" % re.escape(prop), inner, re.I)
        if match:
            declarations.append("%s:%s" % (prop, match.group(1).strip()))
    if declarations:
        return "<p class=MsoNormal><span style='%s'>&nbsp;</span></p>" % ";".join(declarations)
    return "&nbsp;"


def fill_cell(inner: str, content: str) -> str:
    """替换单元格内容。

    非空内容保留原模板全部字体/字号标签；空内容彻底丢弃原 Word 列表、编号
    及条件注释，并重建继承原字体字号的无编号空白内容。
    """
    if content == "":
        return empty_cell_preserve_font(inner)
    return replace_text_preserve_tags(inner, content)


def set_row_cells(row_html: str, values: dict) -> str:
    """按下标替换 <td> 内容（保留 td 属性）。values: {index: html}"""
    state = {"i": 0}

    def repl(m: re.Match) -> str:
        idx = state["i"]
        state["i"] += 1
        attrs, inner = m.group(1), m.group(2)
        if idx in values:
            inner = fill_cell(inner, values[idx])
        return "<td%s>%s</td>" % (attrs, inner)

    return re.sub(r"<t[dh]([^>]*)>(.*?)</t[dh]>", repl, row_html, flags=re.S | re.I)


def replace_paragraph(body: str, keyword: str, content: str) -> str:
    """替换正文（表格外）中第一个包含 keyword 的段落。"""
    def repl(m: re.Match) -> str:
        return m.group(0) if keyword not in cell_text(m.group(0)) else \
            m.group(1) + content + "</p>"

    new_body, n = re.subn(r"(<p\b[^>]*>).*?</p>", repl, body, count=0,
                          flags=re.S | re.I)
    return new_body, n


P_RE = re.compile(r"<p\b[^>]*>.*?</p>", re.S | re.I)


def drop_paragraphs(html: str) -> str:
    """删除正文段落，只保留样式/容器/表格（避免旧邮件文案残留）。"""
    return P_RE.sub("", html)


def styled_paragraph(body: str, keywords: tuple[str, ...], content: str) -> str:
    """复用真实模板中指定段落的完整字体/字号/行距标签，只替换文字。"""
    for m in P_RE.finditer(body):
        text = cell_text(m.group(0))
        if any(k in text for k in keywords):
            return replace_text_preserve_tags(m.group(0), content)
    return ("<p class=MsoNormal><span style='font-family:等线;font-size:10.5pt'>"
            "%s</span></p>" % content)


def render_msg(phase: str, ctx: dict) -> str:
    """基于 .msg 导出的真实模板渲染（保留原表格样式，正文段重建）。"""
    src = TPL_DIR / ("%s.html" % phase.lower())
    if not src.exists():
        log("real template missing: %s -> fallback simple" % src)
        return render_simple(phase, ctx)

    body = strip_history(src.read_text(encoding="utf-8", errors="replace"))
    gates = build_gates(phase, ctx)
    idh = ctx["idh"]

    # 2) 表格（先定位，稍后按表格切片重组正文）
    tables = list(re.finditer(r"<table[^>]*>.*?</table>", body, re.S | re.I))
    target = None
    for m in tables:
        if "门禁项" in cell_text(m.group(0)):
            target = m
            break
    if target is None:
        log("gate table not found in %s -> fallback simple" % src)
        return render_simple(phase, ctx)

    table = target.group(0)
    rows = re.findall(r"<tr[^>]*>.*?</tr>", table, re.S | re.I)
    new_rows = []
    gate_idx = 0
    for rw in rows:
        txt = cell_text(rw)
        cells = re.findall(r"<t[dh]([^>]*)>(.*?)</t[dh]>", rw, re.S | re.I)
        if len(cells) == 1 and "目标每日进展" in txt:
            new_rows.append(set_row_cells(rw, {0: "%s项目 %s 目标每日进展" % (
                ctx.get("project_short") or ctx["project"], phase)}))
        elif len(cells) == 1 and "日期" in txt and "负责人" in txt:
            new_rows.append(set_row_cells(rw, {
                0: "日期：%s%s负责人：_______%s&amp;%s________" % (
                    ctx["date_full"], "&nbsp;" * 12, ctx["spm"], ctx["vpm"])}))
        elif "门禁项" in txt and "当前实际值" in txt:
            header = {}
            for i, (attrs, inner) in enumerate(cells):
                t = cell_text(inner)
                if t.startswith("目标"):
                    header[i] = "目标（%s：%s）" % (phase, ctx["milestone_md"])
                elif "当天进展" in t:
                    header[i] = "当天进展（%s）" % ctx["date_md_cn"]
                elif "所需" in t:
                    header[i] = "所需%s支持" % idh
            new_rows.append(set_row_cells(rw, header))
        elif "细节状态" in txt:
            vals = {2: cat_text(ctx.get("block_categories", {}),
                                ctx.get("block_category_map"))}
            for i in (3, 4, 5):
                if i < len(cells):
                    vals[i] = ""
            new_rows.append(set_row_cells(rw, vals))
        elif txt.startswith("门禁") and gate_idx < len(gates):
            gate = gates[gate_idx]
            gate_idx += 1
            vals = {i: gate[i] for i in range(min(6, len(cells)))}
            new_rows.append(set_row_cells(rw, vals))
        elif txt.startswith("门禁"):
            new_rows.append("")  # 规格版行数少于模板行数时删除多余门禁行
        else:
            new_rows.append(rw)

    it = iter(new_rows)
    new_table = re.sub(r"<tr[^>]*>.*?</tr>", lambda m: next(it), table,
                       flags=re.S | re.I)

    # 3) 正文重组: 保留原样式头/表格/尾部容器，段落全部重建
    t_start = body.find(table)
    t_end = t_start + len(table)
    prefix = drop_paragraphs(body[:t_start])
    suffix = drop_paragraphs(body[t_end:])

    head = [styled_paragraph(body, ("好！", "好!"), "各位好！"),
            styled_paragraph(
                body, ("请查收",),
                "以下为%s项目%s软件日报及进展汇总，请查收。" % (
                    ctx["project"], ctx["date_md"]))]
    tail = [styled_paragraph(body, ("BR，", "BR,"), "BR，<br>%s" % ctx["spm"])]

    return prefix + "".join(head) + new_table + "".join(tail) + suffix


def render(phase: str, ctx: dict) -> str:
    if ctx.get("template_mode", "msg") == "simple":
        return render_simple(phase, ctx)
    return render_msg(phase, ctx)


def subject(ctx: dict) -> str:
    return "%s项目软件日报 %s" % (ctx["project"], ctx["date_md"])
