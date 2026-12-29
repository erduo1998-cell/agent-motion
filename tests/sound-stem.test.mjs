import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { mediaEnvironment, mediaPath } from '../scripts/media-tools.mjs';
import { root, runPython } from '../scripts/runtime.mjs';

const skill = path.join(root, '01-拆片建库', 'skills', 'am-sound-template');
const guide = readFileSync(path.join(skill, 'SKILL.md'), 'utf8');
const stemCommand = guide.match(/^python3 (\S*render_stem\.py) /m)[1];

function setup(t) {
  const directory = mkdtempSync(path.join(os.tmpdir(), 'motion stem '));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  const audio = path.join(directory, 'tone.wav');
  const generated = spawnSync(mediaPath('ffmpeg'), ['-v', 'error', '-f', 'lavfi', '-i',
    'aevalsrc=0.25|0.5:s=48000:d=0.1', '-c:a', 'pcm_s24le', audio], { encoding: 'utf8' });
  assert.equal(generated.status, 0, generated.stderr);
  function render(name, cues) {
    const sheet = path.join(directory, name + '.json');
    const wav = path.join(directory, name + '.wav');
    writeFileSync(sheet, JSON.stringify({ fps: 25, frames: 3, cues }));
    const result = runPython(stemCommand, [sheet, wav], { cwd: skill,
      stdio: 'pipe', encoding: 'utf8', env: mediaEnvironment() });
    return { ...result, wav };
  }
  return { render, cue: { file: 'tone.wav', frame: 1, length_ms: 40 } };
}

test('documented stem command pans stereo, preserves timing and reports measured peak', t => {
  const { render, cue } = setup(t);
  for (const [name, pan, left, right] of [
    ['default', undefined, .25, .5], ['center', 0, .25, .5],
    ['left', -1, .375, 0], ['half-right', .5, .125, .4375], ['right', 1, 0, .375],
  ]) {
    const result = render(name, [{ ...cue, pan }]);
    assert.equal(result.status, 0, result.stderr);
    const decoded = spawnSync(mediaPath('ffmpeg'), ['-v', 'error', '-i', result.wav,
      '-f', 'f32le', '-c:a', 'pcm_f32le', 'pipe:1']);
    assert.equal(decoded.status, 0, decoded.stderr.toString());
    const samples = decoded.stdout;
    assert.equal(samples.length, 3 * 1920 * 8);
    for (const [at, values] of [[1919, [0, 0]], [1920, [left, right]], [3840, [0, 0]]]) {
      for (const [channel, value] of values.entries()) {
        assert.ok(Math.abs(samples.readFloatLE(at * 8 + channel * 4) - value) < 1e-6, name);
      }
    }
    const peak = Number(result.stdout.match(/peak: ([-.\d]+) dBFS/)[1]);
    assert.ok(Math.abs(peak - 20 * Math.log10(Math.max(left, right))) < 1e-5);
  }
});

test('stem reports overload before PCM clipping, silence, and invalid pan', t => {
  const { render, cue } = setup(t);
  const loud = render('loud', [cue, cue, cue]);
  assert.equal(loud.status, 0, loud.stderr);
  assert.match(loud.stdout, /peak: 3\.52\d* dBFS/);
  assert.match(loud.stderr, /full scale/);
  const silent = render('silent', []);
  assert.equal(silent.status, 0, silent.stderr);
  assert.match(silent.stdout, /peak: -inf dBFS/);
  const invalid = render('invalid', [{ ...cue, pan: 1.5 }]);
  assert.notEqual(invalid.status, 0);
  assert.match(invalid.stderr, /pan/);
  assert.equal(existsSync(invalid.wav), false);
});
