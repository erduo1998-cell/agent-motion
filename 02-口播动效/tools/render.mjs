import { link, mkdir, mkdtemp, readFile, realpath, rm, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { launchBrowser } from '../../scripts/browser.mjs';
import { mediaPath } from '../../scripts/media-tools.mjs';
import { startServer } from '../../serve.mjs';

const usage = '用法: node 02-口播动效/tools/render.mjs <仓内场景.html> <新文件.mp4> [original|replacement] [--fps 帧率] [--srt 字幕.srt --cue 序号]';
const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: { fps: { type: 'string' }, srt: { type: 'string' }, cue: { type: 'string' }, help: { type: 'boolean' } },
});
if (values.help) {
  console.log(usage);
  process.exit(0);
}
const [entry, output, variant = 'original'] = positionals;
if (!entry || !output || positionals.length > 3 || !['original', 'replacement'].includes(variant)) throw Error(usage);
if ((values.srt === undefined) !== (values.cue === undefined)) throw Error('--srt 和 --cue 须一起使用');

function frameRate(input) {
  const text = String(input);
  if (!/^(?:\d+(?:\.\d+)?|\d+\/\d+)$/.test(text)) throw Error('fps 须为正数或分数，如 25 或 30000/1001');
  const [numerator, denominator = 1] = text.split('/').map(Number);
  const value = numerator / denominator;
  if (!(value > 0 && Number.isFinite(value))) throw Error('fps 须为有限正数');
  return { text, numerator, denominator, value };
}

function timestampMs(timestamp) {
  const [hours, minutes, seconds, milliseconds] = timestamp.split(/[:,.]/).map(Number);
  return ((hours * 60 + minutes) * 60 + seconds) * 1000 + milliseconds;
}

async function cueRange(file, id) {
  if (!/^\d+$/.test(id)) throw Error('--cue 须使用 SRT 原有的数字序号');
  const contents = (await readFile(file, 'utf8')).replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n').trim();
  const cues = contents.split(/\n[ \t]*\n+/).map(block => block.split('\n'));
  const matches = cues.filter(([number]) => /^\d+$/.test(number.trim()) && Number(number) === Number(id));
  if (matches.length !== 1) throw Error('SRT 中须有且仅有一条字幕使用序号 ' + id);
  const times = /^(\d{2,}:[0-5]\d:[0-5]\d[,.]\d{3})\s*-->\s*(\d{2,}:[0-5]\d:[0-5]\d[,.]\d{3})(?:\s.*)?$/.exec(matches[0][1]?.trim());
  if (!times) throw Error('字幕 ' + id + ' 缺少有效的起止时间');
  const startMs = timestampMs(times[1]);
  const endMs = timestampMs(times[2]);
  if (endMs <= startMs) throw Error('字幕 ' + id + ' 的结束时间须晚于开始时间');
  return { startMs, endMs };
}

const root = await realpath(fileURLToPath(new URL('../../', import.meta.url)));
const html = await realpath(path.resolve(entry));
const relative = path.relative(root, html);
if (relative.startsWith('..' + path.sep) || relative === '..' || path.isAbsolute(relative)) throw Error('请使用本仓内的场景工程');
const target = path.resolve(output);
if (existsSync(target) || path.extname(target).toLowerCase() !== '.mp4') throw Error('请给出尚未使用的 MP4 路径');
const cue = values.srt === undefined ? null : await cueRange(values.srt, values.cue);
const override = values.fps === undefined ? null : frameRate(values.fps);
await mkdir(path.dirname(target), { recursive: true });
const tmp = await mkdtemp(path.join(path.dirname(target), '.motion-render-'));
let server, browser;
try {
  const service = await startServer({ root, port: 0 });
  server = service.server;
  browser = await launchBrowser();
  const page = await browser.newPage();
  await page.goto(service.url + '/' + relative.split(path.sep).map(encodeURIComponent).join('/'));
  await page.waitForFunction(() => Boolean(window.film), null, { timeout: 15000 });
  const scene = await page.evaluate(async selected => {
    const film = window.film;
    await film.ready;
    if (typeof film.renderAt !== 'function') throw Error('页面须提供 window.film.renderAt(seconds)');
    if (typeof film.setVariant === 'function') await film.setVariant(selected);
    else if (selected === 'replacement') throw Error('此页面未提供可替换版本');
    return { duration: film.duration, fps: film.fps };
  }, variant);
  if (!(scene.duration > 0 && Number.isFinite(scene.duration))) throw Error('场景缺少有效时长');
  const fps = override ?? frameRate(scene.fps ?? 24);
  const total = Math.round(scene.duration * fps.value);
  if (!Number.isSafeInteger(total) || total < 1) throw Error('场景帧数无效');
  // An SRT window includes its start and excludes its end on the full movie's frame grid.
  const frameAtOrAfter = ms => Math.ceil(ms * fps.numerator / (1000 * fps.denominator));
  const first = cue ? frameAtOrAfter(cue.startMs) : 0;
  const end = cue ? Math.min(total, frameAtOrAfter(cue.endMs)) : total;
  if (end <= first) throw Error('所选字幕在场景中没有可导出的帧');

  for (let frame = first; frame < end; frame++) {
    const png = await page.evaluate(async seconds => {
      await window.film.renderAt(seconds);
      return document.querySelector('canvas').toDataURL('image/png').split(',')[1];
    }, frame * fps.denominator / fps.numerator);
    await writeFile(path.join(tmp, String(frame - first).padStart(5, '0') + '.png'), Buffer.from(png, 'base64'));
  }
  const movie = path.join(tmp, 'result.mp4');
  execFileSync(mediaPath('ffmpeg'), [
    '-nostdin', '-v', 'error', '-framerate', fps.text, '-i', path.join(tmp, '%05d.png'),
    '-frames:v', String(end - first), '-c:v', 'libx264', '-crf', '21', '-pix_fmt', 'yuv420p',
    '-map_metadata', '-1', '-movflags', '+faststart', movie,
  ]);
  await link(movie, target);
  console.log(`${target} · ${end - first} 帧 · ${fps.text} fps · 原片帧 ${first}–${end - 1}（从 0 起）`);
} finally {
  try { if (browser) await browser.close(); }
  finally { server?.close(); await rm(tmp, { recursive: true, force: true }); }
}
