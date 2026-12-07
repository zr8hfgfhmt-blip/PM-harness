import * as fs from 'node:fs/promises';
import { constants } from 'node:fs';
import path from 'node:path';
import { randomBytes } from 'node:crypto';

export async function ensurePrivateDirectory(directory) {
  await fs.mkdir(directory, { recursive: true });
  const info = await fs.lstat(directory);
  if (info.isSymbolicLink() || !info.isDirectory()) throw new Error('状态目录不可用。');
  return directory;
}

export async function readPrivateJson(filename, { missing = undefined, limit = 4194304 } = {}) {
  let handle;
  try {
    handle = await fs.open(filename, constants.O_RDONLY | constants.O_NOFOLLOW);
    const stat = await handle.stat();
    if (!stat.isFile() || stat.size > limit) throw new Error('状态文件格式或大小不正确。');
    return JSON.parse(await handle.readFile('utf8'));
  } catch (error) {
    if (error.code === 'ENOENT') return missing;
    throw error;
  } finally { await handle?.close(); }
}

export async function writePrivateJson(filename, value) {
  const directory = await ensurePrivateDirectory(path.dirname(filename));
  const temp = path.join(directory, `.dshpm-${randomBytes(12).toString('hex')}.tmp`);
  let handle;
  try {
    handle = await fs.open(temp, 'wx', 0o600);
    await handle.writeFile(JSON.stringify(value, null, 2));
    await handle.sync();
    await handle.close();
    handle = undefined;
    await fs.rename(temp, filename);
  } finally { await handle?.close(); await fs.rm(temp, { force: true }); }
}
