line = "2026-12-07 [经验] DSH 插件（dsh-project-manager 0.1.1）在 TWork 沙箱部署成功：路由坑根因是 server.register({kind:'prefix',path:'/dsh-pm/'}) 带尾斜杠时宿主只精确匹配——首页200但 JS/CSS/API 全404；修复=同时注册 /dsh-pm 与 /dsh-pm/ 两条 prefix + handler 兼容宿主传完整路径或剥前缀路径 + 前端 HTML/script 与 fetch 全改绝对地址；本地可用模拟 ctx(effect/inject/get) 直接调 handler 验证各路径200再推代码。另 client.js 按 ppm-harness 的 window.__ModuleLoader__.load + betterSidebar.registerTab + slots.register('shell.overlay') 约定注册侧栏 Tab 与悬浮球，exports './client' 必须写进 package.json。'DSH process authentication is not ready' 来自宿主进程鉴权（非插件源码），用户选择暂不处理。\n"
with open(r"D:\雏鹰IDP计划\项目管理AI化\PM Harness\lesson learned.txt", "a", encoding="utf-8") as f:
    f.write(line)
print("appended")
