import { mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { randomUUID } from 'node:crypto';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const { workflows } = JSON.parse(readFileSync(join(root, 'workflows/catalog.json'), 'utf8'));
const [command = 'list', key] = process.argv.slice(2);

function entrypoint(id, description, folder) {
  return `---\nname: ${id}\ndescription: ${description}\n---\n\n读取[本流程岗位](../../../${folder}/skills/${id}/SKILL.md)并按[流程规则](../../../${folder}/AGENTS.md)接件。\n`;
}

function existingEntry(file) {
  try { return readFileSync(file, 'utf8'); }
  catch (error) { if (error.code === 'ENOENT') return null; throw error; }
}

function run() {
  if (command === 'list') {
    for (const flow of workflows) console.log(`${flow.id} · ${flow.name} (${flow.skills.length}) — ${flow.purpose}`);
    return;
  }
  if (!['show', 'enable'].includes(command)) throw new Error('用法: list | show <流程> | enable <流程>');
  const flow = workflows.find(({ id, name }) => id === key || name === key);
  if (!flow) throw new Error('找不到该流程。运行 list 查看可用流程。');
  const folder = flow.directory;
  if (flow.beforeStart) console.log(flow.beforeStart + '\n');
  console.log(`${flow.name}\n输入: ${flow.input}\n交付: ${flow.output}\n入口: ${folder}/AGENTS.md`);
  const changes = [];
  for (const skill of flow.skills) {
    const file = folder + '/skills/' + skill.id + '/SKILL.md';
    const body = readFileSync(join(root, file), 'utf8');
    console.log(`${skill.name} · ${file}`);
    if (command !== 'enable') continue;
    const desc = body.match(/^description:\s*(.+)$/m)?.[1];
    if (!desc || /^[|>]/.test(desc)) throw new Error('Skill 缺少单行简介: ' + file);
    const proxy = entrypoint(skill.id, desc, folder);
    const dest = join(root, '.agents', 'skills', skill.id, 'SKILL.md');
    const previous = existingEntry(dest);
    if (previous === proxy) continue;
    if (previous !== null && previous !== entrypoint(skill.id, desc, 'workflows/' + flow.id)) {
      throw new Error('请先核对已有的同名入口: ' + skill.id);
    }
    changes.push({ dest, proxy, previous });
  }
  for (const { dest, proxy, previous } of changes) {
    mkdirSync(dirname(dest), { recursive: true });
    if (previous === null) {
      try { writeFileSync(dest, proxy, { flag: 'wx' }); }
      catch (error) { if (error.code !== 'EEXIST' || existingEntry(dest) !== proxy) throw error; }
      continue;
    }
    const temporary = dest + '.' + randomUUID() + '.tmp';
    try {
      writeFileSync(temporary, proxy, { flag: 'wx' });
      const current = existingEntry(dest);
      if (current === proxy) continue;
      if (current !== previous) throw new Error('安装期间入口发生变化，请重新核对: ' + dest);
      renameSync(temporary, dest);
    } finally { rmSync(temporary, { force: true }); }
  }
}
try { run(); } catch (error) { console.error(error.message); process.exitCode = 1; }
