# 门禁口径速查（三日报）

## 通用定义

**DSI-Excepted 排除**：labels 含 `DSI-Excepted` 的 FR/Defect 不计入 FR 总数、未开发数、已验证数、未解 Block 数、未解问题总数及全部派生指标；当天完成/解决数的 changelog 候选集同样排除。Checklist 与 DSI 接口不受影响。实现为 REST 拉取后本地过滤（子串包含、大小写不敏感），因为该 JIRA `labels ~` 与带括号标签的 `labels =` 均返回 400，JQL 无法覆盖 `DSI-Excepted(Continuous_maintenance)` 等变体。

- `YYY` = FR 总数：`issuetype = FR AND status NOT IN (Deleted, Postponed, Rejected)` 且不含排除标签
- `KKK` = 未开发：`status IN (Assigned, Defined, In Work)`（**只认这三个**）
- `LLL` = 当日开发完成：当天 `status CHANGED FROM (Assigned, Defined, In Work) TO Verified_SW`
- `DDD` = FC Checklist 总数：`issuetype = "FC Checklist" AND status NOT IN (Deleted, NA(不适用), VAL NA)`
- Checkist SW 未完成 `III` = `Not Start + Fail`；VAL 未完成 `III` = `Not Start + Fail + Pass + VAL BLOCK`
- 当日 SW 完成 = `Not Start → Pass`；当日 VAL 完成 = `Pass → VAL PASS`

## FC 软件日报（FC-7 ≤ today ≤ FC）

| 门禁 | 目标 | 当前实际值 | Gap | 所需支持 | 当天进展 |
|---|---|---|---|---|---|
| 1 FR开发完成率 | ≧ 90% | `(YYY-KKK)/YYY` | KKK | 至少需开发 SSS 个 FR | LLL≥SSS：今日目标达成；否则未达成 + 明天需增加 (SSS-LLL+初始) |
| 2 Checklist SW | ≧ 95% | `(DDD-III)/DDD` | III | 至少需完成 checklist CC 条 | 同上（点检项） |
| 3 Checklist VAL | ≧ 95% | `(DDD-III)/DDD` | III | 至少需完成 checklist CC 条 | 同上（点检项） |
| 4 Block 问题 | 无功能性 Block | 存在 / 不存在 | 活跃 Block 数 | 数量>0：需尽快消解所有功能性 Block 问题 | 今日解决数 + 剩余数 |

- Block 细节行：按 `components` 分类，不列具体单号；英文组件名需映射为中文问题描述，相同中文类型合并，按数量降序/中文名称排序，并逐行输出：`1. 按键问题：5个<br>2. 网络/连接问题：3个`。禁止用分号连写，未识别组件统一归入「其他软件问题」。
- **达标分支必须短路每日计划文案**：当前实际值列只保留指标数字；所需支持列只显示「当前XXX已达标」（或该门禁指定的达标语言）；当天进展列只显示「当前XXX已达成FC软件要求」（绿粗）。禁止再输出「今天至少需完成0个」「今日目标达成，完成0个」等每日计划文案。
- 未达标时才计算并输出今日计划达成/未达成、实际完成数和明日滚动计划。

## SR4A 软件日报（FC < today ≤ SR4A）

| 门禁 | 目标 | 说明 |
|---|---|---|
| 1 FR开发完成率 | = 100% | 同 FC 门禁1 |
| 2 FR验证完成率 | = 100% | `已验证/YYY`，已验证 = `status IN (Verified, 已关闭)`；当日验证 = 从 (Assigned, Defined, In Work, Verified_SW, Delivered) 走到 (Verified, 已关闭) |
| 3 DSI | ≤ 544 | 取 `get_project_dsi2/` 的 `DSI_Value`；当日消减 = 前一天 DSI − 当天 DSI |
| 4 未解 Block SR4A | = 0 | `cf[11539] = BLOCK` + 状态 ∈ (Assigned, Opened, Resolve) + `cf[11518]` 含 HOMO 或 SR4A |

> `sr4a_gate_mode = "template"` 时改为 5 门禁：FR开发 / Checklist SW / Checklist VAL / DSI / Block SR4A（A03 实际发过的版本）。

## SR5 软件日报（SR4A < today ≤ SR5）

| 门禁 | 目标 | 说明 |
|---|---|---|
| 1 FR开发完成率 | = 100% | 同 SR4A |
| 2 DSI | ≤ 136 | 同 SR4A，目标 136 |
| 3 未解 Block SR5 | = 0 | `cf[11539] = BLOCK` + 状态 ∈ (Assigned, Opened, Resolve) + `cf[11518]` 含 TA 或 SR5 |

## 计划滚动（统一）

```
滚动值 = 昨日计划 − 昨日实际 + 初始计划   （昨日实际 < 昨日计划）
滚动值 = 初始计划                           （昨日实际 ≥ 昨日计划，或无昨日数据）
今日计划 = min(滚动值, 当前剩余量)
明日滚动值 = 今日计划 − 今日实际 + 初始计划
明日计划 = min(明日滚动值, 当前剩余量)

数量封顶口径：FR开发=未开发FR数；FR验证=未验证FR数；Checklist SW/VAL=各自未完成数（两套计划独立滚动）；Defect=当前未解Block数；DSI=`max(0, 当前DSI−节点目标)`。剩余量为0时计划为0。
```

## 着色

| 场景 | 样式 |
|---|---|
| 达成 / 已达标 | 绿色加粗 `#00B050` |
| 未达成 | 红色加粗 `#FF0000` |
| Gap = 0 | 绿色加粗 |
| Gap > 0 | 深红加粗 `#C0392B` |

## JSON历史（权威数据源）

正式记录路径：`data/<JIRA_KEY>/<YYYY-MM-DD>.json`。必须保存：

- `actual`：`fr_developed`、`fr_verified`、`checklist_sw_completed`、`checklist_val_completed`、`block_resolved`、`dsi`。
- `plan`：`fr_development`、`fr_verification`、`checklist_sw`、`checklist_val`、`block_resolution`、`dsi_reduction`。
- `snapshot`：FR总数/剩余、Checklist总数/剩余、Block剩余、DSI Gap。
- `source`、`phase`、`recorded_at`、`schema_version`。

`0` 表示实际为零，`null` 表示该相位不适用或未获取，二者不得混用。次日滚动只读取前一天/前两天 JSON。同日覆盖前自动备份至 `data/<KEY>/revisions/`，写入采用临时文件 + `os.replace` 原子提交。

历史保留期默认7天：每次 `--record` 提交后，以本次日报日期为基准保留 `[日报日期-6天, 日报日期]`；删除当前项目早于窗口的 `YYYY-MM-DD.json` 及 `revisions/YYYY-MM-DD_<timestamp>.json`。未来日期、非严格命名JSON、其它项目目录不删除。

## Excel镜像（可选）

`sync_excel=true` 时，JSON提交成功后同步 `History data.xlsx`。Excel只用于人工查看，不参与次日计算；文件占用或同步失败不能影响JSON历史。按项目+日期覆盖，并与JSON相同仅保留当前项目最近7天。

`History Data` sheet 共28列，完整镜像JSON：项目/阶段，6项actual，6项plan，8项snapshot，JIRA/DSI数据源、记录时间、Schema版本。首行蓝底白字，冻结A2并启用筛选；空表只保留表头，首条数据写第2行。
