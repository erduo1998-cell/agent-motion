import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const dispatch = path.join(root, '04-故事短片/tools/blender-capability/stage_handoff.py');

function checkEstimate(text) {
  assert.match(text, /10[–—-]12\s*小时/);
  assert.match(text, /Gemini Ultra\s*5x/i);
  assert.match(text, /50%/);
}

test('story workflow shows the full-production estimate before its ten roles', () => {
  const result = spawnSync(process.execPath, ['scripts/workflows.mjs', 'show', 'story-film'], { cwd: root, encoding: 'utf8' });
  assert.equal(result.status, 0, result.stderr);
  checkEstimate(result.stdout.split('输入:')[0]);
  assert.equal(result.stdout.match(/\/SKILL\.md/g)?.length, 10);
});

test('the first story work order preserves JSON output and shows the estimate', { skip: process.platform === 'win32' }, t => {
  const episode = mkdtempSync(path.join(tmpdir(), 'story-film-test-'));
  t.after(() => rmSync(episode, { recursive: true, force: true }));
  const result = spawnSync('python3', [dispatch, episode, 'start', 'brief', '--actor', '/root/brief-author'], {
    encoding: 'utf8',
    env: { PATH: process.env.PATH, PYTHONUTF8: '1', PYTHONDONTWRITEBYTECODE: '1', CODEX_THREAD_ID: '1e43ba12-4a46-4351-b500-93f4af1cd168' },
  });
  assert.equal(result.status, 0, result.stderr);
  assert.ok(JSON.parse(result.stdout).attempt);
  checkEstimate(result.stderr);
});
