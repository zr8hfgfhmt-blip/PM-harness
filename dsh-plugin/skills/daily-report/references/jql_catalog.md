# JQL 全集与字段/状态映射

> 生成方式：`python fetch_jira.py --project <KEY> --phase <P> --date YYYY-MM-DD --emit-jql`
> 输出 `output/<date>/jql_<PHASE>.json`，可直接交给 `mcp-atlassian` 的 `jira_search` 执行。

## 1. 实测元数据（jira.tcl.com，2026-09-09）

**标签排除（FR/Defect）不走 JQL**：该 JIRA `labels ~` 返回 400；`labels = "DSI-Excepted(Continuous_maintenance)"`（真实存在的标签，QDH-2257）也返回 400；`labels NOT IN` 单独使用会漏掉全部无标签 issue（QDH FR 174/426）。因此排除过滤在 REST 拉取 issues 后由 `fetch_jira.keep_issues` 本地执行（子串包含、大小写不敏感），JQL 层保持原样。

| 项 | 值 |
|---|---|
| Main CEA Comment | `customfield_11539`（option，取值 `BLOCK`） |
| Additional CEA Comment | `customfield_11518`（string，取值如 `Block SR4A` / `Block TA`） |
| issue type | FR=`FR`(10524)、Defect=`Defect`(11105)、FC Checklist=`FC Checklist`(15800) |
| Block 分类字段 | `components`（config: `fields.category`，可改） |
| DSI 接口 | `http://10.74.137.52:8000/get_project_dsi2/` → `DSI_Value` |

### 状态 ID（JQL 必须用 ID，中文状态名会静默匹配 0 条）

| 状态 | id | 状态 | id |
|---|---|---|---|
| Assigned | 10531 | Opened | 11767 |
| Defined | 11781 | Resolve | 11768 |
| In Work | 11782 | Verified_SW | 11769 |
| Delivered | 11770 | Verified | 11771 |
| 已关闭 | 10535 | SE ASSESS | 21203 |
| Rejected | 10103 | Deleted | 11772 |
| Postponed | 10528 | Not Start | 13000 |
| Pass | 12725 | Fail | 11908 |
| NA(不适用) | 16111 | VAL PASS | 18916 |
| VAL BLOCK | 18918 | VAL NA | 18919 |

## 2. JQL 模板

```
# FR 总数 YYY
project = {KEY} AND issuetype = FR AND status NOT IN (11772, 10528, 10103)

# 未开发 KKK
{fr_total} AND status IN (10531, 11781, 11782)

# 当日开发完成 LLL
{fr_total} AND status CHANGED FROM (10531, 11781, 11782) TO 11769 DURING ("{date} 00:00", "{date} 23:59")

# 已验证（SR4A 门禁2 分子）
{fr_total} AND status IN (11771, 10535)

# 当日验证完成
{fr_total} AND status CHANGED FROM (10531, 11781, 11782, 11769, 11770) TO (11771, 10535)
  DURING ("{date} 00:00", "{date} 23:59")

# FC Checklist 总数 DDD
project = {KEY} AND issuetype = "FC Checklist" AND status NOT IN (11772, 16111, 18919)

# SW 未完成 / 当日完成
{ck_total} AND status IN (13000, 11908)
{ck_total} AND status CHANGED FROM 13000 TO 12725 DURING (...)

# VAL 未完成 / 当日完成
{ck_total} AND status IN (13000, 11908, 12725, 18918)
{ck_total} AND status CHANGED FROM 12725 TO 18916 DURING (...)

# 未解 Defect 总数（HL 风险段用）
project = {KEY} AND issuetype = Defect AND status IN (10531, 11767, 11768)

# 活跃 Block（FC 门禁4）
project = {KEY} AND issuetype = Defect AND cf[11539] = BLOCK AND status IN (10531, 11767, 11768)

# 未解 Block SR4A
project = {KEY} AND cf[11539] = BLOCK AND status IN (10531, 11767, 11768)
  AND (cf[11518] ~ HOMO OR cf[11518] ~ SR4A)

# 未解 Block SR5
project = {KEY} AND cf[11539] = BLOCK AND status IN (10531, 11767, 11768)
  AND (cf[11518] ~ TA OR cf[11518] ~ SR5)

# 当日 Block 解决数候选集（最终数量必须逐单读 changelog 精算）
{block_base} AND updated >= "{date} 00:00"

# changelog 命中规则
同一 issue 当天存在 status 变更，from id ∈ (10531,11767,11768)，
to id ∈ (11769,11770,11771,10535)，则计 1 个；同一 issue 多次命中仍只计 1。
只发生 components/CEA/其它字段更新，或此前已到 Verified、今天仅再次编辑，不计为今天解决。
```

## 3. 排查清单

- 计数异常为 0：先确认用的是状态 **ID** 而不是中文名。
- `cf[11539] = BLOCK` 用等号（option 字段，`~` 会 400）。
- `cf[11518]` 是 string，用 `~`（区分大小写？实测值形如 `Block SR4A`，JQL `~` 不区分大小写）。
- 某项目查不到 CEA 值：用 `probe_jira.py --jql 'project = X AND issuetype = Defect'` 抽样确认字段是否填写。
- DSI 查不到：接口只覆盖 53 个在研项目，老项目无数据 → 日报中显示 `N/A`。
