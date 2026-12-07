/* DSH 项目管理工作台前端（原生 DOM，无构建依赖） */
'use strict';
const $ = id => document.getElementById(id);
let CSRF = '';
let projects = [], skills = [];
let mcpTemplate = null;

// 在 DSH 侧栏 iframe 内，必须以宿主页面地址为基准拼相对路径（ppm-harness 同款），
// 否则 /ppm/api/... 绝对根路径会被 OpenSandbox Ingress 当成 /desktop/<uuid>/ 之外的路由误解析。
let API_BASE = '/dsh-pm/api/';
try {
  if (window.self !== window.top) {
    API_BASE = new URL('./ppm/api/dsh-pm/', window.parent.location.href).href;
  }
} catch { API_BASE = '/dsh-pm/api/'; }

async function api(path, { method = 'GET', body } = {}) {
  const res = await fetch(API_BASE + path.replace(/^\//, ''), {
    method,
    headers: {
      'content-type': 'application/json',
      ...(method !== 'GET' ? { 'x-dsh-pm-csrf': CSRF } : {})
    },
    body: body ? JSON.stringify(body) : undefined
  });
  const raw = await res.text();
  let data;
  try { data = JSON.parse(raw); }
  catch {
    throw new Error(`响应不是 JSON (HTTP ${res.status}) 【${API_BASE + path.replace(/^\//, '')}】：${raw.slice(0, 500)}`);
  }
  if (!data.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

function badge(status) {
  const map = { success: ['success', '成功'], fail: ['fail', '失败'], running: ['running', '运行中'] };
  const [cls, text] = map[status] || ['running', status];
  return `<span class="badge ${cls}">${text}</span>`;
}

// ---------- Tabs ----------
function updateTabGate() {
  const hasProject = projects.length > 0;
  for (const btn of document.querySelectorAll('.tabs button')) {
    const gated = ['skills', 'runs'].includes(btn.dataset.tab);
    btn.disabled = gated && !hasProject;
    btn.title = btn.disabled ? '请先创建一个项目' : '';
    btn.style.opacity = btn.disabled ? '0.45' : '';
    btn.style.cursor = btn.disabled ? 'not-allowed' : '';
  }
  if (!hasProject) {
    const active = document.querySelector('.tabs button.active');
    if (active && ['skills', 'runs'].includes(active.dataset.tab)) {
      active.classList.remove('active');
      document.querySelector('.tabs button[data-tab="projects"]').classList.add('active');
      for (const section of document.querySelectorAll('main > section')) section.hidden = true;
      $('tab-projects').hidden = false;
    }
  }
}

document.querySelectorAll('.tabs button').forEach(btn => {
  btn.onclick = () => {
    if (btn.disabled) return;
    document.querySelectorAll('.tabs button').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    for (const section of document.querySelectorAll('main > section')) section.hidden = true;
    $(`tab-${btn.dataset.tab}`).hidden = false;
    if (btn.dataset.tab === 'runs') loadRuns();
  };
});

// ---------- Modal ----------
$('modal-close').onclick = () => { $('modal').hidden = true; };

async function showRun(id) {
  try {
    const { run } = await api(`api/run?id=${encodeURIComponent(id)}`);
    $('modal-content').textContent = `[${run.status}] ${run.command}\n\n${run.output || '(暂无输出)'}`;
    $('modal').hidden = false;
  } catch (e) { alert(e.message); }
}

// ---------- 项目 ----------
function projectRow(p) {
  return `<tr>
    <td><b>${esc(p.name)}</b><br><span class="muted">${esc(p.description || '')}</span></td>
    <td>${p.scheduleTime ? `每日 ${esc(p.scheduleTime)}` : '<span class="muted">未定时</span>'}</td>
    <td>${p.enabled ? '<span class="badge success">启用</span>' : '<span class="badge fail">停用</span>'}</td>
    <td>
      <button class="btn ghost sm" data-act="edit" data-id="${p.id}">编辑</button>
      <button class="btn danger sm" data-act="del" data-id="${p.id}">删除</button>
    </td></tr>`;
}

function renderProjects() {
  $('project-table').innerHTML = projects.length
    ? `<tr><th>项目</th><th>定时</th><th>状态</th><th>操作</th></tr>` +
      projects.map(projectRow).join('')
    : '<tr><td class="empty">暂无项目，请在上方创建。</td></tr>';
  const filter = $('runs-filter');
  const current = filter.value;
  filter.innerHTML = '<option value="">全部项目</option>' +
    projects.map(p => `<option value="${p.id}">${esc(p.name)}</option>`).join('');
  if ([...filter.options].some(o => o.value === current)) filter.value = current;
  const sel = $('cfg-project');
  sel.innerHTML = projects.map(p => `<option value="${p.id}">${esc(p.name)}</option>`).join('');
}

$('project-table').addEventListener('click', e => {
  const btn = e.target.closest('button'); if (!btn) return;
  const p = projects.find(x => x.id === btn.dataset.id);
  if (btn.dataset.act === 'edit') {
    $('project-form-title').textContent = `编辑项目：${p.name}`;
    $('p-id').value = p.id; $('p-name').value = p.name; $('p-desc').value = p.description || '';
    $('p-schedule').value = p.scheduleTime || ''; $('p-enabled').value = p.enabled ? '1' : '0';
    $('p-mcp').value = p.mcpJson; $('p-err').textContent = '';
    window.scrollTo({ top: 0, behavior: 'smooth' });
  } else if (btn.dataset.act === 'del') {
    if (confirm(`确认删除项目「${p.name}」？`)) {
      api('api/projects', { method: 'DELETE', body: { id: p.id } })
        .then(refresh).catch(err => alert(err.message));
    }
  }
});

function readProjectForm() {
  return {
    id: $('p-id').value || undefined,
    name: $('p-name').value,
    description: $('p-desc').value,
    scheduleTime: $('p-schedule').value.trim(),
    enabled: $('p-enabled').value === '1',
    mcpJson: $('p-mcp').value
  };
}

$('p-save').onclick = async () => {
  $('p-err').textContent = '';
  const data = readProjectForm();
  try {
    if (data.id) await api('api/projects', { method: 'PUT', body: data });
    else await api('api/projects', { method: 'POST', body: data });
    resetProjectForm(); await refresh();
  } catch (e) { $('p-err').textContent = e.message; }
};

$('p-reset').onclick = resetProjectForm;
function resetProjectForm() {
  $('project-form-title').textContent = '新建项目';
  $('p-id').value = ''; $('p-name').value = ''; $('p-desc').value = '';
  $('p-schedule').value = ''; $('p-enabled').value = '1';
  $('p-mcp').value = mcpTemplate ? JSON.stringify(mcpTemplate, null, 2) : '';
  $('p-err').textContent = '';
}

// ---------- 技能 ----------
function skillRow(s) {
  return `<tr>
    <td><b>${esc(s.name)}</b><br><span class="muted">${esc(s.description || '')}</span></td>
    <td><code>${esc(s.command)}</code></td>
    <td>
      <button class="btn ghost sm" data-act="edit" data-id="${s.id}">编辑</button>
      <button class="btn danger sm" data-act="del" data-id="${s.id}">删除</button>
    </td></tr>`;
}

function renderSkills() {
  $('skill-table').innerHTML = skills.length
    ? `<tr><th>技能</th><th>命令</th><th>操作</th></tr>` + skills.map(skillRow).join('')
    : '<tr><td class="empty">暂无技能。</td></tr>';
  $('cfg-skill').innerHTML = skills.map(s => `<option value="${s.id}">${esc(s.name)}</option>`).join('');
  onCfgChange();
}

$('skill-table').addEventListener('click', e => {
  const btn = e.target.closest('button'); if (!btn) return;
  const s = skills.find(x => x.id === btn.dataset.id);
  if (btn.dataset.act === 'edit') {
    $('skill-form-title').textContent = `编辑技能：${s.name}`;
    $('s-id').value = s.id; $('s-name').value = s.name;
    $('s-desc').value = s.description || ''; $('s-command').value = s.command;
    $('s-err').textContent = '';
  } else if (btn.dataset.act === 'del') {
    if (confirm(`确认删除技能「${s.name}」？`)) {
      api('api/skills', { method: 'DELETE', body: { id: s.id } })
        .then(refresh).catch(err => alert(err.message));
    }
  }
});

$('s-save').onclick = async () => {
  $('s-err').textContent = '';
  const data = {
    id: $('s-id').value || undefined,
    name: $('s-name').value, description: $('s-desc').value, command: $('s-command').value
  };
  try {
    if (data.id) await api('api/skills', { method: 'PUT', body: data });
    else await api('api/skills', { method: 'POST', body: data });
    resetSkillForm(); await refresh();
  } catch (e) { $('s-err').textContent = e.message; }
};
$('s-reset').onclick = resetSkillForm;
function resetSkillForm() {
  $('skill-form-title').textContent = '新建技能';
  $('s-id').value = ''; $('s-name').value = ''; $('s-desc').value = ''; $('s-command').value = '';
  $('s-err').textContent = '';
}

// ---------- 参数 & 运行 ----------
async function onCfgChange() {
  const pid = $('cfg-project').value, sid = $('cfg-skill').value;
  if (!pid || !sid) { $('cfg-params').value = '{}'; return; }
  try {
    const { params } = await api(`api/params?projectId=${pid}`);
    $('cfg-params').value = JSON.stringify((params || {})[sid] || {}, null, 2);
  } catch { $('cfg-params').value = '{}'; }
}
$('cfg-project').onchange = onCfgChange;
$('cfg-skill').onchange = onCfgChange;

$('cfg-save').onclick = async () => {
  $('cfg-err').textContent = '';
  try {
    const params = JSON.parse($('cfg-params').value || '{}');
    await api('api/params', { method: 'POST', body: { projectId: $('cfg-project').value, skillId: $('cfg-skill').value, params } });
    $('cfg-err').textContent = '已保存。';
    setTimeout(() => { $('cfg-err').textContent = ''; }, 2000);
  } catch (e) { $('cfg-err').textContent = `保存失败：${e.message}`; }
};

$('cfg-run').onclick = async () => {
  $('cfg-err').textContent = '';
  try {
    await api('api/run', { method: 'POST', body: { projectId: $('cfg-project').value, skillId: $('cfg-skill').value } });
    $('cfg-err').textContent = '已触发运行，请到「运行记录」查看结果。';
    setTimeout(() => { $('cfg-err').textContent = ''; }, 3000);
  } catch (e) { $('cfg-err').textContent = e.message; }
};

// ---------- 运行记录 ----------
function renderRuns(runs) {
  $('runs-table').innerHTML = runs.length
    ? `<tr><th>时间</th><th>项目</th><th>技能</th><th>触发</th><th>状态</th><th></th></tr>` +
      runs.map(r => `<tr>
        <td class="muted">${esc((r.startedAt || '').replace('T', ' ').slice(0, 19))}</td>
        <td>${esc(r.projectName)}</td><td>${esc(r.skillName)}</td>
        <td>${r.triggerType === 'scheduled' ? '定时' : '手动'}</td>
        <td>${badge(r.status)}</td>
        <td><button class="btn ghost sm" data-run="${r.id}">日志</button></td>
      </tr>`).join('')
    : '<tr><td class="empty">暂无运行记录。</td></tr>';
}

$('runs-table').addEventListener('click', e => {
  const btn = e.target.closest('button[data-run]');
  if (btn) showRun(btn.dataset.run);
});

$('runs-refresh').onclick = loadRuns;
$('runs-filter').onchange = loadRuns;

function loadRuns() {
  const pid = $('runs-filter').value;
  api(`api/runs${pid ? `?projectId=${pid}` : ''}`)
    .then(({ runs }) => renderRuns(runs))
    .catch(e => { $('runs-table').innerHTML = `<tr><td class="empty">加载失败：${esc(e.message)}</td></tr>`; });
}

// ---------- 初始化 ----------
async function refresh() {
  const data = await api('api/bootstrap');
  CSRF = data.csrf;
  projects = data.projects; skills = data.skills; mcpTemplate = data.mcpTemplate;
  renderProjects(); renderSkills(); updateTabGate();
}

(async function init() {
  try {
    const session = await api('api/session');
    CSRF = session.csrf;
    mcpTemplate = session.mcpTemplate;
    $('p-mcp').value = JSON.stringify(mcpTemplate, null, 2);
    await refresh();
  } catch (e) {
    document.querySelector('main').innerHTML =
      `<div class="card"><h2>初始化失败</h2><p class="muted">${esc(e.message)}。请确认插件 Host 服务已就绪后刷新页面。</p></div>`;
  }
})();
