import {mkdtempSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
process.env.DSH_HOME = mkdtempSync(join(tmpdir(),'dbg2-'));
const routes = [];
const services = { webServer: { register: r => routes.push(r) } };
const { apply } = await import('./index.js');
const hub = apply({ get: k => services[k], effect: f => f() });
await hub.store.ready();
const handler = routes.find(x => x.path === '/ppm/api/dsh-pm').handler;
const call = async (path, method = 'GET', body, headers = {}) => {
  let status, data;
  await handler({ url: `/ppm/api/dsh-pm/api/${path}`, method, headers,
    async *[Symbol.asyncIterator]() { if (body) yield Buffer.from(JSON.stringify(body)); } },
    { writeHead: v => status = v, end: v => data = JSON.parse(v) });
  return { status, data };
};
const csrf = (await call('session')).data.csrf;
const post = await call('mcp', 'POST', { mcpJson: JSON.stringify({ mcpServers: { disabledMcpServers: [] } }) }, { 'x-dsh-pm-csrf': csrf });
console.log('POST status:', post.status, 'mcp:', JSON.stringify(post.data.mcp));
const get = await call('mcp', 'GET', undefined, { 'x-dsh-pm-csrf': csrf });
console.log('GET status:', get.status, 'mcp:', JSON.stringify(get.data.mcp));
