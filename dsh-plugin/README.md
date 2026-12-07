# DSH Project Manager 插件

参照 ppm-harness 的 DSH 插件规范开发的轻量插件：项目工作台 + 项目级 MCP 配置 + 每日定时触发 + Skill 参数统一配置 + 运行记录。

## 功能
1. **项目管理**：创建/编辑项目，内置 MCP 模板预填（mcp-jira / mcp-confluence / mcp-t-link / mcp-t-email / project-pm / knowledgebase / t-doc），可为每个项目改写 token
2. **定时触发**：每个项目可设每日 HH:MM 自动触发（服务端 30s 扫描，页面关闭也执行），可整体启停
3. **技能与参数**：技能=一条 shell 命令，支持 `{{project}}` 和 `{{参数名}}` 占位符；每个项目可为每个技能统一配置参数 JSON
4. **运行记录**：手动/定时运行均落盘 `~/.dsh/dsh-project-manager/runs/`，工作台查看成功/失败徽标与完整日志

## 文件结构
```
package.json        插件清单（dsh.bundle.patch 声明注入）
cordis.patch.yml    向 DSH 宿主注入插件
index.js            入口：export const inject + apply(ctx)
hub.js              工作台路由(server.register prefix) + setInterval 调度 + 子进程执行
store.js            数据存储(~/.dsh/dsh-project-manager/*.json, 原子写) + MCP 模板
host-lifecycle.js   等待宿主 webServer 服务就绪
private-state.js    原子 JSON 读写
ui/                 工作台页面（原生 DOM，无构建步骤）
```

## 工作台入口
插件激活后浏览器打开（DSH 宿主同源）：`/dsh-pm/`

## API
- `GET  /dsh-pm/api/bootstrap`  项目+技能+MCP模板
- `POST/PUT/DELETE /dsh-pm/api/projects`
- `POST/PUT/DELETE /dsh-pm/api/skills`
- `GET/POST /dsh-pm/api/params`（项目×技能参数）
- `POST /dsh-pm/api/run`、`GET /dsh-pm/api/runs`、`GET /dsh-pm/api/run?id=`
- 写操作需带 `x-dsh-pm-csrf` 头（`api/session` 获取）

## 部署到 TWork 沙箱
1. 把整个 `dsh-plugin` 目录（或 `npm pack` 出的 `company-dsh-project-manager-0.1.0.tgz`）上传到沙箱
2. 在沙箱内按 DSH 宿主的插件安装方式装载（与 ppm-harness 相同通道）：
   - 若宿主从目录加载：把目录放入宿主插件目录，重启 DSH 服务
   - 若走 GitLab 托管：把目录推送到内网 GitLab 新仓库，在宿主插件配置中指向该仓库（`ref: main`）
3. 安装后在 DSH 会话中确认插件激活，浏览器访问 `/dsh-pm/` 进入工作台

## 验证
```bash
node --check index.js && node --check hub.js && node --check store.js   # 语法
npm pack --ignore-scripts                                               # 打包 tgz
```

## 版本
- 0.1.9（2026-12-07）：修复 .modal[hidden] 被 CSS display:flex 覆盖导致日志弹窗常显；未创建项目时禁用「技能/运行记录」页签。
- 0.1.8（2026-12-07）：沙箱真实响应确认 Ingress 因绝对路径把 api 段当端口；改为在 iframe 内以 window.parent.location.href 为基址拼 ./ppm/api/dsh-pm/ 相对 URL（ppm-harness 同款）。
- 0.1.7（2026-12-07）：api() 非 JSON 响应改为抛出含 HTTP 状态、请求 URL 与响应原文前 500 字的错误，便于在沙箱面板直接看到 Ingress/宿主返回内容。
- 0.1.6（2026-12-07）：沙箱实测发现 /ppm/dsh-pm/* 仍被 Ingress 拦（UI 渲染但 API 非 JSON），API 下沉到 /ppm/api/dsh-pm/*（宿主已放行的 /ppm/api/ 命名空间）。
- 0.1.5（2026-12-07）：侧栏 UI 全部内嵌进 client.js（srcDoc），零页面资源请求；API 改走 /ppm/dsh-pm/* 同源前缀（ppm-harness 同款），彻底绕开 OpenSandbox Ingress。
- 0.1.4（2026-12-07）：侧栏面板不再 iframe 导航 /dsh-pm/（沙箱 Ingress 报 invalid port ""），改由 /dsh-pm/api/standalone 返回内联 HTML/CSS/JS，以 srcDoc 渲染。
- 0.1.3（2026-12-07）：client.js 补齐 factory 返回 {inject:['slots','locale'],apply} 与 ctx.slots.inject('shell.overlay',...) 包裹，悬浮球按 DSH 宿主约定注册。
- 0.1.2（2026-12-07）：补齐 package.json 的 dsh.client 声明（platform web / immediately / inject ui-layout+locale），DSH 宿主据此加载 client.js，工作台才能出现在沙箱 DSH 界面侧栏与悬浮球。
- 0.1.1（2026-12-07）：修复 DSH prefix 路由匹配（同时注册 /dsh-pm 与 /dsh-pm/，兼容宿主剥不剥前缀），前端资源/API 改绝对路径；注册 betterSidebar 侧栏 Tab 与悬浮球。
- 0.1.0（2026-12-07）：首版。项目/MCP/定时/参数/运行记录全量落地。
