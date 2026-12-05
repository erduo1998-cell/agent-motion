import { link, mkdir, mkdtemp, realpath, rm, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { launchBrowser } from '../../../scripts/browser.mjs';
import { mediaPath } from '../../../scripts/media-tools.mjs';
import { startServer } from '../../../serve.mjs';

const root=fileURLToPath(new URL('../../../',import.meta.url));
const [entry,output,variant='original']=process.argv.slice(2);
if(!entry||!output||!['original','replacement'].includes(variant)) {
  console.error('用法: node workflows/talk-motion/tools/render.mjs <本仓内的 index.html> <新的 MP4 路径> [original|replacement]');
  process.exit(2);
}
const html=await realpath(path.resolve(entry));
const relative=path.relative(await realpath(root),html);
if(relative.startsWith('..'+path.sep)||relative==='..'||path.isAbsolute(relative)) throw Error('请使用本仓内的场景工程');
const target=path.resolve(output);
if(existsSync(target)||path.extname(target).toLowerCase()!=='.mp4') throw Error('请给出尚未使用的 MP4 路径');
await mkdir(path.dirname(target),{recursive:true});
const tmp=await mkdtemp(path.join(path.dirname(target),'.motion-render-'));
let server,browser;
try {
  const service=await startServer({root,port:0});
  server=service.server;browser=await launchBrowser();
  const page=await browser.newPage();
  await page.goto(service.url+'/'+relative.split(path.sep).map(encodeURIComponent).join('/'));
  const duration=await page.evaluate(async selected=>{
    await window.film.ready;
    window.film.setVariant(selected);
    return window.film.duration;
  },variant);
  if(!(duration>0 && Number.isFinite(duration))) throw Error('场景缺少有效时长');
  const fps=24, count=Math.round(duration*fps);
  if(count<1) throw Error('场景时长不足一帧');
  for(let i=0;i<count;i++){
    const data=await page.evaluate(t=>{
      window.film.renderAt(t);
      return document.querySelector('canvas').toDataURL('image/png').split(',')[1];
    },i/fps);
    await writeFile(path.join(tmp,String(i).padStart(5,'0')+'.png'),Buffer.from(data,'base64'));
  }
  const movie=path.join(tmp,'result.mp4');
  execFileSync(mediaPath('ffmpeg'),['-nostdin','-v','error','-framerate',String(fps),'-i',path.join(tmp,'%05d.png'),'-frames:v',String(count),'-c:v','libx264','-crf','21','-pix_fmt','yuv420p','-map_metadata','-1','-movflags','+faststart',movie]);
  await link(movie,target);
  console.log(`${target} · ${count} 帧 · ${fps} fps`);
} finally {
  try { if(browser) await browser.close(); }
  finally { server?.close(); await rm(tmp,{recursive:true,force:true}); }
}
