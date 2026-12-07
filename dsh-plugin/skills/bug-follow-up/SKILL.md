# AI 项目任务跟催

## 版本管理

- 初始版本：**V1.0**
- 后续版本按 **V1.1、V1.2 …** 顺序递增命名（小版本迭代）
- **默认使用最新版本**；每次更新 Skill 后，**必须在下方「版本历史」追加一条记录**（含版本号、日期、更新内容），并同步更新「当前生效版本」
- 当前生效版本：**V2.9**

### 版本历史

| 版本 | 日期 | 更新内容 |
|------|------|----------|
| V1.0 | 2026-07-23 | 初始版本：完成 JIRA Defect 查询（排除 Verified_SW）、Block SR4A 筛选（customfield_11518 含 "Block SR4A"）、按责任人分组、一周以上未解决统计、Outlook/notify MCP 邮件发送全流程，含数据一致性校验 |
| V1.1 | 2026-07-23 | 修正邮件项目名：`--name` 参数现同时驱动邮件主题与正文项目名（如传入 "Alcatel A03 GL" 则主题为 "Alcatel A03 GL项目今日待解决Defect信息-M/D"），不再固定显示 JIRA Key |
| V1.2 | 2026-07-23 | 明确执行默认通道：读取 Defect 数据默认使用 JIRA MCP（mcp-atlassian `jira_search`）；发送邮件默认使用 notify MCP（`send_email_notification`），notify MCP 不可用时回退到 Python 脚本（Outlook）发送 |
| V1.3 | 2026-07-24 | 新增「第二部分：Bug 日报（每日完成情况确认）」：每日确认 Bug 实际完成情况，用 `status CHANGED TO "Verified_SW" AFTER startOfDay()` 取当天解决 Defect，按经办人输出当天解决数/解决Block SR4A数/当前剩余Block SR4A数/当前剩余问题数，复用第一部分邮件模板；测试期仅发 `linxiao.lan@tcl.com` |
| V1.4 | 2026-07-24 | 为 Python 回退路径补齐日报能力：`bug_email_sender.py` 新增 `--mode daily`（`--to` 指定日报收件人，缺省测试邮箱），自带 `status CHANGED` JQL 查询与日报 HTML 构建，使 notify MCP 不可用时可直接回退到 Python/Outlook 出日报 |
| V1.5 | 2026-07-24 | 日报支持历史日期：`bug_email_sender.py` 新增 `--date YYYY-MM-DD` 与 `--yesterday` 参数，`build_resolved_jql` 改用日期字面量框定报告日 `[00:00, 次日00:00)` 时间窗；dry-run 改为将 HTML 落盘（不打印整段，避免长输出阻塞）；可用于生成"昨天/指定日"的 Bug 日报 |
| V1.6 | 2026-07-24 | Bug 日报表格改为逐人显示当前情况：`compute_daily_stats`/`build_daily_html` 中"当前剩余 Block SR4A 数 / 当前剩余问题数"由项目级总数改为按经办人拆分（每人一行，覆盖当天有解决与当前有剩余的责任人）；并支持 `--input-json` 读取 JIRA MCP 返回格式自动归一化、JIRA 查询超时由 60s 提升至 120s |
| V1.7 | 2026-07-24 | Bug 日报表格标红规则（独立双判定）：当某行「当前剩余 Block SR4A」不为 0 时，其「解决 Block SR4A 数量」为 0 则加粗标红；当某行「当前剩余问题数量」不为 0 时，其「当天解决 bug 数量」为 0 则加粗标红（`.highlight-red`）。两项独立、可只标其一 |
| V1.8 | 2026-07-24 | Bug 日报表格列顺序调整：「解决 Block SR4A 问题数量」与「当天解决 bug 数量」两列互换位置（新序：经办人 / 解决Block SR4A问题数量 / 当天解决bug数量 / 当前剩余Block SR4A问题数量 / 当前剩余问题数量），`build_daily_html` 表头与行单元格同步调整 |
| V2.0 | 2026-07-26 | 技能改名 **AI 项目任务跟催** 并新增 FR 需求开发跟催：① 第一部分新增「未完成 FR」查询（FR issue，**严格限定 Assigned/Defined/In Work 三状态，不含其他**，三者全部加引号因 Defined 是保留词、In Work 含空格）；② 邮件标题改为「{项目}项目今日待解决FR & Defect信息-X/XX」，正文新增「当前未完成FR共F个」并改文案；③ 在 Block 问题表之上新增「当前未完成FR」表（FR关键字/创建时间/概要/状态/经办人）；④ 新增 Block SR5 定义（Main CEA Comment="Block" 且 Additional CEA Comment 含 "Block TA"），生成邮件前须询问展示维度，选 SR5 时表格标题改为「当前重点Block SR5问题（优先解决）」；⑤ Block 问题表新增「问题截止日期」（创建+3天）与「是否超期」（超3天标红加粗"已超期"）两列 |
| V2.1 | 2026-07-26 | 「问题截止日期」与「是否超期」两列从仅 Block 表扩展到**第2/3/4节全部三张问题表**（即 Block 表 + 其他未解问题表 + 一周以上未解决问题表），四列顺序统一为：问题关键字 / 创建时间 / 概要 / 状态 / 经办人 / 问题截止日期 / 是否超期 |
| V2.2 | 2026-07-26 | **第二部分 Bug 日报**更新：① 邮件主题 `XXX项目Bug日报-X/XX` → `XXX项目FR开发&Bug日报-X/XX`；② 原「各经办人情况（当天解决 / 当前剩余）」表重命名为「BUG解决情况（当天解决 / 当前剩余）」；③ 在其之上新增「FR开发情况」表（列：经办人 / 当天FR开发数量 / 当前剩余待开发FR数量），当天FR开发数量 = 当天从 Assigned/Defined/In Work 走到 Verified_SW 及之后状态的 FR 数，当前剩余待开发FR数量 = 当前处于该三状态的 FR 数（JQL 三状态名全部加引号） |
| V2.3 | 2026-07-26 | **问题截止日期 / 是否超期改为以 Deadline 为优先**：第2/3/4节缺陷表若已设置 Deadline（`customfield_11550`），问题截止日期=Deadline、是否超期=今日>Deadline；未设置 Deadline 则回退原规则（截止日期=创建+3天、超期=今日−创建>3天）。缺陷查询字段加入 `customfield_11550` |
| V2.4 | 2026-07-27 | **Bug 日报「FR开发情况」表新增标红规则**：当某行「当前剩余待开发FR数量」不为 0 时，其「当天FR开发数量」若为 0，将该"0"**加粗标红**（`.highlight-red`）。判定独立于 BUG 解决情况表的两项标红规则，三者互不依赖。`build_daily_html` 中 FR 表行渲染同步加入标红逻辑 |
| V2.5 | 2026-07-27 | **正式启用实际人员发送**：① 第一部分 Step 7b 移除「临时测试覆盖」标记，`receive_mails` 默认设为「责任人邮箱 + 固定抄送人」（`ry@incartech.cn`、`sunming@incartech.cn`、`linxiao.lan@tcl.com`），不再仅发给测试邮箱；② 第二部分 Step 6 同步移除测试期配置，日报收件人改为责任人邮箱 + 固定抄送人；③ Python 脚本正式发送时（不带 `--test`）已默认发给责任人 + 抄送，本次仅同步文档描述 |
| V2.6 | 2026-08-11 | **新项目跟催确认机制**：每次用户输入新项目的跟催指令时（项目首次跟催），在 Step 1 新增强制确认环节——提示用户确认①邮件项目名（用于邮件主题与正文，如 "Alcatel A03 GL"，可能与 JIRA Key 不同）②抄送人员列表（默认为 `ry@incartech.cn`、`sunming@incartech.cn`、`linxiao.lan@tcl.com`，用户可增减）。用户确认后方可继续执行后续步骤 |
| V2.7 | 2026-08-17 | **新增 Step 0 阶段自动判定（跟催与日报共用，强制）**：每次运行前先读取项目 Confluence 主页"项目关键节点"表的 SR 时间点（用 MCP `confluence_get_page`，page_id 取自项目管理 Agent 的 `projects/project_config_{项目}.json` 或询问用户），按当前日期判定阶段并自动确定 Block 标签：① `SR4 ≤ 今日 < SR4A`（含 SR4 之前）→ 维持现有格式，Block 标签 = **Block SR4A**；② `SR4A ≤ 今日 < SR5` → 跟催与日报的重点 Block 部分改为 **Block TA**（抓取：状态为 Assigned/Opened/Resolve 的 defect 且 `customfield_11518` 含 "Block TA"，不区分大小写，**不要求** Main CEA Comment="Block"）；③ `今日 ≥ SR5` → 询问用户（可沿用 Block SR5 维度）；④ Confluence 读取失败或日期缺失 → 询问用户当前阶段。原 Step 1 的"询问展示维度"仅在 ③④ 情形执行。`bug_email_sender.py` 的 `--block-type` 新增 `ta` 选项；日报模式统计列名（解决/剩余 Block 数量）随阶段动态切换为对应 Block 标签 |
| V2.8 | 2026-08-21 | **运行零临时文件**：① dry-run 模式不再落盘 HTML（移除 V1.5 的落盘行为），改为仅打印 HTML 生成统计（长度、不落盘、未实际发送），跟催与日报均适用；② 运行全程不生成任何临时文件（HTML/JSON 均不写盘）；③ 清理历史遗留临时产物（bug_daily/bug_follow 系列 HTML、jira_daily_mcp_input.json 等）。如需完整 HTML 内容，请人工运行脚本或临时修改代码，Skill 正常运行不产生任何文件 |
| V2.9 | 2026-09-18 | **脚本工程合并（单一入口）**：本目录 23 个一次性/中间脚本全部删除，`bug_email_sender.py` 成为唯一 Python 入口（跟催+日报双模式不变），并并入三处历史独特逻辑：① `--method notify` 新增 notify MCP 发送通道（标准库 urllib 实现 initialize → Mcp-Session-Id → tools/call send_email_notification 的 HTTP/SSE 协议，与 SKILL.md 方式A一致，免 httpx 依赖）；② JIRA Bearer token 解析链：环境变量 `JIRA_BASIC_TOKEN` → 回退读 `~/.workbuddy/mcp.json` 的 `mcpServers[*].env.JIRA_PERSONAL_TOKEN`（不再必须手动传环境变量）；③ CEA 字段双兼容（`customfield_11518/11539` 与显示名 `Additional/Main CEA Comment`）及 MCP 扁平数据归一化增强（字符串 status、assignee_display/email 等别名，`--input-json` 支持 `fr`/`frs` 键名）。follow/daily 两模式 dry-run 均验证通过 |


## Skill描述

本 Skill 包含两部分：
- **第一部分（项目任务跟催）**：每天跟踪指定项目的 **FR 需求开发** 与 **Defect 消减** 情况，查询未完成 FR、待解决 Defect、按 Confluence SR 时间点自动判定阶段并筛选 Block SR4A / Block TA / Block SR5、按责任人分组并发送提醒邮件。
- **第二部分（Bug 日报）**：在跟催之后，每日确认 Bug 实际完成情况与 FR 开发进度，输出 FR 开发情况表（当天FR开发数量 / 当前剩余待开发FR数量）与 BUG 解决情况表（当天解决 / 当前剩余），并发送日报邮件。

两部分读取数据均默认使用 JIRA MCP，发送邮件均默认使用 notify MCP（不可用时回退 Python/Outlook）。

## 触发条件

- **第一部分（项目任务跟催）**：当用户需要跟催/跟踪某项目的 Bug 消减或 FR 需求开发情况、发送 Defect/FR 待解决提醒邮件时触发。关键词：bug跟催、defect提醒、待解决缺陷、block问题跟踪、bug消减、FR跟催、FR需求、需求跟催。
- **第二部分（Bug 日报）**：当用户要求"提供 xx 项目 bug 日报""xx 项目每日完成情况""确认 bug 实际完成情况"时触发。关键词：bug日报、每日完成、完成情况确认、defect日报、日报。

## 输入参数

| 参数 | 说明 | 来源 |
|------|------|------|
| 项目名 | JIRA项目Key（如WK2628） | 人工输入 |

## 工作流程

### Step 0: 阶段自动判定（强制，跟催与日报共用，每次运行前执行）

**每次运行前**必须先读取项目 Confluence 主页上的 SR 时间点，按当前日期判定阶段并自动确定 Block 标签。

**读取方式**（Confluence 唯一来源，与项目管理 Agent V2.2 规则一致）：
1. 获取项目 Confluence 主页 page_id：优先读取项目管理 Agent 的 `0-项目管理Agent/.codebuddy/skills/idh-project-agent/projects/project_config_{项目Key}.json` 中的 `confluence_page_id` 字段；若该项目无配置文件，向用户询问 page_id 或 Confluence 链接。
2. 用 MCP `confluence_get_page`（server: `mcp-atlassian`）读取页面，从"项目关键节点"表中解析 **SR4 / SR4A / SR5** 三个节点的日期。

**阶段判定与 Block 标签规则**（按当前日期 `today`）：

| 阶段区间 | Block 标签 | 说明 |
|----------|-----------|------|
| `today < SR4A`（含 SR4 之前及 SR4~SR4A 之间） | **Block SR4A** | 维持现有跟催/日报格式 |
| `SR4A ≤ today < SR5` | **Block TA** | 重点 Block 部分改为「当前重点Block TA问题」 |
| `today ≥ SR5` | 询问用户 | 保留原询问机制（可选 Block SR5 维度） |

- 判定结果 `{block_label}` 贯穿后续所有步骤：Step 3 筛选、Step 6 邮件模板、日报统计列名均使用该标签。
- **Block TA 抓取方式**：状态为 Assigned/Opened/Resolve 的 defect 且 `customfield_11518`（Additional CEA Comment）字符串值含 **"Block TA"**（不区分大小写）。**注意**：与 Block SR5 定义不同，Block TA **不要求** Main CEA Comment（`customfield_11539`）= "Block"。
- **异常处理**：Confluence 读取失败或 SR4A/SR5 日期缺失时，不得猜测阶段，须向用户询问"当前项目处于哪个阶段（SR4A 前或 SR4A~SR5 之间）"后确定 Block 标签。

### Step 1: 询问项目名与展示维度

向用户询问需要跟催的 JIRA 项目名称（项目Key），以及是否需要指定抄送人。

**新项目确认（强制，首次跟催某项目时必须执行）**：

当用户输入一个**新项目**的跟催指令时（即该项目此前未跟催过），**必须**在开始查询前向用户确认以下两项信息，用户确认后方可继续：

1. **邮件项目名**：用于邮件主题与正文中的项目显示名称。可能与 JIRA 项目 Key 不同（如 JIRA Key 为 `B3F`，但邮件项目名应为 `Alcatel A03 GL`）。请向用户确认："邮件中显示的项目名称是什么？"
2. **抄送人员**：邮件的固定抄送人列表。默认为 `ry@incartech.cn`、`sunming@incartech.cn`、`linxiao.lan@tcl.com`。请向用户确认："抄送人员是否为默认列表（ry@incartech.cn、sunming@incartech.cn、linxiao.lan@tcl.com）？是否需要增加或删除？"

> **判定方式**：如果用户本次输入的项目 Key 在当前会话中首次出现，即视为新项目，触发上述确认。用户确认后，后续同一项目的跟催指令不再重复确认（除非用户主动提出修改）。

**展示维度（Block 标签，默认自动确定）**：
- **默认直接采用 Step 0 阶段判定结果**，不再逐次询问用户：
  - `today < SR4A` → Block 标签 = **Block SR4A**（维持现有格式）：按 `customfield_11518` 含 "Block SR4A" 筛选，表格标题为「当前重点Block SR4A问题（优先解决）」；
  - `SR4A ≤ today < SR5` → Block 标签 = **Block TA**：按 `customfield_11518` 含 "Block TA" 筛选（不区分大小写），表格标题为「当前重点Block TA问题（优先解决）」，其余展示列完全一致（含问题截止日期 / 是否超期两列）；
- 仅以下情形询问用户：
  - `today ≥ SR5`（Step 0 判定为询问）→ 询问是否沿用 **Block SR5** 维度：按 Main CEA Comment = "Block" 且 Additional CEA Comment 含 "Block TA" 筛选，表格标题改为「当前重点Block SR5问题（优先解决）」；
  - Step 0 Confluence 读取失败/日期缺失 → 询问当前所处阶段后确定 Block 标签；
- 用户明确指定维度时（如"按 Block SR5 出"），以用户指定为准。

> Block 标签影响正文中的 Block 标签、Block 表格标题与筛选逻辑（不影响邮件标题）。

### Step 2: JIRA查询Defect（默认使用 JIRA MCP）

使用 **MCP工具 `jira_search`**（server: `mcp-atlassian`）执行JQL查询，作为读取 Defect 数据的默认方式。

**JQL语句**：
```jql
project = {项目名} AND issuetype = Defect AND status in (Assigned, Opened, Resolve)
```

**fields参数**：
```
summary,status,created,assignee,customfield_11539,customfield_11518
```

**关键说明**：
- `customfield_11539` = **Main CEA Comment** 字段，值为 "Block"/"Top" 等；**Block SR5 判定**需其等于 "Block"
- `customfield_11518` = **Additional CEA Comment** 字段（字符串类型）：含 "Block SR4A" 判定 Block SR4A 问题；含 "Block TA" 判定 Block TA / Block SR5 问题（均不区分大小写）
- FR 需求为独立 issue type（`issuetype = FR`），字段语义与 Defect 一致
- 如果结果超过50条，使用 `start_at` 参数分页查询，直到获取全部结果
- **重要**：JIRA查询结果中可能包含 `Verified_SW` 状态的defect（与Resolve同属"处理中"category），需要在代码中**排除** `Verified_SW` 状态的defect，只保留 Assigned/Opened/Resolve 三种状态

**调用示例**：
```json
{
  "jql": "project = WK2628 AND issuetype = Defect AND status in (Assigned, Opened, Resolve)",
  "fields": "summary,status,created,assignee,customfield_11539,customfield_11518",
  "limit": 50,
  "start_at": 0
}
```

### Step 2b: 查询未完成 FR（FR 需求开发跟催）

使用 `jira_search` 查询当前项目处于 `Assigned / Define / In Work` 状态的 FR 问题：

**JQL语句**：
```jql
project = {项目名} AND issuetype = FR AND status in ("Assigned", "Defined", "In Work")
```
- 「未完成 FR」严格指 **Assigned / Defined / In Work** 三种状态的 FR，**不包含其他状态**（如 Delivered / Postponed / 已关闭 等）。
- 三个状态名**全部加引号**：`Defined` 是 JQL 保留词、`In Work` 含空格，不加引号会报 JQL 400。

**fields参数**：同 Step 2（`summary,status,created,assignee,customfield_11539,customfield_11518`）。

**说明**：
- 这些 FR 即为「未完成 FR」，按 `assignee.displayName` 与 Defect 一同分组，每个责任人邮件中单独一张「当前未完成FR」表（位于 Block 问题表之上）。
- 统计数字「当前未完成 FR 共 F 个」= 该责任人名下未完成 FR 数量。
- FR 与 Defect 的字段语义一致（关键字/创建时间/概要/状态/经办人均取自相同字段）。

### Step 3: 筛选重点 Block 问题（Block 标签由 Step 0 判定）

遍历 Step 2 返回的所有 Defect，依据 Step 0 判定的 Block 标签（{block_label}）筛选：

- **Block SR4A 问题**（`today < SR4A` 时）：`customfield_11518`（Additional CEA Comment）字符串值包含 **"Block SR4A"**（大小写不敏感）。
- **Block TA 问题**（`SR4A ≤ today < SR5` 时）：`customfield_11518`（Additional CEA Comment）字符串值包含 **"Block TA"**（大小写不敏感）。**不要求** Main CEA Comment = "Block"。
- **Block SR5 问题**（用户明确指定时）：`customfield_11539`（Main CEA Comment）值等于 **"Block"**（精确、不区分大小写）**且** `customfield_11518` 含 **"Block TA"**（大小写不敏感）。
- 其余 Defect 为「其他问题」。

> Block TA / Block SR5 表格的展示列与 Block SR4A 完全一致（含问题截止日期 / 是否超期两列）。

> **注意**：Additional CEA Comment 为字符串类型字段（非下拉选项），直接对其字符串值做 `lower()` 后判断是否包含对应子串（"block sr4a" / "block ta"），无需读取 `value` 属性。

### Step 4: 按责任人分组

将Defect按 `assignee.displayName`（经办人显示名）分组。

**责任人范围**：以JIRA返回的实际assignee为准，对所有有Defect的责任人分别发送邮件。

每个责任人的数据结构：
```
责任人名称
├── Block{block_label}问题列表（按Step 0判定标签筛选的defect）
├── 其他问题列表（其余defect）
├── 一周以上未解决问题列表（创建日期距今>7天的defect，含Block和其他）
├── 总Defect数 Y = Block数 + 其他数
├── Block{block_label}问题数 X = Block列表长度
└── 一周以上未解决问题数 Z = 一周以上列表长度
```

### Step 5: 获取责任人邮箱

从JIRA返回的 `assignee.email` 字段直接获取责任人邮箱地址（jira_search 返回的 assignee 对象中已包含 email）。
如果email为空，通过 `jira_search` 查询用户信息或向用户询问。

### Step 6: 构建邮件HTML

**邮件主题格式**：
```
{项目名}项目今日待解决FR & Defect信息-{M}/{D}
```
- `{M}/{D}` = 今日月份/日期（如 7/15）

**示例**：`Alcatel A03 GL项目今日待解决FR & Defect信息-7/15`

**邮件正文HTML结构**：

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<style>
  body {
    padding: 25px 35px;
    line-height: 1.8;
    font-size: 15px;
    font-family: "Microsoft YaHei", "微软雅黑", sans-serif;
    color: #222;
  }
  .highlight-red {
    color: #ff0000;
    font-weight: bold;
  }
  h2 {
    font-size: 16px;
    margin: 22px 0 10px;
    background-color: #f6f6f6;
    padding: 6px 12px;
  }
  a {
    color: #0066cc;
    word-break: break-all;
  }
  table {
    border-collapse: collapse;
    width: 100%;
    margin-top: 10px;
    margin-bottom: 15px;
    font-size: 14px;
  }
  th, td {
    border: 1px solid #ccc;
    padding: 8px 10px;
    text-align: left;
    vertical-align: top;
  }
  th {
    background-color: #f6f6f6;
    font-weight: bold;
    text-align: center;
  }
  .footer {
    margin-top: 30px;
    color: #888;
    font-size: 13px;
  }
</style>
</head>
<body>

<p>{责任人}您好，</p>

<p>以下为<span class="highlight-red">{项目名}</span>项目分配给您的待完成FR和Defect。当前未完成FR共<span class="highlight-red">{F}</span>个；未解决问题共<span class="highlight-red">{Y}</span>个，其中未解{Block标签}问题共<span class="highlight-red">{X}</span>个，一周以上未解决问题共<span class="highlight-red">{Z}</span>个，请您尽快处理相关软件需求和问题。</p>

<h2>1. 当前未完成FR</h2>
<table>
<thead><tr>
<th>FR关键字</th>
<th>创建时间</th>
<th>概要</th>
<th>状态</th>
<th>经办人</th>
</tr></thead>
<tbody>
<!-- 每行一个未完成 FR（status in ("Assigned", "Defined", "In Work")） -->
<tr>
<td><a href="https://jira.tcl.com/browse/{key}">{key}</a></td>
<td>{created}</td>
<td>{summary}</td>
<td>{status}</td>
<td>{assignee}</td>
</tr>
</tbody>
</table>

<h2>2. 当前重点{Block标签}问题<span class="highlight-red">（优先解决）</span></h2>
<table>
<thead><tr>
<th>问题关键字</th>
<th>创建时间</th>
<th>概要</th>
<th>状态</th>
<th>经办人</th>
<th>问题截止日期</th>
<th>是否超期</th>
</tr></thead>
<tbody>
<!-- 每行一个Block defect -->
<tr>
<td><a href="https://jira.tcl.com/browse/{key}">{key}</a></td>
<td>{created}</td>
<td>{summary}</td>
<td>{status}</td>
<td>{assignee}</td>
<td>{截止日期 = 有Deadline则以Deadline为准，否则创建日期+3天，YYYY-MM-DD}</td>
<td>{是否超期}</td>
</tr>
</tbody>
</table>

<h2>3. 其他未解问题</h2>
<table>
<thead><tr>
<th>问题关键字</th>
<th>创建时间</th>
<th>概要</th>
<th>状态</th>
<th>经办人</th>
<th>问题截止日期</th>
<th>是否超期</th>
</tr></thead>
<tbody>
<!-- 每行一个非Block defect -->
<tr>
<td><a href="https://jira.tcl.com/browse/{key}">{key}</a></td>
<td>{created}</td>
<td>{summary}</td>
<td>{status}</td>
<td>{assignee}</td>
<td>{截止日期 = 有Deadline则以Deadline为准，否则创建日期+3天，YYYY-MM-DD}</td>
<td>{是否超期}</td>
</tr>
</tbody>
</table>

<h2>4. 一周以上未解决问题</h2>
<table>
<thead><tr>
<th>问题关键字</th>
<th>创建时间</th>
<th>概要</th>
<th>状态</th>
<th>经办人</th>
<th>问题截止日期</th>
<th>是否超期</th>
</tr></thead>
<tbody>
<!-- 每行一个创建超过7天的defect（今日日期 - 创建日期 > 7天） -->
<tr>
<td><a href="https://jira.tcl.com/browse/{key}">{key}</a></td>
<td>{created}</td>
<td>{summary}</td>
<td>{status}</td>
<td>{assignee}</td>
</tr>
</tbody>
</table>

<div class="footer">
<p>此邮件由AI 项目任务跟踪系统自动发送。</p>
</div>

</body>
</html>
```

**字段渲染规则**：
- **问题关键字 / FR关键字**：渲染为超链接 `<a href="https://jira.tcl.com/browse/{key}">{key}</a>`
- **创建时间**：格式化为 `YYYY-MM-DD`（从JIRA的ISO格式转换）
- **概要**：直接使用 `summary` 字段值
- **状态**：使用 `status.name`（如 Assigned/Opened/Resolve；FR 为 Assigned/Defined/In Work）
- **经办人**：使用 `assignee.displayName`
- **问题截止日期**（第2/3/4节缺陷表均含此列）：若该 Defect 已设置 Deadline（`customfield_11550`），则**以 Deadline 为准**，格式 `YYYY-MM-DD`；若未设置 Deadline，则回退为「创建时间 + 3 天」。
- **是否超期**（第2/3/4节缺陷表均含此列）：若该 Defect 有 Deadline，则判定「今日日期 − Deadline > 0 天」（即已超过 Deadline）；若无 Deadline，则判定「今日日期 − 创建日期 > 3 天」。超期 → 渲染为 `<span class="highlight-red">已超期</span>`（红色加粗）；否则渲染为 `未超期`（黑色、不加粗）。
- **执行标准**：含有问题截止日期与是否超期两列的缺陷表，一律以上述「优先用 Deadline、无则回退创建+3天」为执行标准。

**空列表处理**：
- 如果未完成 FR 列表为空，显示 "当前无未完成FR。"
- 如果Block SR4A/SR5问题列表为空，显示 "当前无{Block标签}问题。"
- 如果其他问题列表为空，显示 "当前无其他未解问题。"
- 如果一周以上未解决问题列表为空，显示 "当前无一周以上未解决问题。"

**数据一致性校验（必须执行，否则正文统计会与表格不符）**：

邮件开头统计句（"当前未完成FR共**{F}**个；未解决问题共**{Y}**个，其中未解{Block标签}问题共**{X}**个，一周以上未解决问题共**{Z}**个"）中的四个数字，**必须直接由下方表格实际渲染出的行数得出，严禁另行独立计算或凭印象填写**。对应关系严格如下：

- `F`（未完成 FR 数）= 第1节「当前未完成FR」表格行数
- `Y`（总Defect数）= 第2节「当前重点{Block标签}问题」表格行数 + 第3节「其他未解问题」表格行数
- `X`（未解{Block标签}问题数）= 第2节「当前重点{Block标签}问题」表格行数
- `Z`（一周以上未解决问题数）= 第4节「一周以上未解决问题」表格行数

**发送前必须逐项核对**：先把每个表格真正渲染出的数据行数出来，再填入对应数字，确保正文统计与表格行数逐一相等。空列表时对应表格显示占位文案（如"当前无{Block标签}问题。"），此时该数字为 0。

> 反例（错误示范）：若第2节表格实际有 11 行、第3节有 1 行、第4节有 6 行、第1节有 5 行，则必须写成 F=5、Y=12、X=11、Z=6；若写成 X=10 或 Z=7 即为与表格不符，属于统计错误，发送前必须纠正。

**一周以上未解决问题统计规则**：
- 统计范围：该责任人名下所有Assigned/Opened/Resolve状态的defect（含Block和其他）
- 判定方式：今日日期减去defect的创建日期（`created`字段），差值大于7天则列入此表格
- 日期计算：仅按日期比较（忽略时间部分），如今日为2026-07-17，defect创建日期为2026-07-09，差值为8天 > 7天，则列入
- 表格格式与 FR / 其他表一致（5列：问题关键字、创建时间、概要、状态、经办人）

### Step 7: 发送邮件（默认 notify MCP，失败回退 Python）

发送方式有两种，**默认使用 notify MCP**；仅当 notify MCP 不可用时，回退到 Python 脚本：
- **方式A（默认，MCP）**：使用 notify MCP 的 `send_email_notification` 发送（见 Step 7a / 7b）。**优先采用**。
- **方式B（回退，Python）**：当 notify MCP 不可用（如未连接、鉴权失败、调用报错等）时，运行本目录下的 `bug_email_sender.py` 脚本发送邮件（见 Step 7c）。

> 回退到方式B时，Step 2~6 的查询、筛选、分组、HTML构建逻辑与方式A完全一致，仅"发送"环节改由 Python 脚本完成（脚本会自行调用 JIRA REST API 查询并发送，无需 MCP）。

**回退判定**：若 notify MCP 调用 `send_email_notification` 报错或无法连接，则自动切换至方式B（Python / Outlook）完成发送，并向用户说明已回退。

使用 **MCP工具 `send_email_notification`**（server: `notify`）发送邮件（直接发送，不预览）。

> **注意**：根据memory规则，邮件不需要打开浏览器页面预览，直接发送即可。

**Step 7a: 构建邮件HTML**

AI根据Step 6的模板，为每个责任人构建完整的HTML邮件内容。

**HTML要求**：
- 内容需压缩成一行，移除多余空格，减小体积
- 避免使用 `\n` 换行符，改用 `<br>` 代替
- 将HTML作为 `template_params` 数组的第一个元素传入
- **JSON转义（重要）**：summary 等字段可能包含 ASCII 双引号 `"` 或反斜杠 `\`，会直接破坏 `template_params` 的 JSON 参数导致发送失败。生成时务必将字段中的 ASCII 双引号替换为中文引号 `“ ”`，或对双引号/反斜杠做 JSON 转义（`\"`、`\\`）。HTML 标签属性统一使用单引号 `'` 也可避免此问题。

**Step 7b: 调用notify MCP发送**

**调用参数**：
- `receive_mails`: 收件人数组 = 责任人邮箱 + 固定抄送人。
- `subject`: 邮件主题（Step 6格式）
- `template_params`: `[html_content]`（HTML内容数组）

> **说明**：notify MCP无独立CC字段，固定抄送人邮箱需一并加入 `receive_mails` 数组。
> **固定抄送人**：`ry@incartech.cn`、`sunming@incartech.cn`、`linxiao.lan@tcl.com`

**调用示例（正式）**：
```json
{
  "receive_mails": ["zhangsan@tcl.com", "ry@incartech.cn", "sunming@incartech.cn", "linxiao.lan@tcl.com"],
  "subject": "Alcatel A03 GL项目今日待解决Defect信息-7/15",
  "template_params": ["<完整HTML内容>"]
}
```

发送成功后会返回 `msgId`。

### Step 7c: Python 自动推送（备选方式B，Outlook 发送）

运行本目录下的 `bug_email_sender.py`，由脚本自行调用 JIRA REST API 查询 Defect，并通过**本机 Outlook COM 自动化**发送邮件（无需 SMTP 凭据，使用当前登录的 Outlook 账号）。查询/筛选/分组/HTML 构建逻辑与方式A完全一致。

**前置条件**：
- 安装依赖：`pip install requests pywin32`
- 本机已安装并登录 Outlook（首次发送可能弹出安全确认，允许即可）
- JIRA 鉴权：将 mcp-atlassian 的 `JIRA_PERSONAL_TOKEN` 以环境变量 `JIRA_BASIC_TOKEN` 传入，脚本会作为 **Bearer** 凭证调用 `https://jira.tcl.com/rest/api/2/search`（实测有效）

**运行命令**：
```bash
# 通过 Outlook 正式发送（按责任人 + 固定抄送人）
python bug_email_sender.py --project B3F --method outlook

# 通过 notify MCP 发送（等价 SKILL.md 方式A，无需本机 Outlook）
python bug_email_sender.py --project B3F --method notify

# 仅发送给测试邮箱（自测，不发给责任人）
python bug_email_sender.py --project B3F --method outlook --test

# dry-run：只打印统计（不落盘、不实际发送，零临时文件）
python bug_email_sender.py --project B3F --dry-run

# 备选：改用 SMTP 发送（需在 CONFIG 填 SMTP 配置）
python bug_email_sender.py --project B3F --method smtp
```

**前置条件补充（V2.9）**：
- JIRA 鉴权自动解析链：优先环境变量 `JIRA_BASIC_TOKEN`；未设置时自动读取 `~/.workbuddy/mcp.json` 中 `mcpServers[*].env.JIRA_PERSONAL_TOKEN`，通常无需手动传 token。
- `--method notify` 使用 CONFIG 中 `NOTIFY_URL`（可用环境变量 `NOTIFY_URL` 覆盖）。

**脚本内置逻辑（与本文档 Step 2~6 对齐）**：
- JQL：`project = {项目名} AND issuetype = Defect AND status in (Assigned, Opened, Resolve)`，分页拉全，排除 `Verified_SW`
- Block 判定（`--block-type` 参数，与 Step 0 阶段判定结果保持一致）：
  - `sr4a`（默认）：`customfield_11518` 含 "block sr4a"（不区分大小写）
  - `ta`：`customfield_11518` 含 "block ta"（不区分大小写，不要求 Main CEA Comment="Block"）
  - `sr5`：Main CEA Comment = "Block" 且 `customfield_11518` 含 "block ta"
- 一周以上：今日日期 - 创建日期 > 7 天
- 按 `assignee` 分组，构建与方式A相同的 HTML 邮件，逐人通过 Outlook 发送
- 统计数字严格等于各表格实际行数（数据一致性校验）

### Step 8: 汇报结果

向用户汇报发送结果：
- 查询到的Defect总数
- Block{block_label}问题数
- 其他问题数
- 邮件发送状态（成功/失败）
- 发送的责任人及邮箱

## 字段映射参考

| 业务字段 | JIRA字段 | 说明 |
|----------|----------|------|
| 问题关键字 | `key` | 如 WK2628-123 |
| 概要 | `summary` | 问题标题 |
| 状态 | `status.name` | Assigned/Opened/Resolve |
| 创建时间 | `created` | ISO格式时间 |
| 经办人 | `assignee.displayName` | 责任人显示名 |
| 经办人邮箱 | `assignee.email` | 用于发送邮件 |
| 问题类型 | `issuetype` | Defect / FR，区分缺陷与需求 |
| Main CEA Comment | `customfield_11539` | Block SR5 判定需其值等于 "Block" |
| Additional CEA Comment | `customfield_11518` | 字符串，含"Block SR4A"判 Block SR4A，含"Block TA"判 Block TA / Block SR5（不区分大小写） |

## 注意事项

1. **JIRA分页**：如果Defect数量超过50，需使用 `start_at` 参数分页查询直到获取全部。
2. **Block 判断**：`customfield_11518`（Additional CEA Comment）为字符串类型，直接对其值转小写后检查是否包含对应子串（"block sr4a" / "block ta"，不区分大小写），具体用哪个由 Step 0 阶段判定决定。
3. **责任人范围**：以JIRA返回的实际assignee为准，对所有有Defect的责任人分别发送邮件。
4. **邮件直接发送**：通过notify MCP直接发送，不预览。
5. **日期格式**：邮件主题中的日期为 `M/D` 格式（如7/15），不补零。
6. **时间格式**：创建时间统一格式化为 `YYYY-MM-DD`。

---

## 第二部分：Bug 日报（每日完成情况确认）

> 本部分用于"跟催之后每日确认 Bug 实际完成情况"。当用户提出"提供 xx 项目 bug 日报 / 每日完成情况 / 确认 bug 实际完成情况"时执行。
> 读取 Defect 默认使用 JIRA MCP；发送邮件默认 notify MCP（不可用时回退 Python/Outlook），与第一部分 Step 7 一致。
> **指定历史日期**：支持生成"昨天 / 指定日"的日报。Python 回退路径用 `--date YYYY-MM-DD` 或 `--yesterday` 参数（如 `python bug_email_sender.py --project B3F --name "Alcatel A03 GL" --mode daily --yesterday`），JQL 用日期字面量精确框定报告日当天时间窗；JIRA MCP 路径则在 Step 2 的 `AFTER startOfDay()` 处替换为对应日期边界（如 `AFTER "2026-07-23" BEFORE "2026-07-24"`）。

### 输入参数

| 参数 | 说明 | 来源 |
|------|------|------|
| 项目名 | JIRA项目Key（如B3F） | 人工输入 |
| 收件人 | 责任人邮箱 + 固定抄送人（`ry@incartech.cn`、`sunming@incartech.cn`、`linxiao.lan@tcl.com`） | 固定配置 |

### 工作流程

#### Step 1: 询问项目名与阶段判定

向用户询问需要出日报的 JIRA 项目 Key（同第一部分 Step 1）。

**阶段判定（强制）**：同第一部分 Step 0 —— 日报**每次运行前**也必须先读取项目 Confluence 主页 SR 时间点判定阶段，确定 Block 标签（`today < SR4A` → Block SR4A；`SR4A ≤ today < SR5` → Block TA；`today ≥ SR5` 或读取失败 → 询问用户）。日报中所有「Block SR4A」列名与统计均替换为该 Block 标签。

> **新项目确认**：若该项目在当前会话中首次出现（未跟催过），同样需执行第一部分 Step 1 的新项目确认环节（确认邮件项目名与抄送人员），用户确认后方可继续。

#### Step 2: 查询当天已解决的 Defect（默认 JIRA MCP）

**目标**：找出"当天（今日）状态从 Assigned/Opened/Resolve 走到 Verified_SW 及之后状态"的 Defect。

**方式**：默认使用 `jira_search`（mcp-atlassian）。优先利用 JIRA 的 `status CHANGED` JQL 语法按"状态变更发生在当天"筛选，避免逐条查 changelog。

**JQL（当天解决的 Defect）**：
```jql
project = {项目名} AND issuetype = Defect
AND status CHANGED TO "Verified_SW" AFTER startOfDay()
AND status WAS IN (Assigned, Opened, Resolve) BEFORE startOfDay()
```

**关键说明**：
- `status CHANGED TO "Verified_SW" AFTER startOfDay()`：今日状态变更为 Verified_SW 的 defect（即今日实际完成验证），判定"解决"以该变更时间落在今日为准。
- `status WAS IN (Assigned, Opened, Resolve) BEFORE startOfDay()`：确保是"从待解决状态走出"，排除原本就处于后续状态的历史单。
- **"及之后状态"处理**：若项目在 Verified_SW 之后还有后续状态（如 Closed）且需纳入，可追加 `OR status CHANGED TO "Closed" AFTER startOfDay()`；或改用 `status WAS IN (Assigned, Opened, Resolve) BEFORE startOfDay() AND status NOT IN (Assigned, Opened, Resolve)` 配合 changelog 判定。以各项目实际工作流状态名为准。
- **经办人**：取该 defect 当前 `assignee.displayName`。
- **fields**：`summary,status,created,assignee,customfield_11518,customfield_11539,updated`

> **备选（MCP 不支持 status CHANGED JQL 时）**：先查 `project = {项目名} AND issuetype = Defect AND status NOT IN (Assigned, Opened, Resolve)` 全量，再对每条用 changelog（`expand=changelog`）找到状态变更为 Verified_SW 的日期是否为今日，是则计入当天解决。

#### Step 3: 查询当前剩余问题（用于剩余量统计）

复用第一部分 Step 2 的查询，获取当前仍处于 `Assigned/Opened/Resolve` 的 Defect 全集（含 `customfield_11518`）：
```jql
project = {项目名} AND issuetype = Defect AND status in (Assigned, Opened, Resolve)
```
据此计算项目级总数（用于概览句），并保留集合中每条 Defect 的经办人信息，供 Step 4 按人拆分。
- **当前剩余问题数量** = 该集合总数
- **当前剩余 Block{block_label} 问题数量** = 该集合中 `customfield_11518` 含 Step 0 判定标签对应子串（"block sr4a" / "block ta"，不区分大小写）的数量

#### Step 3b: 查询 FR 开发情况（新增）

日报在 BUG 解决情况之上新增「FR开发情况」表，两列定义如下：

- **当天FR开发数量**：当天从 `Assigned/Defined/In Work` 状态走到 `Verified_SW 及之后状态`（即 `Verified_SW / Verified / Delivered / 已关闭`）的 FR 数量。用 `status CHANGED` JQL 取当天变更，并限定此前处于三开发状态：
```jql
project = {项目名} AND issuetype = FR
AND status WAS IN ("Assigned", "Defined", "In Work") BEFORE startOfDay()
AND (status CHANGED TO "Verified_SW" AFTER startOfDay()
     OR status CHANGED TO "Verified" AFTER startOfDay()
     OR status CHANGED TO "Delivered" AFTER startOfDay()
     OR status CHANGED TO "已关闭" AFTER startOfDay())
```
  - 历史日期：`AFTER startOfDay()` 替换为 `AFTER "{日期}" BEFORE "{次日}"`，`BEFORE startOfDay()` 替换为 `BEFORE "{日期}"`。
  - `Defined` 是 JQL 保留词、`In Work` 含空格，三状态名**全部加引号**。
- **当前剩余待开发FR数量**：当前仍处于 `Assigned/Defined/In Work` 三状态的 FR 数量（即第一部分的「未完成 FR」），复用第一部分 `issuetype = FR AND status in ("Assigned","Defined","In Work")` 查询，按 `assignee.displayName` 拆分到「FR开发情况」表。
- 按经办人分组：取 `assignee.displayName`，合并「当天FR开发数量」与「当前剩余待开发FR数量」两列，覆盖当天有 FR 开发或当前仍有待开发 FR 的责任人。
- **标红规则**：当某行「当前剩余待开发FR数量」不为 0 时，其「当天FR开发数量」若为 0，将该"0"**加粗标红**（`.highlight-red`）。即有待开发 FR 但当天未完成任何 FR 开发的，标红当天开发数；该判定独立于 BUG 解决情况表的两项标红规则，三者互不依赖。

#### Step 4: 按经办人统计（逐人显示当前情况）

将 Step 2 的当天解决 Defect 与 Step 3 的当前剩余 Defect **合并**，统一按 `assignee.displayName` 分组统计，每个相关责任人均占一行（覆盖：当天有解决的经办人 + 当前仍有剩余的经办人），每人一行显示其自身情况：

| 经办人 | 解决{Block标签}问题数量 | 当天解决bug数量 | 当前剩余{Block标签}问题数量 | 当前剩余问题数量 |
|--------|----------------------|----------------|--------------------------|----------------|
| {经办人} | {该人当天解决的Block{标签}数} | {该人当天解决数} | {该人当前剩余的Block{标签}数} | {该人当前剩余问题数} |

- **解决{Block标签}问题数量**：其中 `customfield_11518` 含 Step 0 判定标签对应子串（"block sr4a" / "block ta"）的数量（列位于「当天解决bug数量」之前）
- **当天解决bug数量**：该经办人当天走到 Verified_SW 及之后的 defect 数
- **当前剩余{Block标签}问题数量**：Step 3 集合中 `assignee` 为该经办人、`customfield_11518` 含 Step 0 判定标签对应子串（不区分大小写）的数量（**按人拆分**，不再是项目级总数）
- **当前剩余问题数量**：Step 3 集合中 `assignee` 为该经办人的 defect 总数（**按人拆分**）
- 概览句仍使用项目级总数（今日共解决 N / 当前剩余 X 等），表格内每行则为该经办人自身数值
- **标红规则**（两个独立判定，互不依赖）：
  - 当某行「当前剩余 {Block标签} 问题数量」不为 0 时，其「解决 {Block标签} 问题数量」若为 0，将该"0"**加粗标红**；
  - 当某行「当前剩余问题数量」不为 0 时，其「当天解决 bug 数量」若为 0，将该"0"**加粗标红**。
  - 样式使用 `.highlight-red`（红色加粗）。即有剩余 Block{标签} 但当天未解决 Block{标签} 的，标红后者；有剩余问题但当天未解决任何 bug 的，标红前者；两者独立，可只标其一。

#### Step 5: 构建邮件 HTML（复用第一部分模板）

邮件模板**复用第一部分 Step 6 的 HTML 结构与样式**（CSS、超链接渲染规则、`footer` 一致），仅正文内容替换为日报：

**邮件主题格式**：
```
{项目名}项目FR开发&Bug日报-{M}/{D}
```
**示例**：`Alcatel A03 GL项目FR开发&Bug日报-7/24`

**正文结构**：
- 问候 + 概览句：今日共解决 **N** 个 Defect（其中 Block{标签} **M** 个）；当前剩余 **X** 个 Defect（其中 Block{标签} **Y** 个）；今日 FR 开发完成 **F1** 个；当前剩余待开发 FR **F2** 个
- **表 1「FR开发情况」**（位于 BUG 解决情况表之上）：列 = 经办人 / 当天FR开发数量 / 当前剩余待开发FR数量，数据取自 Step 3b。**标红规则**：当某行「当前剩余待开发FR数量」不为 0 时，其「当天FR开发数量」若为 0，将该"0"加粗标红（`.highlight-red`）
- **表 2「BUG解决情况（当天解决 / 当前剩余）」**：列 = 经办人 / 解决{Block标签}问题数量 / 当天解决bug数量 / 当前剩余{Block标签}问题数量 / 当前剩余问题数量，数据取自 Step 4
- （可选）当天解决 Defect 明细列表（问题关键字超链接 + 概要 + 状态 + 经办人）
- `footer`：此邮件由AI 项目任务跟踪系统自动发送。

**数据一致性校验**：表格中"当天解决"数字必须等于 Step 2 实际检索到的对应 defect 行数；剩余量必须等于 Step 3 实际统计值，严禁凭印象填写。

#### Step 6: 发送邮件

- 发送方式同第一部分 Step 7：**默认 notify MCP，失败回退 Python/Outlook**。
- `receive_mails` = 责任人邮箱 + 固定抄送人（`ry@incartech.cn`、`sunming@incartech.cn`、`linxiao.lan@tcl.com`），与第一部分一致。
- Python 回退路径正式发送时（不带 `--test`）默认发给责任人 + 抄送。

**调用示例（正式）**：
```json
{
  "receive_mails": ["zhangsan@tcl.com", "ry@incartech.cn", "sunming@incartech.cn", "linxiao.lan@tcl.com"],
  "subject": "Alcatel A03 GL项目FR开发&Bug日报-7/24",
  "template_params": ["<完整HTML内容>"]
}
```

#### Step 7: 汇报结果

向用户汇报：当天解决总数、当天解决 Block{标签} 数、当前剩余问题数、当前剩余 Block{标签} 数、邮件发送状态（成功/失败）。
