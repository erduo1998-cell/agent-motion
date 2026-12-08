import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { root, runPython } from '../scripts/runtime.mjs';
import { mediaEnvironment } from '../scripts/media-tools.mjs';
import test from 'node:test';

const workflow = path.join(root, '04-故事短片');
const tools = path.join(workflow, 'tools/blender-capability');

function checkPython([script, ...args], env = {}) {
  const result = runPython(script, args, { stdio: 'pipe', encoding: 'utf8',
    env: { ...mediaEnvironment(), PYTHONDONTWRITEBYTECODE: '1', ...env } });
  assert.equal(result.status, 0, result.error?.message ?? (result.stderr + result.stdout));
}

test('camera receipts bind the actual dirty window and keep historical V2 checks', () => {
  checkPython(['tests/fixtures/story-camera-checks.py', 'ProofTests']);
});

const macBinary = '/Applications/Blender.app/Contents/MacOS/Blender';
const blender = process.env.AGENT_MOTION_BLENDER || (process.platform === 'darwin' && existsSync(macBinary) ? macBinary :
  (spawnSync('blender', ['--version'], { encoding: 'utf8' }).status === 0 ? 'blender' : ''));
test('native camera correction preserves every reused pixel and verifies the camera handoff',
  { skip: process.platform === 'win32' || (!blender && 'Blender unavailable') }, () => {
    checkPython(['tests/fixtures/story-camera-checks.py', 'RealBlenderTest'], { AGENT_MOTION_BLENDER: blender });
  });

function checkDocuments(folder, names) {
  for (const name of names) {
    const body = readFileSync(path.join(folder, name), 'utf8');
    for (const match of body.matchAll(/\]\(([^\s)#]+)(?:#([^\s)]+))?\)/gu)) {
      const [href, anchor] = match.slice(1);
      if (href.includes('://')) continue;
      const file = path.resolve(folder, href);
      assert.ok(existsSync(file) && statSync(file).isFile(), `${name} links to missing ${href}`);
      if (anchor) {
        const headings = [...readFileSync(file, 'utf8').matchAll(/^#{1,6}\s+(.+)$/gmu)].map(h => h[1]);
        assert.ok(headings.includes(anchor), `${name} links to missing heading ${anchor}`);
      }
    }
    // Plain-text shell commands and inline code often contain root-relative paths outside Markdown links.
    for (const [, ref] of body.matchAll(/(?:^|[\s`"'(])(?:\$studio\/)?((?:tools\/blender-capability|assets\/benchmarks|templates|skills)\/[\w./-]+\.(?:py|md|json))\b/gmu)) {
      assert.ok(existsSync(path.join(workflow, ref)), `${name} names missing workflow resource ${ref}`);
    }
  }
}

test('every story template resolves its links, command paths and package resources', () => {
  const folder = path.join(workflow, 'templates');
  checkDocuments(folder, readdirSync(folder).filter(n => n.endsWith('.md')));
  for (const name of readdirSync(tools).filter(n => n.endsWith('.py'))) {
    const source = readFileSync(path.join(tools, name), 'utf8');
    for (const [, ref] of source.matchAll(/['"](templates\/[\w./-]+\.md)['"]/gu)) {
      assert.ok(existsSync(path.join(workflow, ref)), `${name} loads a missing template ${ref}`);
    }
  }
});

test('episode initialization keeps every copied link reachable and preserves filled-in work', t => {
  const folder = mkdtempSync(path.join(workflow, '.am-test-episode-'));
  t.after(() => rmSync(folder, { recursive: true, force: true }));
  checkPython([path.join(tools, 'init_episode.py'), folder]);
  const files = ['PRODUCTION.md', 'SCOPE.md', 'shotlist.md'];
  checkDocuments(folder, files);
  writeFileSync(path.join(folder, 'SCOPE.md'), 'existing scene plan');
  checkPython([path.join(tools, 'init_episode.py'), folder]);
  assert.equal(readFileSync(path.join(folder, 'SCOPE.md'), 'utf8'), 'existing scene plan');
});
