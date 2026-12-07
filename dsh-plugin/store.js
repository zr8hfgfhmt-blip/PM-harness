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

const DEFAULT_SKILLS = [
  {
    id: 'skill-daily-report',
    name: 'daily-report',
    description: '项目日报推送：按相位（FC/SR4A/SR5）拉取 JIRA 指标生成日报。参数：project(项目KEY)、phase(fc|sr4a|sr5)、source(rest|mcp|cache)、extra(如 --send --record)',
    command: 'python "{{cwd}}/skills/daily-report/scripts/daily_report.py" --project {{project}} --phase {{phase}} --source {{source}} {{extra}}'
  },
  {
    id: 'skill-bug-follow-up',
    name: 'bug-follow-up',
    description: 'AI Bug 跟催：按 Block 维度筛选缺陷并催办（Outlook/SMTP/notify 三通道）。参数：project(项目KEY)、mode(follow|daily)、extra(如 --test --dry-run)',
    command: 'python "{{cwd}}/skills/bug-follow-up/bug_email_sender.py" {{mode}} --project {{project}} {{extra}}'
  },
  {
    id: 'example-daily-report',
    name: 'example-daily-report',
    description: '示例技能：把 command 换成你实际要执行的命令，{{project}} 会被替换为项目名，{{key}} 替换为项目参数。',
    command: 'echo "run daily report for {{project}}"'
  }
];

export function createStore(dataDir) {
  const file = name => path.join(dataDir, name);
  let cache = { projects: [], skills: null, params: {} };
  let loaded = false;

  async function load() {
    if (loaded) return;
    await ensurePrivateDirectory(dataDir);
    await ensurePrivateDirectory(path.join(dataDir, 'runs'));
    cache.projects = await readPrivateJson(file('projects.json'), { missing: [] });
    cache.skills = await readPrivateJson(file('skills.json'), { missing: null }) ?? DEFAULT_SKILLS;
    cache.params = await readPrivateJson(file('params.json'), { missing: {} });
    loaded = true;
  }

  const persist = {
    projects: () => writePrivateJson(file('projects.json'), cache.projects),
    skills: () => writePrivateJson(file('skills.json'), cache.skills),
    params: () => writePrivateJson(file('params.json'), cache.params)
  };

  return {
    async ready() { await load(); },

    listProjects() { return cache.projects; },
    async createProject(input) {
      await load();
      const name = String(input.name || '').trim();
      if (!name) throw new Error('项目名不能为空。');
      if (cache.projects.some(p => p.name === name)) throw new Error('项目名已存在。');
      let mcpJson = input.mcpJson;
      if (!mcpJson || !String(mcpJson).trim()) mcpJson = JSON.stringify(MCP_TEMPLATE, null, 2);
      try { JSON.parse(mcpJson); } catch { throw new Error('MCP 配置不是合法 JSON。'); }
      const scheduleTime = String(input.scheduleTime || '');
      if (scheduleTime && !/^([01]?\d|2[0-3]):[0-5]\d$/.test(scheduleTime)) {
        throw new Error('定时时间格式应为 HH:MM。');
      }
      const project = {
        id: randomUUID(),
        name,
        description: String(input.description || ''),
        mcpJson,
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
      try { JSON.parse(input.mcpJson); } catch { throw new Error('MCP 配置不是合法 JSON。'); }
      const scheduleTime = String(input.scheduleTime || '');
      if (scheduleTime && !/^([01]?\d|2[0-3]):[0-5]\d$/.test(scheduleTime)) {
        throw new Error('定时时间格式应为 HH:MM。');
      }
      Object.assign(project, {
        name, description: String(input.description || ''),
        mcpJson: input.mcpJson, scheduleTime,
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

    listSkills() { return cache.skills; },
    async createSkill(input) {
      await load();
      const name = String(input.name || '').trim();
      if (!name) throw new Error('技能名不能为空。');
      if (cache.skills.some(s => s.name === name)) throw new Error('技能名已存在。');
      if (!String(input.command || '').trim()) throw new Error('执行命令不能为空。');
      const skill = {
        id: randomUUID(), name,
        description: String(input.description || ''),
        command: String(input.command)
      };
      cache.skills.push(skill);
      await persist.skills();
      return skill;
    },
    async updateSkill(id, input) {
      await load();
      const skill = cache.skills.find(s => s.id === id);
      if (!skill) throw new Error('技能不存在。');
      Object.assign(skill, {
        name: String(input.name || '').trim() || skill.name,
        description: String(input.description || ''),
        command: String(input.command || skill.command)
      });
      await persist.skills();
      return skill;
    },
    async deleteSkill(id) {
      await load();
      cache.skills = cache.skills.filter(s => s.id !== id);
      for (const pid of Object.keys(cache.params)) delete cache.params[pid]?.[id];
      await Promise.all([persist.skills(), persist.params()]);
    },

    getParams(projectId) { return cache.params[projectId] || {}; },
    async setParams(projectId, skillId, params) {
      await load();
      if (!cache.projects.some(p => p.id === projectId)) throw new Error('项目不存在。');
      if (!cache.skills.some(s => s.id === skillId)) throw new Error('技能不存在。');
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
      return readPrivateJson(path.join(dataDir, 'runs', `${id}.json`), { missing: null });
    }
  };
}
