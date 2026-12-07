---
name: daily-report
description: 项目软件日报（FC / SR4A / SR5 三日报）自动生成与推送技能。当用户需要发项目软件日报、生成 FC 软件日报、SR4A 软件日报、SR5 软件日报、统计 FR 开发/验证完成率、FC Checklist SW/VAL 通过率、DSI、Block SR4A/SR5 问题数，或需要把每日进展写入「项目FR&Defect历史进度」表并调起 Outlook 发送日报时触发。
---

# 项目软件日报（FC / SR4A / SR5）

以 SPM 视角每天输出项目软件日报：自动取 JIRA + DSI 数据、按门禁口径计算、滚动每日计划、生成邮件正文、调起 Outlook 由人工确认发送。正式历史以 `data/<JIRA_KEY>/<YYYY-MM-DD>.json` 为唯一权威数据源，Excel 仅为可选人工镜像。

## 0. 执行纪律（必须遵守）

1. **每次运行都先询问、展示、确认，配置存在不等于本次已确认**：每次用户要求运行/重新运行 skill，必须先向用户展示并确认收件人、抄送、项目名称/简称、JIRA KEY、FC/SR4A/SR5、SPM/VPM、FR开发/验证计划、Checklist计划、三阶段Defect计划、DSI计划、排除标签。未确认不得取数。代码硬门禁：未带 `--confirmed` 时 `daily_report.py` 仅输出 `confirmation_text()` 并以退出码4停止，不查询JIRA、不生成邮件、不写历史。`--confirmed` 只能在用户本轮明确回复确认或重新提供完整参数后使用。
2. **先 dry-run、后发送**：默认只生成 HTML 并打印摘要；只有用户明确要求才 `--send`（调起 Outlook，**脚本绝不自动 Send**）；`--auto-send` 需用户显式确认。
3. **先发后记**：当天邮件发出并经用户确认后，才执行 `--record` 原子提交正式 JSON 历史；dry-run/`--send` 不得写正式历史。
4. **JSON权威、Excel镜像**：次日滚动只读项目 JSON，不依赖 Excel。`--record` 同日覆盖前必须在 `data/<KEY>/revisions/` 备份旧版本；JSON提交成功后才可按 `sync_excel` 尝试同步 Excel，Excel失败不能回滚或影响JSON。
5. **JSON只保留7天**：每次 `--record` 原子提交后，以日报日期为基准保留当天及前6天（共7个自然日），自动删除当前项目更早的正式JSON及对应revisions备份；未来日期、非标准文件名和其他项目不得删除。默认 `history_retention_days=7`。
5. **中文参数走文件**：命令行不要传中文（PowerShell 按 GBK 误解码），日期一律 `YYYY-MM-DD`，邮件主题经 `subject.txt` 传递；所有命令先执行 `$env:PYTHONUTF8=1`。
6. **踩坑即记录**：本次会话遇到的新问题/修正，追加到工作区根目录 `lesson learned.txt`（日期 + [问题]/[教训]/[经验]/[更新]）。

## 1. 输入门控（9 项必填）

| # | 项 | 配置字段 |
|---|---|---|
| 1 | 收件人邮箱 | `to` |
| 2 | 抄送邮箱 | `cc`（可空，但需用户确认） |
| 3 | 项目名 | `project_name` / `project_short` |
| 4 | JIRA KEY | `jira_key` |
| 5-7 | FC / SR4A / SR5 日期 | `milestones.FC/SR4A/SR5` |
| 8 | SPM、VPM 姓名 | `spm` / `vpm` |
| 9 | 每日初始计划：完成 FR 数、验证 FR 数、FC Checklist 数、解决 Defect 数（FC/SR4A/SR5）、消减 DSI 值 | `plans.*` |

```bash
$env:PYTHONUTF8=1
python config_manager.py --init          # 交互式创建/补全
python config_manager.py --check <KEY>   # 校验（缺项返回码 2）
```

## 2. 日报窗口（自动判定，可用 --phase 强制）

- `today ≤ FC` → **FC 软件日报**（FC-7 起发；早于 FC-7 会提示，加 `--force` 才生成）
- `FC < today ≤ SR4A` → **SR4A 软件日报**
- `SR4A < today ≤ SR5` → **SR5 软件日报**
- `today > SR5` → 窗口结束，不再发送

## 3. 标准流程

```bash
cd .codebuddy\skills\daily-report\scripts
$env:PYTHONUTF8=1

# 1) 生成当天日报（默认 dry-run，只出 HTML + 控制台摘要）
# 0) 未确认时只展示参数并停止
python daily_report.py --project <CONFIG_ALIAS>

# 用户本轮确认参数后，才可执行 dry-run
python daily_report.py --project <CONFIG_ALIAS> --confirmed [--date YYYY-MM-DD] [--phase FC|SR4A|SR5]

# 确认数字无误后调起 Outlook（仅 Display，人工点发送）
python daily_report.py --project <CONFIG_ALIAS> --confirmed --send

# 邮件发出后原子提交正式JSON（并按配置可选同步Excel镜像）
python daily_report.py --project <CONFIG_ALIAS> --confirmed --record
```

取数方式（`.codebuddy/mcp.json` 未变时默认 rest 全自动）：

- `--source rest`（默认）：脚本直连 `https://jira.tcl.com/rest/api/2/search`（Bearer）。静态总数/当前剩余数用 JQL；**FR开发、FR验证、Checklist SW/VAL、Block 当天完成/解决数先查当天 updated 候选单，再逐单读取 `expand=changelog`，按 from/to 状态 ID 精算**。查询失败必须中止，禁止把错误当成0继续生成邮件。
- `--source mcp`（MCP 为主）：先 `python fetch_jira.py --project <KEY> --phase <P> --date <D> --emit-jql` 输出静态指标和候选集 JQL，用 `mcp-atlassian` 的 `jira_search` 执行并存 `output/<date>/mcp/<metric>.json`。当天状态流转仍需 REST changelog 二次核验；仅有 `updated` 或剩余数下降，不能直接认定为当天解决。
- `--source cache`：复用已生成的 `output/<date>/metrics_<PHASE>.json`。
- **新项目首次执行前必须探测 issue type 与状态**：运行 `probe_jira.py --project <KEY>`，确认配置中的 FR、FC Checklist、Defect 类型实际存在。若标准 `Defect` 不存在而项目使用 `Defect_new` 等类型，必须先更新 `issue_types.defect`；禁止把查询到0条直接视为“无未解Defect/Block已达标”。

## 4. 门禁口径（详见 `references/metrics_rules.md`）

| 相位 | 门禁 |
|---|---|
| FC | 1 FR开发完成率 ≧90% ｜ 2 Checklist SW ≧95% ｜ 3 Checklist VAL ≧95% ｜ 4 无功能性 Block |
| SR4A | 1 FR开发 =100% ｜ 2 FR验证 =100% ｜ 3 DSI ≤544 ｜ 4 未解 Block SR4A = 0 |
| SR5 | 1 FR开发 =100% ｜ 2 DSI ≤136 ｜ 3 未解 Block SR5 = 0 |

**DSI-Excepted 排除口径（FR 与 Defect 全部生效）**：labels 命中 `DSI-Excepted` 的 FR 不计入需开发/需验证数量，命中的 Defect 不计入需解决数量，FR/Defect 总数同步排除。Checklist 与 DSI 不受影响。配置键 `exclude_labels`（默认 `["DSI-Excepted"]`），删除该键或置空则不过滤。

实现方式为 **REST 拉取 issues 后本地过滤**（`fetch_jira.keep_issues`）：按"标签字符串包含排除关键字，大小写不敏感"匹配。原因：该 JIRA `labels ~` 与带括号标签的 `labels =` 均返回 400（实测存在 `DSI-Excepted(Continuous_maintenance)` 标签），JQL 无法覆盖此类变体；本地包含式匹配可一次性覆盖全部变体。当天完成/解决数的 changelog 候选集先过滤 labels 再读取变更记录。QDH 实测：FR 总数 327→286，未开发 43→24，开发完成率 86.9%→91.6%。

> SR4A 另支持 `sr4a_gate_mode = "template"`：改为 A03 实际发过的 5 门禁版（FR开发 / Checklist SW / Checklist VAL / DSI / Block SR4A）。

计划滚动（FR、Checklist、Defect、DSI 通用）：
先算滚动值：`今日/明日滚动值 = 上一计划 − 实际完成 + 初始计划`；达成则滚动值重置为初始值。**最终计划必须受实际剩余量封顶：`最终计划 = min(滚动值, 当前剩余量)`**。因此剩余 Block 只有 4 个时，今日和明日最多都要求解决 4 个，禁止输出 5 或 10。FR开发受未开发FR数封顶，FR验证受未验证FR数封顶，Checklist SW/VAL 分开滚动并分别受各自未完成数封顶，Block受当前未解Block数封顶，DSI受 `max(0, 当前DSI−目标DSI)` 封顶（支持小数）。

### 达标语言（硬约束，不得自行改写）

- **指标整体达标时必须短路每日计划分支**，不能再输出「今天至少需完成0个」「今日目标达成，完成0个」等语言。
- 当前实际值列只保留公式/实际数字；所需支持列输出用户指定的「当前XXX已达标」或对应门禁达标语言；当天进展列只输出「当前XXX已达成FC软件/SR4A/SR5节点要求」。
- FC FR：支持「当前FR开发完成率已达标」；进展「当前FR开发完成率已达成FC软件要求」。
- FC Checklist SW/VAL：支持「当前FC Checklist XX通过率已达标」；进展「当前FC Checklist XX通过率已达成FC软件要求」。
- SR4A FR开发/验证：支持「当前XX完成率已达标」；进展「当前XX完成率已达成SR4A节点要求」。
- DSI：支持「DSI指标已达到XX门禁要求」；进展「当前DSI已达成XX节点要求」。
- Block SR4A/SR5=0：支持「当前Block XX问题已全部消减」；进展「当前未解Block XX问题指标已满足XX要求」。FC Block=0 时支持/当天进展留空（原需求未指定）。
- 只有指标整体未达标时，才输出今日计划、实际完成数、今日目标达成/未达成及明日滚动计划。
- **量词只能出现一次**：高亮数量片段若已包含「个/条」，外层句子不得再次追加。正确示例：「FR完成0个」「FR验证完成1个」「点检项完成2个」；禁止出现「0个个」「1个个」「2条条」。该规则适用于FC/SR4A/SR5所有FR、Checklist、Block文案。

### Block问题细节状态格式（FC/SR4A/SR5通用）

- 根据 JIRA `components` 统计，不写具体问题单。
- 必须按数量降序、同数量按中文类型名排序，并以 `1. / 2. / 3.` 编号；每类独立一行（邮件 HTML 用 `<br>`，禁止用分号连写）。
- 邮件只展示中文问题描述，不直接展示英文组件名；相同中文类型合并计数。可用项目配置 `block_category_map` 做精确映射，通用关键词规则作兜底，未命中统一归入「其他软件问题」。
- **空白单元格必须彻底清除模板旧内容及 Word 列表结构**：当支持/进展/Block细节的某列应为空时，不能只删可见文字并保留 `MsoListParagraph`、`mso-list`、`supportLists`、Wingdings 等标签，否则 Outlook 会显示孤立的 `1.`。应替换为无编号的 `<p class=MsoNormal>&nbsp;</p>`，仅保留外层 `<td>` 的边框、宽度、背景与对齐。
- 标准中文类型包括：按键问题、工程测试问题、补充业务问题、收音机问题、触摸屏/显示问题、音视频/摄像头问题、界面/显示/翻译问题、通话/SIM卡功能问题、网络/连接问题、功耗问题、消息/数据管理问题、应用安装/下载问题、AT命令/调制解调器问题、输入法/语言设置问题、系统升级问题、底层硬件/射频问题、其他软件问题。

### 落款格式（FC/SR4A/SR5通用）

必须分两行输出：第一行 `BR，`，第二行仅输出 SPM 姓名。HTML 固定为 `BR，<br>{SPM}`，禁止合并成 `BR，SPM` 同一行。

## 5. 目录

```
SKILL.md
references/metrics_rules.md   门禁口径与着色规则
references/jql_catalog.md     JQL 全集与字段/状态映射
assets/templates/             .msg 原始正文与骨架（仅存档，由 extract_templates.py 生成）
assets/body_templates/        实际使用的正文模板（fc/sr4a/sr5.html，含占位符）
scripts/                      见下
config/project_<KEY>.json     项目配置（history_json_dir / sync_excel）
data/<JIRA_KEY>/<date>.json   正式历史（权威数据源）
data/<JIRA_KEY>/revisions/    同日覆盖前的修订备份
output/<date>/                dry-run产物：metrics / HTML / subject.txt
```

脚本：`config_manager.py`（配置门控）、`probe_jira.py`（字段/状态探测）、`extract_templates.py`（.msg→HTML）、`inspect_tpl_cells.py`（模板表格结构分析）、`verify_template_fonts.py`（逐单元格比对生成日报与真实模板的 font-size/font-family/CSS class）、`fetch_jira.py`（JIRA 取数）、`fetch_dsi.py`（DSI）、`progress_sheet.py`（进度表读写）、`plan_engine.py`（计划滚动）、`render_report.py`（正文渲染）、`send_mail.py`（Outlook）、`daily_report.py`（主入口）、`tpl_outline.py`/`show_text.py`（查看工具）。

### 邮件模板来源（重要）

- 默认 `template_mode = "msg"`：**使用 `assets/templates/<phase>.html`**，即 `日报模板/*.msg` 导出的真实邮件 HTML（`extract_templates.py` 生成）。渲染时保留原邮件的 `<style>`、表格/单元格样式、各层 `<p>/<span>` 的字体字号/行距/对齐，只替换可见文字；正文抬头/摘要/HL/落款分别复用真实模板对应段落的完整样式标签，避免字号回退为 Outlook 默认值。处理步骤：① 截断 Outlook 历史邮件链；② 替换表格内标题行、日期行、表头、各门禁行 6 个单元格、Block 细节行；③ 删除旧正文段落并按其原样式重建，避免旧邮件文案残留。
- `template_mode = "simple"`：兜底用 `assets/body_templates/<phase>.html`（自建简化模板）。**非必要不要用**，与用户提供的模板不一致。
- 改过 `.msg` 后需重跑 `python extract_templates.py` 刷新 `assets/templates/`。
- SR4A 真实模板是 5 门禁（FR开发 / Checklist SW / Checklist VAL / DSI / Block SR4A）；`sr4a_gate_mode="spec"` 时改为 4 门禁（FR开发 / FR验证 / DSI / Block SR4A），渲染器会自动删除模板多余的一行。

## 6. 已知坑

1. **中文状态名在 JQL 中静默匹配 0 条**（如 `status = "已关闭"` 返回 0）→ 必须用 `status_ids`（状态 ID），`probe_jira.py --project <KEY>` 可导出。
2. **main CEA Comment = `customfield_11539`**（option，值 `BLOCK`）；**additional CEA comment = `customfield_11518`**（string，如 `Block SR4A` / `Block TA`）。旧笔记把 11518 当 main，已实测纠正。
3. Block 判定：`cf[11539] = BLOCK` + 状态 ∈ (Assigned, Opened, Resolve)；SR4A 再叠加 `cf[11518] ~ HOMO OR ~ SR4A`，SR5 叠加 `~ TA OR ~ SR5`。
4. DSI 接口 `http://10.74.137.52:8000/get_project_dsi2/` 是内网，不能用 WebFetch，只能 `requests`，取 `DSI_Value`（按 `Jira_Full_Name` 匹配项目 KEY；老项目可能查不到）。
5. 命令行传中文/含双引号参数会被 PowerShell 破坏 → 走文件或 ASCII 日期。
6. `print` 含 `•`/`⚠` 等 GBK 不可编码字符会 `UnicodeEncodeError` → 用 `say()` / `log()` 输出，正文避免这类符号。
7. `History data.xlsx` 被打开时镜像同步可能失败，但正式 JSON 已先原子提交，不影响次日滚动；关闭 Excel 后可再次 `--record` 覆盖同步，旧 JSON 会自动进入 revisions。`History data.xlsx` 必须完整镜像JSON的actual/plan/snapshot/source/schema字段，并按项目+日期覆盖及7天清理。
