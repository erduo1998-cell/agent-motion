import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { root } from '../scripts/runtime.mjs';
import { mediaPath } from '../scripts/media-tools.mjs';

const current = '02-口播动效/tools/render.mjs';
const legacy = 'workflows/talk-motion/tools/render.mjs';
const clock = 'tests/fixtures/render-clock.html';
const srt = 'tests/fixtures/render-window.srt';
const options = { cwd: root, windowsHide: true, encoding: 'utf8' };

function metadata(file) {
  const text = execFileSync(mediaPath('ffprobe'), [
    '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=r_frame_rate,nb_frames', '-of', 'json', file,
  ], options);
  return JSON.parse(text).streams[0];
}

function decodedShades(file) {
  return execFileSync(mediaPath('ffmpeg'), [
    '-v', 'error', '-i', file, '-vf', 'scale=1:1,format=gray', '-f', 'rawvideo', 'pipe:1',
  ], { ...options, encoding: null });
}

test('renders only selected SRT frames on the same absolute clock as the full film', () => {
  const dir = mkdtempSync(path.join(os.tmpdir(), 'Agent Motion 字幕-'));
  try {
    const full = path.join(dir, '原片.mp4');
    const partial = path.join(dir, '第二句.mp4');
    execFileSync(process.execPath, [current, clock, full], options);
    assert.deepEqual(metadata(full), { r_frame_rate: '25/1', nb_frames: '25' });
    const result = execFileSync(process.execPath, [legacy, clock, partial, 'replacement', '--srt', srt, '--cue', '2'], options);
    assert.match(result, /3 帧.*6–8/);
    assert.deepEqual(metadata(partial), { r_frame_rate: '25/1', nb_frames: '3' });
    const all = decodedShades(full);
    const slice = decodedShades(partial);
    assert.equal(all.length, 25);
    assert.equal(slice.length, 3);
    for (let i = 0; i < slice.length; i++) {
      const frame = i + 6;
      // Allow rounding by the H.264 / color conversion across the two encodes.
      assert.ok(Math.abs(all[frame] - (15 + frame * 9)) <= 3, 'renderAt must finish before capture');
      assert.ok(Math.abs(slice[i] - all[frame]) <= 2, 'decoded partial frame must match its original frame');
    }


    const tailSrt = path.join(dir, '末句.srt');
    const tail = path.join(dir, '末帧.mp4');
    writeFileSync(tailSrt, '\uFEFF9\r\n00:00:00,950 --> 00:00:01,200\r\n最后一句\r\n');
    const tailResult = execFileSync(process.execPath, [current, clock, tail, '--srt', tailSrt, '--cue', '9'], options);
    assert.match(tailResult, /1 帧.*24–24/);
    assert.deepEqual(metadata(tail), { r_frame_rate: '25/1', nb_frames: '1' });
    const tooShort = spawnSync(process.execPath, [current, clock, path.join(dir, 'empty.mp4'), '--fps', '0.4'], options);
    assert.notEqual(tooShort.status, 0);
    assert.match(tooShort.stderr, /场景帧数无效/);

    const override = path.join(dir, 'fractional.mp4');
    // The reusable smoke scene has no setVariant and declares 12 fps.
    execFileSync(process.execPath, [
      current, 'tests/fixtures/smoke.html', override, '--fps', '30000/1001', '--srt', srt, '--cue', '2',
    ], options);
    assert.deepEqual(metadata(override), { r_frame_rate: '30000/1001', nb_frames: '4' });
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('partial renders reject missing, unknown and ambiguous SRT selections', () => {
  const dir = mkdtempSync(path.join(os.tmpdir(), 'motion-invalid-'));
  try {
    const run = (...args) => spawnSync(process.execPath, [legacy, clock, path.join(dir, 'unused.mp4'), ...args], options);
    const duplicate = path.join(dir, 'duplicate.srt');
    const block = '2\r\n00:00:00,207 --> 00:00:00,360\r\n第二句\r\n';
    writeFileSync(duplicate, '\uFEFF' + block + '\r\n' + block);
    for (const [args, message] of [
      [['--cue', '2'], /须一起使用/],
      [['--srt', srt, '--cue', '99'], /须有且仅有一条字幕/],
      [['--srt', duplicate, '--cue', '2'], /须有且仅有一条字幕/],
      [['--fps', '25/0'], /fps/],
      [['--fps', '0'], /fps/],
      [['--fps', 'Infinity'], /fps/],
    ]) {
      const result = run(...args);
      assert.notEqual(result.status, 0);
      assert.match(result.stderr, message);
    }
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
