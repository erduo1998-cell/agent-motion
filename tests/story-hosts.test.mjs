import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { mediaEnvironment } from '../scripts/media-tools.mjs';
import { root, runPython } from '../scripts/runtime.mjs';

const tools = path.join(root, '04-故事短片', 'tools', 'blender-capability');
const probe = path.join(tools, 'story_host.py');
const dispatch = path.join(tools, 'stage_handoff.py');
const first = 'e89e4511-1621-4ccc-8c80-71df622049c2';
const second = 'f9332146-0391-4a16-93ef-4986e9233675';
const keys = ['CODEX_THREAD_ID', 'ANTIGRAVITY_CONVERSATION_ID', 'ANTIGRAVITY_SOURCE_METADATA',
  'CLAUDE_CODE_SESSION_ID', 'CODEBUDDY_SESSION_ID', 'CURSOR_CONVERSATION_ID', 'AGENT_MOTION_GEMINI_SESSION_ID'];

function run(script, args, identity = {}, input) {
  const env = mediaEnvironment();
  for (const key of keys) delete env[key];
  return runPython(script, args, { stdio: 'pipe', encoding: 'utf8', input,
    env: { ...env, ...identity, PYTHONDONTWRITEBYTECODE: '1' } });
}

function read(result) {
  assert.equal(result.status, 0, result.error?.message ?? result.stderr);
  return JSON.parse(result.stdout);
}

test('host session lookup preserves existing ledgers and separates independent conversations', () => {
  const cases = [['codex', keys[0]], ['antigravity', keys[1]], ['claude', keys[3]],
    ['workbuddy', keys[4]], ['cursor', keys[5]], ['gemini', keys[6]]];
  const external = new Set();
  for (const [host, key] of cases) {
    const current = read(run(probe, ['whoami'], { [key]: first }));
    assert.equal(current.host, host);
    assert.equal(current.actor, read(run(probe, ['whoami'], { [key]: first })).actor);
    assert.notEqual(current.actor, read(run(probe, ['whoami'], { [key]: second })).actor);
    if (['codex', 'antigravity'].includes(host)) assert.equal(current.actor, first);
    else external.add(current.actor);
  }
  assert.equal(external.size, 4);
  assert.equal(read(run(probe, ['whoami'], { [keys[2]]: JSON.stringify({ tool: { conversationId: first } }) })).actor, first);
  assert.equal(read(run(probe, ['whoami'], { [keys[4]]: 'work-session_42' })).host, 'workbuddy');
  for (const env of [{}, { [keys[3]]: '' }, { [keys[3]]: first, [keys[4]]: second }]) {
    assert.notEqual(run(probe, ['whoami'], env).status, 0);
  }
});

test('Gemini hook forwards only the current event identity for story commands', () => {
  const command = 'python3 tools/blender-capability/story_host.py whoami';
  const event = { hook_event_name: 'BeforeTool', tool_name: 'run_shell_command', session_id: first, tool_input: { command } };
  const hook = data => run(probe, ['gemini-hook'], {}, JSON.stringify(data));
  assert.equal(read(hook(event)).hookSpecificOutput.tool_input.command,
    'export AGENT_MOTION_GEMINI_SESSION_ID=' + first + '\n' + command);
  assert.deepEqual(read(hook({ ...event, tool_input: { command: 'pwd' } })), {});
  assert.deepEqual(read(hook({ ...event, tool_name: 'read_file' })), {});
  assert.notEqual(hook({ ...event, session_id: '' }).status, 0);
});

test('Claude director hands off a real work order to a WorkBuddy worker', { skip: process.platform === 'win32' }, t => {
  const episode = mkdtempSync(path.join(tmpdir(), 'motion host '));
  t.after(() => rmSync(episode, { recursive: true, force: true }));
  const director = { CLAUDE_CODE_SESSION_ID: first };
  const worker = { CODEBUDDY_SESSION_ID: second };
  const actor = read(run(probe, ['whoami'], worker)).actor;
  const row = read(run(dispatch, [episode, 'start', 'brief', '--actor', actor], director));
  const work = [episode, 'run', 'brief', '--actor', actor, '--attempt', row.attempt, '--', process.execPath, '-e', ''];
  assert.notEqual(run(dispatch, work, director).status, 0);
  const result = run(dispatch, work, worker);
  assert.equal(result.status, 0, result.stderr);
  const packet = read(run(dispatch, [episode, 'packet', 'brief', '--actor', actor, '--attempt', row.attempt], worker));
  assert.equal(packet.actor, actor);
});

for (const suite of ['test_stage_handoff.py', 'test_repair_packet.py', 'test_segment_render.py', 'test_delivery.py']) {
  test('public story workflow ' + suite, { skip: process.platform === 'win32' }, () => {
    // Simulate an agent running the suite. Each staged test supplies its own worker identity.
    const result = run('-m', ['unittest', 'discover', '-s', path.join(tools, 'tests'), '-p', suite],
      { CLAUDE_CODE_SESSION_ID: first, CODEBUDDY_SESSION_ID: second });
    assert.equal(result.status, 0, result.error?.message ?? result.stderr);
  });
}
