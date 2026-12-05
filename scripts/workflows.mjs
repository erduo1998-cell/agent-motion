import { readFileSync, existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const { workflows } = JSON.parse(readFileSync(join(root, 'workflows/catalog.json'), 'utf8'));
const [command = 'list', key] = process.argv.slice(2);
function run() {
  if (command === 'list') {
    for (const flow of workflows) console.log(`${flow.id} · ${flow.name} (${flow.skills.length}) — ${flow.purpose}`);
    return;
  }
  if (!['show', 'enable'].includes(command)) throw new Error('用法: list | show <流程> | enable <流程>');
  const flow = workflows.find(({ id, name }) => id === key || name === key);
  if (!flow) throw new Error('找不到该流程。运行 list 查看可用流程。');
  const folder = 'workflows/' + flow.id;
  console.log(`${flow.name}\n输入: ${flow.input}\n交付: ${flow.output}\n入口: ${folder}/AGENTS.md`);
  const toCreate = [];
  for (const skill of flow.skills) {
    const file = folder + '/skills/' + skill.id + '/SKILL.md';
    const body = readFileSync(join(root, file), 'utf8');
    console.log(`${skill.name} · ${file}`);
    if (command !== 'enable') continue;
    const desc = body.match(/^description:\s*(.+)$/m)?.[1];
    if (!desc || /^[|>]/.test(desc)) throw new Error('Skill 缺少单行简介: ' + file);
    const proxy = `---\nname: ${skill.id}\ndescription: ${desc}\n---\n\n读取[本流程岗位](../../../${file})并按[流程规则](../../../${folder}/AGENTS.md)接件。\n`;
    const dest = join(root, '.agents', 'skills', skill.id, 'SKILL.md');
    if (existsSync(dest)) {
      if (readFileSync(dest, 'utf8') !== proxy) throw new Error('请先核对已有的同名入口: ' + skill.id);
    } else toCreate.push([dest, proxy]);
  }
  for (const [dest, proxy] of toCreate) {
    mkdirSync(dirname(dest), { recursive: true });
    try {
      writeFileSync(dest, proxy, { flag: 'wx' });
    } catch (error) {
      if (error.code !== 'EEXIST' || readFileSync(dest, 'utf8') !== proxy) throw error;
    }
  }
}
try { run(); } catch (error) { console.error(error.message); process.exitCode = 1; }
