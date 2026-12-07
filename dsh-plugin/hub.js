// 工作台 HTTP 路由 + 定时调度 + Skill 执行
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { randomBytes } from 'node:crypto';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { whenHostService } from './host-lifecycle.js';
import { createStore, MCP_TEMPLATE } from './store.js';

const UI_ROUTE = '/dsh-pm/';
const SCAN_INTERVAL_MS = 30_000;
const RUN_TIMEOUT_MS = 3_600_000;

export function installHub(ctx, getService, options = {}) {
  const pluginDir = path.dirname(fileURLToPath(import.meta.url));
  const dataDir = options.dataDir || path.join(
    process.env.DSH_HOME || path.join(process.env.HOME || process.env.USERPROFILE || '.', '.dsh'),
    'dsh-project-manager');
  const store = createStore(dataDir);
  const csrf = randomBytes(24).toString('hex');

  // ---------- 执行 ----------
  function renderCommand(command, params, project) {
    const values = { project: project?.name ?? '', cwd: pluginDir, ...(params || {}) };
    let out = command;
    for (const [k, v] of Object.entries(values)) out = out.replaceAll(`{{${k}}}`, String(v));
    return out;
  }

  async function runSkill(projectId, skillId, triggerType) {
    const project = store.listProjects().find(p => p.id === projectId);
    const skill = store.listSkills().find(s => s.id === skillId);
    if (!project || !skill) return null;
    const params = store.getParams(projectId)[skillId] || {};
    const command = renderCommand(skill.command, params, project);
    const run = await store.appendRun({
      projectId, skillId,
      projectName: project.name, skillName: skill.name,
      triggerType, command,
      startedAt: new Date().toISOString()
    });
    void (async () => {
      const started = Date.now();
      try {
        const output = await new Promise((resolve, reject) => {
          const child = spawn(command, { shell: true, cwd: pluginDir, env: process.env });
          let text = '';
          child.stdout.on('data', d => { text += d; });
          child.stderr.on('data', d => { text += d; });
          const timer = setTimeout(() => child.kill('SIGKILL'), RUN_TIMEOUT_MS);
          child.on('error', reject);
          child.on('close', code => { clearTimeout(timer); resolve({ code, text }); });
        });
        const header = `[${new Date().toISOString()}] $ ${command}`;
        const body = output.text.trim() || '(no output)';
        const elapsed = ((Date.now() - started) / 1000).toFixed(1);
        await store.finishRun(run.id, output.code === 0 ? 'success' : 'fail',
          `${header}\n\n${body}\n\n[exit=${output.code} 耗时 ${elapsed}s]`);
      } catch (error) {
        await store.finishRun(run.id, 'fail', `[${run.command}] 执行异常：${error?.message ?? error}`);
      }
    })();
    return run;
  }

  async function runProjectScheduled(projectId) {
    const project = store.listProjects().find(p => p.id === projectId);
    if (!project || !project.enabled) return;
    const linked = Object.keys(store.getParams(projectId));
    const skillIds = linked.length
      ? linked
      : store.listSkills().map(s => s.id);
    for (const skillId of skillIds) await runSkill(projectId, skillId, 'scheduled');
  }

  // ---------- 定时调度（每日 HH:MM） ----------
  const firedToday = new Set();
  setInterval(() => {
    const now = new Date();
    const hhmm = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
    const dayKey = now.toISOString().slice(0, 10);
    for (const project of store.listProjects()) {
      if (!project.enabled || !project.scheduleTime) continue;
      if (project.scheduleTime !== hhmm) continue;
      const key = `${dayKey}:${project.id}`;
      if (firedToday.has(key)) continue;
      firedToday.add(key);
      void runProjectScheduled(project.id);
    }
    if (firedToday.size > 500) firedToday.clear();
  }, SCAN_INTERVAL_MS).unref();

  // ---------- HTTP ----------
  function send(res, status, value, type = 'application/json; charset=utf-8') {
    res.writeHead(status, {
      'content-type': type, 'cache-control': 'no-store',
      'x-content-type-options': 'nosniff', 'referrer-policy': 'no-referrer'
    });
    res.end(type.startsWith('application/json') ? JSON.stringify(value) : value);
  }

  async function readBody(req, limit = 2_000_000) {
    const chunks = [];
    let size = 0;
    for await (const item of req) {
      size += item.length;
      if (size > limit) throw new Error('请求体过大。');
      chunks.push(item);
    }
    return JSON.parse(Buffer.concat(chunks).toString('utf8') || '{}');
  }

  async function handleApi(req, res, route) {
    if (route === 'api/standalone') {
      // 把 UI 的 HTML/CSS/JS 内联成单页，供 DSH 侧栏 iframe 以 srcDoc 渲染，
      // 避免 iframe 导航 /dsh-pm/ 触发沙箱 Ingress 的端口路由校验。
      try {
        const base = path.join(path.dirname(fileURLToPath(import.meta.url)), 'ui');
        const [html, css, js] = await Promise.all([
          readFile(path.join(base, 'page.html'), 'utf8'),
          readFile(path.join(base, 'page.css'), 'utf8'),
          readFile(path.join(base, 'page.js'), 'utf8')
        ]);
        const inlined = html
          .replace(/<link rel="stylesheet" href="\/dsh-pm\/page\.css">/, `<style>${css}</style>`)
          .replace(/<script src="\/dsh-pm\/page\.js"><\/script>/, `<script>${js}</script>`);
        return send(res, 200, { ok: true, html: inlined });
      } catch (error) {
        return send(res, 503, { ok: false, error: `页面资源未完整安装：${error.message}` });
      }
    }
    if (route === 'api/session') return send(res, 200, { ok: true, csrf, mcpTemplate: MCP_TEMPLATE });
    if (route === 'api/bootstrap') {
      return send(res, 200, {
        ok: true, csrf,
        projects: store.listProjects(),
        skills: store.listSkills(),
        mcpTemplate: MCP_TEMPLATE
      });
    }
    if (!['api/projects', 'api/skills', 'api/params', 'api/run', 'api/runs', 'api/run'].includes(route)) {
      return send(res, 404, { ok: false, error: '未知操作。' });
    }
    if (req.headers['x-dsh-pm-csrf'] !== csrf) return send(res, 403, { ok: false, error: '页面已过期，请刷新。' });
    try {
      const body = await readBody(req);
      if (route === 'api/projects') {
        if (req.method === 'POST') return send(res, 200, { ok: true, project: await store.createProject(body) });
        if (req.method === 'PUT') return send(res, 200, { ok: true, project: await store.updateProject(body.id, body) });
        if (req.method === 'DELETE') { await store.deleteProject(body.id); return send(res, 200, { ok: true }); }
      }
      if (route === 'api/skills') {
        if (req.method === 'POST') return send(res, 200, { ok: true, skill: await store.createSkill(body) });
        if (req.method === 'PUT') return send(res, 200, { ok: true, skill: await store.updateSkill(body.id, body) });
        if (req.method === 'DELETE') { await store.deleteSkill(body.id); return send(res, 200, { ok: true }); }
      }
      if (route === 'api/params' && req.method === 'GET') {
        const projectId = new URL(req.url, 'http://x').searchParams.get('projectId');
        return send(res, 200, { ok: true, params: store.getParams(projectId) });
      }
      if (route === 'api/params' && req.method === 'POST') {
        await store.setParams(body.projectId, body.skillId, body.params);
        return send(res, 200, { ok: true });
      }
      if (route === 'api/run' && req.method === 'POST') {
        const run = await runSkill(body.projectId, body.skillId, 'manual');
        if (!run) return send(res, 404, { ok: false, error: '项目或技能不存在。' });
        return send(res, 200, { ok: true, run });
      }
      if (route === 'api/runs' && req.method === 'GET') {
        return send(res, 200, { ok: true, runs: await store.listRuns({ projectId: new URL(req.url, 'http://x').searchParams.get('projectId') || undefined }) });
      }
      if (route === 'api/run' && req.method === 'GET') {
        const run = await store.getRun(new URL(req.url, 'http://x').searchParams.get('id'));
        if (!run) return send(res, 404, { ok: false, error: '记录不存在。' });
        return send(res, 200, { ok: true, run });
      }
      return send(res, 405, { ok: false, error: '不支持的请求方法。' });
    } catch (error) {
      return send(res, 400, { ok: false, error: error?.message ?? '请求失败。' });
    }
  }

  const assets = new Map([['', 'page.html'], ['/', 'page.html'], ['page.js', 'page.js'], ['page.css', 'page.css']]);
  const handler = async (req, res) => {
    const url = new URL(req.url, 'http://localhost');
    // DSH 宿主可能传入完整路径，也可能已剥掉 prefix；两种都兼容
    let pathname = url.pathname;
    if (pathname.startsWith(UI_ROUTE)) pathname = pathname.slice(UI_ROUTE.length);
    else if (pathname.startsWith('/dsh-pm')) pathname = pathname.slice('/dsh-pm'.length);
    const route = pathname.replace(/^\//, '') || '';
    if (route.startsWith('api/')) return handleApi(req, res, route);
    if (req.method === 'GET' && assets.has(route)) {
      const file = assets.get(route);
      const type = route.endsWith('.js') ? 'text/javascript'
        : route.endsWith('.css') ? 'text/css' : 'text/html';
      try {
        const base = path.join(path.dirname(fileURLToPath(import.meta.url)), 'ui');
        return send(res, 200, await readFile(path.join(base, file)), `${type}; charset=utf-8`);
      } catch {
        return send(res, 503, { ok: false, error: '页面资源没有完整安装。' });
      }
    }
    return send(res, 404, { ok: false, error: '未知路径。' });
  };

  whenHostService(ctx, 'webServer', getService, (owner, server) => {
    if (!server.register) return;
    // 同时注册带/不带尾斜杠：不同 DSH 宿主版本的 prefix 匹配行为不同
    owner.effect(() => server.register({ kind: 'prefix', path: '/dsh-pm', handler }), 'dsh-pm:routes');
    owner.effect(() => server.register({ kind: 'prefix', path: UI_ROUTE, handler }), 'dsh-pm:routes-slash');
  });

  void store.ready().catch(error => console.warn('[dsh-project-manager] store init failed:', error?.message));
  return { store, runSkill };
}
