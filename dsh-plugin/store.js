// 数据存储：projects / skills / params / runs，落盘在 ~/.dsh/dsh-project-manager/
import path from 'node:path';
import { randomUUID } from 'node:crypto';
import { ensurePrivateDirectory, readPrivateJson, writePrivateJson } from './private-state.js';

export const MCP_TEMPLATE = {
  mcpServers: {
    'mcp-jira': {
      url: 'https://chat-ape-mcp-server.tclking.com/jira/mcp',
      disabled: false,
      headers: { 'X-JIRA-URL': 'https://jira.tcl.com', 'X-JIRA-TOKEN': '' }
    },
    'mcp-confluence': {
      url: 'https://chat-ape-mcp-server.tclking.com/confluence/mcp',
      disabled: false,
      headers: { 'X-Confluence-URL': 'https://confluence.tclking.com', 'X-Confluence-TOKEN': '' }
    },
    'mcp-t-link': { url: 'https://chat-ape-mcp-server.tclking.com/t-link/mcp', disabled: false },
    'mcp-t-email': {
      url: 'https://chat-ape-mcp-server.tclking.com/exchange/mcp',
      disabled: false,
      headers: { 'X-EWS-TOKEN-ID': 'eb_UBbLW8OrsvvpuqwAtODL7Ier' }
    },
    'project-pm': { url: 'http://10.74.193.60:8091/project-manager-api/mcp', type: 'sse', disabled: false },
    knowledgebase: { type: 'http', url: 'https://chat-ape-mcp-server.tclking.com/knowledgebase/mcp' },
    't-doc': {
      type: 'http',
      url: 'https://chat-ape-mcp-server.tclking.com/t-doc/mcp',
      headers: { 'X-TDOC-ACCESS-TOKEN': '' }
    },
    disabledMcpServers: []
  }
};

export function createStore(dataDir) {
  const file = name => path.join(dataDir, name);
  const cache = { projects: [], params: {}, mcp: null };
  let loaded = false;

  async function load() {
    if (loaded) return;
    await ensurePrivateDirectory(dataDir);
    await ensurePrivateDirectory(path.join(dataDir, 'runs'));
    cache.projects = await readPrivateJson(file('projects.json'), { missing: [] });
    cache.params = await readPrivateJson(file('params.json'), { missing: {} });
    cache.mcp = await readPrivateJson(file('mcp.json'), { missing: null }) ?? MCP_TEMPLATE;
    loaded = true;
  }

  const persist = {
    projects: () => writePrivateJson(file('projects.json'), cache.projects),
    params: () => writePrivateJson(file('params.json'), cache.params),
    mcp: () => writePrivateJson(file('mcp.json'), cache.mcp)
  };

  return {
    async ready() { await load(); },

    listProjects() { return cache.projects; },
    async createProject(input) {
      await load();
      const name = String(input.name || '').trim();
      if (!name) throw new Error('项目名不能为空。');
      if (cache.projects.some(p => p.name === name)) throw new Error('项目名已存在。');
      const scheduleTime = String(input.scheduleTime || '');
      if (scheduleTime && !/^([01]?\d|2[0-3]):[0-5]\d$/.test(scheduleTime)) {
        throw new Error('定时时间格式应为 HH:MM。');
      }
      const project = {
        id: randomUUID(),
        name,
        description: String(input.description || ''),
        scheduleTime,
        enabled: input.enabled !== false,
        createdAt: new Date().toISOString()
      };
      cache.projects.push(project);
      await persist.projects();
      return project;
    },
    async updateProject(id, input) {
      await load();
      const project = cache.projects.find(p => p.id === id);
      if (!project) throw new Error('项目不存在。');
      const name = String(input.name || '').trim();
      if (!name) throw new Error('项目名不能为空。');
      if (cache.projects.some(p => p.id !== id && p.name === name)) throw new Error('项目名已存在。');
      const scheduleTime = String(input.scheduleTime || '');
      if (scheduleTime && !/^([01]?\d|2[0-3]):[0-5]\d$/.test(scheduleTime)) {
        throw new Error('定时时间格式应为 HH:MM。');
      }
      Object.assign(project, {
        name, description: String(input.description || ''),
        scheduleTime,
        enabled: input.enabled !== false
      });
      await persist.projects();
      return project;
    },
    async deleteProject(id) {
      await load();
      cache.projects = cache.projects.filter(p => p.id !== id);
      delete cache.params[id];
      await Promise.all([persist.projects(), persist.params()]);
    },

    getParams(projectId) { return cache.params[projectId] || {}; },

    getMcp() { return cache.mcp ?? MCP_TEMPLATE; },
    async setMcp(mcpJson) {
      await load();
      let value;
      try { value = typeof mcpJson === 'string' ? JSON.parse(mcpJson) : mcpJson; }
      catch { throw new Error('MCP 配置不是合法 JSON。'); }
      if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('MCP 配置应为对象。');
      cache.mcp = value;
      await persist.mcp();
      return cache.mcp;
    },
    async setParams(projectId, skillId, params) {
      await load();
      if (!cache.projects.some(p => p.id === projectId)) throw new Error('项目不存在。');
      if (!['skill-daily-report', 'skill-bug-follow-up'].includes(skillId)) throw new Error('技能不存在。');
      if (!cache.params[projectId]) cache.params[projectId] = {};
      cache.params[projectId][skillId] = params || {};
      await persist.params();
    },

    // ---------- 运行记录 ----------
    async appendRun(entry) {
      const dir = await ensurePrivateDirectory(path.join(dataDir, 'runs'));
      const id = `${Date.now().toString(36)}-${randomUUID().slice(0, 8)}`;
      const run = { id, ...entry, status: 'running', output: '' };
      await writePrivateJson(path.join(dir, `${id}.json`), run);
      return run;
    },
    async finishRun(id, status, output) {
      const filename = path.join(dataDir, 'runs', `${id}.json`);
      const run = await readPrivateJson(filename, { missing: null });
      if (!run) return;
      run.status = status;
      run.output = String(output || '').slice(0, 512000);
      run.finishedAt = new Date().toISOString();
      await writePrivateJson(filename, run);
    },
    async listRuns({ projectId, limit = 100 } = {}) {
      const dir = path.join(dataDir, 'runs');
      await ensurePrivateDirectory(dir);
      const entries = await (await import('node:fs/promises')).readdir(dir);
      const runs = [];
      for (const name of entries.filter(n => n.endsWith('.json')).sort().reverse()) {
        const run = await readPrivateJson(path.join(dir, name), { missing: null });
        if (run && (!projectId || run.projectId === projectId)) runs.push(run);
        if (runs.length >= limit) break;
      }
      return runs;
    },
    async getRun(id) {
      if (typeof id !== 'string' || !/^[a-z0-9]+-[a-f0-9]{8}$/.test(id)) return null;
      return readPrivateJson(path.join(dataDir, 'runs', `${id}.json`), { missing: null });
    }
  };
}
