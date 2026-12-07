// DSH 客户端入口：在 DeepSeek Harness 内注册侧栏工作台 Tab + 右下角悬浮球
// 严格对齐 ppm-harness 的 ModuleLoader / slots.inject / betterSidebar 约定
window.__ModuleLoader__.load({
  id: '@company/dsh-project-manager',
  factory(require) {
    const React = require('react');
    const h = React.createElement;
    const { useState, useEffect } = React;
    const TAB_TYPE = 'dsh-pm-workspace';
    let dockService;
    let t = key => ({ title: 'DSH 项目管理', open: '打开 DSH 项目管理', close: '关闭' })[key] || key;

    function Workspace({ tab, scope }) {
      const [doc, setDoc] = useState('');
      const [error, setError] = useState('');
      useEffect(() => {
        let alive = true;
        fetch('/dsh-pm/api/standalone', { headers: { accept: 'application/json' } })
          .then(r => r.json())
          .then(data => { if (alive) data.ok ? setDoc(data.html) : setError(data.error || '工作台资源加载失败。'); })
          .catch(err => { if (alive) setError(err?.message || '工作台资源加载失败。'); });
        return () => { alive = false; };
      }, []);
      return h('div', {
        style: { position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', background: '#f5f7fb' }
      },
        h('div', {
          style: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '6px 12px', borderBottom: '1px solid #e5e9f2', background: '#fff', fontSize: 13 }
        },
          h('strong', null, t('title')),
          h('button', {
            type: 'button', title: t('close'),
            style: { border: 0, background: 'transparent', cursor: 'pointer', fontSize: 18 },
            onClick: () => dockService?.closeTab?.(tab.id, scope)
          }, '×')
        ),
        error ? h('div', { style: { padding: 20, color: '#dc2626' } }, error) :
          h('iframe', {
            srcDoc: doc,
            title: t('title'),
            style: { flex: 1, width: '100%', border: 0, background: '#f5f7fb' }
          })
      );
    }

    function apply(ctx) {
      // locale（ppm 同款：注册词条 + 绑定 t）
      try {
        ctx.locale?.register?.('dsh-pm', {
          'zh-CN': { title: 'DSH 项目管理', open: '打开 DSH 项目管理', close: '关闭' },
          en: { title: 'DSH Project Manager', open: 'Open DSH Project Manager', close: 'Close' }
        });
        if (typeof ctx.locale?.bind === 'function') {
          const bound = ctx.locale.bind('dsh-pm');
          if (typeof bound === 'function') t = bound;
        }
      } catch { /* locale 不可用时用内置中文词条 */ }

      // 侧栏 Tab（宿主可能延迟提供 betterSidebar 服务）
      function installDock(dockCtx) {
        const service = typeof dockCtx.get === 'function' ? dockCtx.get('betterSidebar') : dockCtx.betterSidebar;
        if (!service?.registerTab || !service?.openTab || !service?.closeTab) return;
        dockCtx.effect(() => {
          dockService = service;
          const dispose = service.registerTab({
            id: TAB_TYPE,
            title: () => t('title'),
            icon: size => h('span', { style: { fontSize: size }, 'aria-hidden': 'true' }, '▦'),
            order: 31,
            single: true,
            component: Workspace,
            createTab(state) {
              const containsPane = node => Boolean(node && (node.id === state.activePane || node.children?.some(containsPane)));
              const inBottom = containsPane(state.bottomSplits);
              return {
                tab: { id: TAB_TYPE, type: TAB_TYPE, title: t('title') },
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

      // 右下角悬浮球：必须经 slots.inject('shell.overlay', ...) 注册
      function Launcher() {
        const open = () => {
          const service = dockService;
          if (!service) return;
          if (service.isTabEnabled?.(TAB_TYPE) === false) return;
          try { service.openTab({ type: TAB_TYPE }); } catch { /* 停靠服务未就绪时静默 */ }
        };
        return h('button', {
          type: 'button', title: t('open'), 'aria-label': t('open'),
          style: { position: 'fixed', right: 24, bottom: 132, zIndex: 9999, width: 44, height: 44, borderRadius: '50%', border: 0, background: '#2563eb', color: '#fff', fontSize: 20, cursor: 'pointer', boxShadow: '0 4px 14px rgba(37,99,235,.35)' },
          onClick: open
        }, '▦');
      }
      ctx.effect(() => ctx.slots.inject('shell.overlay', () =>
        ctx.slots.register({ name: 'shell.overlay', id: 'dsh-pm-launcher', order: 21 }, Launcher)));
    }

    return { inject: ['slots', 'locale'], apply };
  }
});
