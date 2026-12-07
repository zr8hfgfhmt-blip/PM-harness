// DSH 客户端入口：注册侧栏工作台 + 右下角悬浮球（参照 ppm-harness 的 betterSidebar 约定）
window.__ModuleLoader__.load({
  id: '@company/dsh-project-manager',
  factory(require) {
    const React = require('react');
    const h = React.createElement;
    const TAB_TYPE = 'dsh-pm-workspace';
    let dockService;

    function Workspace({ tab, scope }) {
      return h('div', {
        style: { position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', background: '#f5f7fb' }
      },
        h('div', {
          style: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '6px 12px', borderBottom: '1px solid #e5e9f2', background: '#fff', fontSize: 13 }
        },
          h('strong', null, 'DSH 项目管理'),
          h('button', {
            type: 'button', title: '关闭',
            style: { border: 0, background: 'transparent', cursor: 'pointer', fontSize: 18 },
            onClick: () => dockService?.closeTab?.(tab.id, scope)
          }, '×')
        ),
        h('iframe', {
          src: '/dsh-pm/',
          title: 'DSH 项目管理工作台',
          style: { flex: 1, width: '100%', border: 0, background: '#f5f7fb' }
        })
      );
    }

    function installDock(dockCtx) {
      const service = typeof dockCtx.get === 'function' ? dockCtx.get('betterSidebar') : dockCtx.betterSidebar;
      if (!service?.registerTab || !service?.openTab || !service?.closeTab) return;
      dockCtx.effect(() => {
        dockService = service;
        const dispose = service.registerTab({
          id: TAB_TYPE,
          title: () => 'DSH 项目管理',
          icon: size => h('span', { style: { fontSize: size }, 'aria-hidden': 'true' }, '▦'),
          order: 31,
          single: true,
          component: Workspace,
          createTab(state) {
            const containsPane = node => Boolean(node && (node.id === state.activePane || node.children?.some(containsPane)));
            const inBottom = containsPane(state.bottomSplits);
            return {
              tab: { id: TAB_TYPE, type: TAB_TYPE, title: 'DSH 项目管理' },
              patch: inBottom ? { bottomOpen: true } : {
                panelOpen: true,
                width: Math.min(state.width || 520, 720, Math.max(360, Math.round((typeof window !== 'undefined' ? window.innerWidth : 1280) * 0.45)))
              }
            };
          }
        });
        return () => { dispose?.(); if (dockService === service) dockService = undefined; };
      });
    }

    if (typeof ctx.inject === 'function') ctx.inject(['betterSidebar'], installDock);
    else installDock(ctx);

    function Launcher() {
      const open = () => {
        const service = dockService;
        if (!service) return;
        if (service.isTabEnabled?.(TAB_TYPE) === false) return;
        try { service.openTab({ type: TAB_TYPE }); } catch { /* 侧栏未就绪时静默 */ }
      };
      return h('button', {
        type: 'button', title: '打开 DSH 项目管理', 'aria-label': '打开 DSH 项目管理',
        style: { position: 'fixed', right: 24, bottom: 132, zIndex: 9999, width: 44, height: 44, borderRadius: '50%', border: 0, background: '#2563eb', color: '#fff', fontSize: 20, cursor: 'pointer', boxShadow: '0 4px 14px rgba(37,99,235,.35)' },
        onClick: open
      }, '▦');
    }

    if (typeof ctx.effect === 'function' && ctx.slots?.register) {
      ctx.effect(() => ctx.slots.register(
        { name: 'shell.overlay', id: 'dsh-pm-launcher', order: 21 }, Launcher));
    }
  }
});
