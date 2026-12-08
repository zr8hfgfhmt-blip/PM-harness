# Bug 跟催（DSH 原生）

使用 DSH 已授权的 Jira / Confluence 只读工具，不运行 Python 或 Shell，不发送通知。输入为 Jira 项目 Key、项目显示名、项目 Confluence 主页、抄送、可选 Block 维度。

维度未指定时从项目主页读取 SR4A/SR5 日期，按北京时间判断：SR4A 前使用 SR4A，SR4A 起至 SR5 前使用 TA。日期缺失、无法读取或已到 SR5 时报告缺少人工确认，不猜测。指定维度时使用指定值。

仅查当前项目，分页读取未完成 FR 和活跃缺陷。SR4A/TA 用附加 CEA Comment 匹配相应标记；SR5 还要求主 CEA Comment 为 Block。按责任人汇总待处理条目，保留单号、状态和截止日期，日期优先使用 Jira Deadline，未填按创建后 3 天。分别报告无匹配与数据不可用，仅生成跟催预览；不要声称已发送。
