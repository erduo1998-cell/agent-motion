import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { root, runPython } from '../scripts/runtime.mjs';

const script = path.join(root, '01-拆片建库', 'tools', 'template.py');
const example = path.join(root, '01-拆片建库', 'examples', 'pulse-card');
const srt = path.join(root, 'examples', 'series', 'episode.srt');

function temp(t) {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'am-template-'));
  t.after(() => fs.rmSync(folder, { force: true, recursive: true }));
  return folder;
}

function cli(...args) {
  return runPython(script, args, { cwd: root, encoding: 'utf8', stdio: 'pipe' });
}

function json(...args) {
  const result = cli(...args);
  assert.equal(result.status, 0, result.stderr);
  return JSON.parse(result.stdout);
}

function write(file, value) {
  fs.writeFileSync(file, JSON.stringify(value));
}

test('new add requires usable pairing data, while previous catalog versions still open', t => {
  const folder = temp(t);
  const project = path.join(folder, 'project');
  const library = path.join(folder, 'library');
  fs.cpSync(example, project, { recursive: true });
  const file = path.join(project, 'manifest.json');
  const original = JSON.parse(fs.readFileSync(file, 'utf8'));
  const older = { ...original, version: '1.0.0' };
  delete older.match;
  write(file, older);
  const missing = cli('add', project, '--library', library);
  assert.notEqual(missing.status, 0);
  assert.match(missing.stderr, /缺少 match.*MATCHING\.md/u);
  assert.equal(fs.existsSync(library), false);

  const legacy = path.join(library, 'pulse-card', older.version);
  fs.mkdirSync(path.dirname(legacy), { recursive: true });
  fs.cpSync(project, legacy, { recursive: true });
  assert.match(cli('list', '--library', library).stdout, /pulse-card\s+1\.0\.0/);
  assert.equal(cli('instantiate', 'pulse-card', older.version, '--library', library,
    '--out', path.join(folder, 'instance')).status, 0);
  const tried = json('match', '--library', library, '--srt', srt, '--cue', '1', '--aspect', '16:9');
  assert.deepEqual(tried.rejected[0].codes, ['missing_match']);

  const broken = structuredClone(original);
  broken.match.profiles[0].events[0].cue_phrase = 'Unrelated words';
  write(file, broken);
  const invalid = cli('add', project, '--library', library);
  assert.notEqual(invalid.status, 0);
  assert.match(invalid.stderr, /invalid match.*cue_phrase/);
  assert.equal(fs.existsSync(path.join(library, 'pulse-card', original.version)), false);
  write(file, original);
  assert.equal(cli('add', project, '--library', library).status, 0);
  assert.equal(json('match', '--library', library, '--srt', srt, '--cue', '1', '--aspect', '16:9')
    .matches[0].version, '1.1.0');
});

test('shipped SRT routes by speech and produces an offline 03 handoff', t => {
  const results = json('route', '--bundled', '--srt', srt, '--aspect', '16:9');
  assert.deepEqual(results.catalog_errors, []);
  const decisions = results.segments;
  assert.deepEqual(decisions.map(row => [row.cue_ids[0], row.route, row.template?.id, row.template?.version]), [
    [1, 'template', 'pulse-card', '1.1.0'],
    [2, 'template', 'split-compare', '1.0.0'],
    [3, 'template', 'number-card', '1.0.0'],
    [4, 'generate', undefined, undefined],
    [5, 'make', undefined, undefined],
  ]);
  assert.equal(decisions[2].template.slots.unit, '分钟');
  assert.equal(decisions[3].handoff.status, 'planning_only');
  assert.equal(decisions[3].handoff.srt_sha256, results.srt_sha256);
  assert.deepEqual([decisions[3].start_ms, decisions[3].end_ms], [9200, 15200]);
  assert.match(decisions[4].reason, /页码/u);
  assert.equal(decisions[4].task, 'citation');
  const folder = temp(t);
  const altered = path.join(folder, 'altered.srt');
  fs.writeFileSync(altered, fs.readFileSync(srt, 'utf8').replace('请记住「下一站」。', '这句话要接着上文理解。'));
  const fresh = json('route', '--bundled', '--srt', altered, '--aspect', '16:9');
  assert.equal(fresh.segments[0].status, 'needs_context');
  assert.equal(fresh.segments[1].template.id, 'split-compare');
});

test('catalog filter explains structural and technical mismatches and annotation uses the real window', t => {
  const folder = temp(t);
  const query = path.join(folder, 'query.json');
  const label = { task: 'quantity', relation: 'single', object_count: 2, tone: 'neutral',
    values: [{ text: '6', unit: '' }], content: { metric: '计时', value: '6', unit: '分钟' },
    requires: ['editable_text', 'literal_number'] };
  write(query, { ...label, text: '6', aspect: '9:16', duration_ms: 900 });
  const result = json('match', '--bundled', '--query', query);
  assert.deepEqual(result.matches, []);
  const wrong = result.rejected.find(row => row.id === 'number-card');
  for (const code of ['object_count_mismatch', 'unit_mismatch', 'aspect_mismatch', 'duration_mismatch']) {
    assert.ok(wrong.codes.includes(code), code);
  }
  const annotation = path.join(folder, 'labels.json');
  const srtSha256 = createHash('sha256').update(fs.readFileSync(srt)).digest('hex');
  write(annotation, { srt_sha256: srtSha256, segments: [{ ...label, cue_ids: [3],
    object_count: 1, values: [{ text: '6', unit: '分钟' }], duration_ms: 1 }] });
  const routed = json('route', '--bundled', '--srt', srt, '--aspect', '32:18', '--annotations', annotation);
  assert.equal(routed.segments[0].duration_ms, 3000);
  assert.equal(routed.segments[0].template.id, 'number-card');
  const instance = path.join(folder, 'number');
  assert.equal(cli('instantiate', 'number-card', routed.segments[0].template.version,
    '--bundled', '--out', instance, '--set', 'value=21').status, 0);
  assert.equal(JSON.parse(fs.readFileSync(path.join(instance, 'instance.json'), 'utf8')).value, '21');
  write(annotation, { srt_sha256: 'invalid', segments: [] });
  const stale = cli('route', '--bundled', '--srt', srt, '--aspect', '16:9', '--annotations', annotation);
  assert.notEqual(stale.status, 0);
  assert.match(stale.stderr, /fingerprint differ/);
});

test('same ID keeps the latest eligible version and reports duplicate conflicting bytes', t => {
  const folder = temp(t);
  const library = path.join(folder, 'library');
  const project = path.join(folder, 'project');
  fs.cpSync(example, project, { recursive: true });
  const filename = path.join(project, 'manifest.json');
  const current = JSON.parse(fs.readFileSync(filename, 'utf8'));
  const newer = structuredClone(current);
  newer.version = '1.10.0';
  write(filename, newer);
  assert.equal(cli('add', project, '--library', library).status, 0);
  const args = ['match', '--library', library, '--bundled', '--srt', srt, '--cue', '1', '--aspect', '16:9'];
  const first = json(...args);
  assert.equal(first.matches[0].version, '1.10.0');
  assert.deepEqual(json(...args), first);
  current.defaults.title = 'Conflicting project';
  write(filename, current);
  assert.equal(cli('add', project, '--library', library).status, 0);
  const conflict = json(...args);
  assert.match(conflict.catalog_errors[0].reason, /conflicting project bytes/);
  assert.equal(conflict.matches[0].version, '1.10.0');
});

test('author PDSA entry requires its fixed wording and explicitly enabled runtime', t => {
  const folder = temp(t);
  const query = path.join(folder, 'query.json');
  const payload = { text: '计划 执行 研究 处置', task: 'process', relation: 'cycle', object_count: 4,
    aspect: '4:3', duration_ms: 10020, values: [], tone: 'neutral', requires: ['editable_text'],
    content: { framework: 'PDSA', stage_one: '计划', stage_two: '执行', stage_three: '研究', stage_four: '处置' } };
  write(query, payload);
  const options = ['match', '--bundled', '--query', query];
  const gated = json(...options).rejected.find(item => item.id === 'pdsa-cycle');
  assert.ok(gated.codes.includes('runtime_unavailable'));
  const unlocked = [...options, '--runtime', 'apple-silicon'];
  assert.equal(json(...unlocked).matches[0].version, '1.0.0');
  write(query, { ...payload, content: { ...payload.content, framework: 'Different cycle' } });
  assert.ok(json(...unlocked).rejected.find(item => item.id === 'pdsa-cycle').codes.includes('fixed_content_mismatch'));
});
