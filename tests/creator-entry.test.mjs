import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { root } from '../scripts/runtime.mjs';
import { startServer } from '../serve.mjs';

const read = file => readFileSync(path.resolve(root, file), 'utf8');
const { workflows } = JSON.parse(read('workflows/catalog.json'));
const cli = 'scripts/workflows.mjs';

function projectFor(t, flow) {
  const dir = mkdtempSync(path.join(tmpdir(), 'creator flow-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  for (const file of [cli, 'workflows/catalog.json', flow.directory + '/AGENTS.md',
    ...flow.skills.map(role => flow.directory + '/skills/' + role.id + '/SKILL.md')]) {
    mkdirSync(path.dirname(path.join(dir, file)), { recursive: true });
    copyFileSync(path.join(root, file), path.join(dir, file));
  }
  return dir;
}

function run(cwd, ...args) {
  return spawnSync(process.execPath, [cli, ...args], { cwd, encoding: 'utf8', windowsHide: true });
}

for (const flow of workflows) {
  test(flow.id + ' opens from its sample and installs only its own roles', t => {
    const cwd = projectFor(t, flow);
    const skills = path.join(cwd, '.agents/skills');
    const byId = run(cwd, 'show', flow.id);
    assert.equal(byId.status, 0, byId.stderr);
    for (const key of [flow.name, flow.effect]) assert.equal(run(cwd, 'show', key).stdout, byId.stdout);
    for (const key of ['input', 'output', 'prompt', 'sample', 'beforeStart', 'gallery']) {
      assert.ok(flow[key] && byId.stdout.includes(flow[key]), key);
    }
    assert.ok(!existsSync(skills));
    const guide = flow.directory + '/README.md';
    for (const file of ['README.md', guide, 'docs/getting-started.md', 'examples/gallery/README.md']) {
      assert.ok(read(file).includes(flow.prompt), file);
    }
    for (const language of ['en', 'fr', 'es', 'ja', 'zh-CN']) {
      assert.ok(read('docs/i18n/README.' + language + '.md').includes('../../' + guide), language);
    }
    const [file, anchor] = flow.gallery.split('#');
    const section = read(file).split('<section id="' + anchor + '">')[1].split('</section>')[0];
    assert.ok(section.includes('../../' + guide));
    assert.ok(section.includes(flow.prompt));
    assert.ok([...section.matchAll(/<source src="([^"]+)"/g)].some(([, src]) =>
      path.resolve(root, path.dirname(file), src) === path.resolve(root, flow.sample)));
    assert.ok(existsSync(path.join(root, flow.sample)));
    const enabled = run(cwd, 'enable', flow.effect);
    assert.equal(enabled.status, 0, enabled.stderr);
    assert.deepEqual(readdirSync(skills).sort(), flow.skills.map(s => s.id).sort());
    for (const { id } of flow.skills) {
      const proxy = path.join(skills, id, 'SKILL.md');
      const target = path.join(cwd, flow.directory, 'skills', id, 'SKILL.md');
      const body = read(proxy);
      assert.ok(body.includes(read(target).match(/^description: .+$/m)[0]));
      const links = [...body.matchAll(/\]\(([^)]+)\)/g)].map(m => path.resolve(path.dirname(proxy), m[1]));
      assert.ok(links.includes(target));
      assert.ok(links.includes(path.join(cwd, flow.directory, 'AGENTS.md')));
    }
  });
}

test('enable upgrades a generated v2.3.0 shortcut but leaves local edits alone', t => {
  const flow = workflows.find(w => w.id === 'template-library');
  const cwd = projectFor(t, flow);
  const proxy = path.join(cwd, '.agents/skills/am-use-template/SKILL.md');
  mkdirSync(path.dirname(proxy), { recursive: true });
  const original = [
    '---', 'name: am-use-template',
    'description: 按本期口播表达任务查库或承接已选版本，套用可编辑包装模板。根据本期原声、SRT、前后镜头与模板版本换材重渲，交可剪入的镜段和工程实例。',
    '---', '',
    '读取[本流程岗位](../../../01-拆片建库/skills/am-use-template/SKILL.md)并按[流程规则](../../../01-拆片建库/AGENTS.md)接件。', ''
  ].join('\n');
  writeFileSync(proxy, original);
  const result = run(cwd, 'enable', flow.id);
  assert.equal(result.status, 0, result.stderr);
  assert.notEqual(read(proxy), original);
  assert.equal(run(cwd, 'enable', flow.id).status, 0);
  writeFileSync(proxy, original + 'custom');
  assert.notEqual(run(cwd, 'enable', flow.id).status, 0);
  assert.equal(read(proxy), original + 'custom');
});

test('unavailable workflows leave the project untouched', t => {
  const cwd = projectFor(t, workflows[0]);
  for (const command of ['show', 'enable']) {
    const rejected = run(cwd, command, 'talk-motion');
    assert.notEqual(rejected.status, 0);
    assert.ok(!existsSync(path.join(cwd, '.agents')));
  }
});

test('preview root opens the gallery and serves its guides and media', async () => {
  const { server, url } = await startServer({ port: 0 });
  try {
    const page = await fetch(url);
    assert.equal(page.url, url + '/examples/gallery/');
    const body = await page.text();
    for (const [, ref] of body.matchAll(/(?:href|src|poster)="([^"#]+)"/g)) {
      const result = await fetch(new URL(ref, page.url), { method: 'HEAD' });
      assert.equal(result.status, 200, ref);
    }
  } finally {
    await new Promise(resolve => server.close(resolve));
  }
});
