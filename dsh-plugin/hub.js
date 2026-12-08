// 工作台 HTTP 路由 + 定时调度 + Skill 执行
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { randomBytes } from 'node:crypto';
import { nativeSkills, validateInputs } from './native-skills.js';
import { fileURLToPath } from 'node:url';
import { whenHostService } from './host-lifecycle.js';
import { createStore, MCP_TEMPLATE } from './store.js';

const UI_ROUTE = '/dsh-pm/';
const SCAN_INTERVAL_MS = 30_000;

export function installHub(ctx, getService, options = {}) {
  const dataDir = options.dataDir || path.join(
    process.env.DSH_HOME || path.join(process.env.HOME || process.env.USERPROFILE || '.', '.dsh'),
    'dsh-project-manager');
  const store = createStore(dataDir);
  const csrf = randomBytes(24).toString('hex');

  async function runProjectScheduled(projectId) {
    const project = store.listProjects().find(p => p.id === projectId);
    if (!project?.enabled) return;
    const configured = store.getParams(projectId);
    for (const skill of nativeSkills.filter(item => Object.hasOwn(configured, item.id))) {
      const run = await store.appendRun({ projectId, skillId: skill.id, projectName: project.name,
        skillName: skill.label, triggerType: 'scheduled', startedAt: new Date().toISOString() });
      let result;
      try {
        result = await options.executeSkill(skill, validateInputs(skill, configured[skill.id]), project.name);
      } catch (error) {
        result = { status: 'fail', summary: error.message };
      }
      await store.finishRun(run.id, result.status, result.summary);
    }
  }

  // ---------- 定时调度（每日 HH:MM） ----------
  const firedToday = new Set();
  setInterval(() => {
    const now = new Date(Date.now() + 8 * 3600_000).toISOString();
    const hhmm = now.slice(11, 16);
    const dayKey = now.slice(0, 10);
    for (const project of store.listProjects()) {
      if (!project.enabled || !project.scheduleTime) continue;
      if (project.scheduleTime !== hhmm) continue;
      const key = `${dayKey}:${project.id}`;
      if (firedToday.has(key)) continue;
      firedToday.add(key);
      void runProjectScheduled(project.id).catch(error => console.warn('[dsh-project-manager] scheduled run failed:', error?.message));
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
    if (route === 'api/session') return send(res, 200, { ok: true, csrf, mcpTemplate: MCP_TEMPLATE });
    if (route === 'api/bootstrap') {
      return send(res, 200, {
        ok: true, csrf,
        projects: store.listProjects(),
        skills: nativeSkills,
        mcp: store.getMcp(),
        mcpTemplate: MCP_TEMPLATE
      });
    }
    if (!['api/projects', 'api/params', 'api/mcp', 'api/run', 'api/runs'].includes(route)) {
      return send(res, 404, { ok: false, error: '未知操作。' });
    }
    if (req.headers['x-dsh-pm-csrf'] !== csrf) return send(res, 403, { ok: false, error: '页面已过期，请刷新。' });
    try {
      const body = await readBody(req);
      if (route === 'api/mcp') {
        if (req.method === 'GET') return send(res, 200, { ok: true, mcp: store.getMcp() });
        if (req.method === 'POST') return send(res, 200, { ok: true, mcp: await store.setMcp(body.mcpJson ?? body) });
      }
      if (route === 'api/projects') {
        if (req.method === 'POST') return send(res, 200, { ok: true, project: await store.createProject(body) });
        if (req.method === 'PUT') return send(res, 200, { ok: true, project: await store.updateProject(body.id, body) });
        if (req.method === 'DELETE') { await store.deleteProject(body.id); return send(res, 200, { ok: true }); }
      }
      if (route === 'api/params' && req.method === 'GET') {
        const projectId = new URL(req.url, 'http://x').searchParams.get('projectId');
        return send(res, 200, { ok: true, params: store.getParams(projectId) });
      }
      if (route === 'api/params' && req.method === 'POST') {
        const skill = nativeSkills.find(item => item.id === body.skillId);
        if (!skill) return send(res, 404, { ok: false, error: 'Skill 不存在。' });
        await store.setParams(body.projectId, skill.id, validateInputs(skill, body.params));
        return send(res, 200, { ok: true });
      }
      if (route === 'api/run' && req.method === 'GET') {
        const run = await store.getRun(new URL(req.url, 'http://x').searchParams.get('id'));
        if (!run) return send(res, 404, { ok: false, error: '记录不存在。' });
        return send(res, 200, { ok: true, run });
      }

      if (route === 'api/runs' && req.method === 'GET') {
        return send(res, 200, { ok: true, runs: await store.listRuns({ projectId: new URL(req.url, 'http://x').searchParams.get('projectId') || undefined }) });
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
    if (pathname.startsWith('/ppm/api/dsh-pm')) pathname = pathname.slice('/ppm/api/dsh-pm'.length);
    else if (pathname.startsWith('/ppm/dsh-pm')) pathname = pathname.slice('/ppm/dsh-pm'.length);
    else if (pathname.startsWith(UI_ROUTE)) pathname = pathname.slice(UI_ROUTE.length);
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
    // 每条 API 同时注册在 /dsh-pm 与 /ppm/dsh-pm 前缀下：
    // 后者是 DSH WebServer 已知的 /ppm/* 同源路由前缀（ppm-harness 同款），避开沙箱 Ingress。
    owner.effect(() => server.register({ kind: 'prefix', path: '/dsh-pm', handler }), 'dsh-pm:routes');
    owner.effect(() => server.register({ kind: 'prefix', path: UI_ROUTE, handler }), 'dsh-pm:routes-slash');
    owner.effect(() => server.register({ kind: 'prefix', path: '/ppm/dsh-pm', handler }), 'dsh-pm:routes-ppm');
    owner.effect(() => server.register({ kind: 'prefix', path: '/ppm/api/dsh-pm', handler }), 'dsh-pm:routes-ppm-api');
  });

  void store.ready().catch(error => console.warn('[dsh-project-manager] store init failed:', error?.message));
  return { store };
}
