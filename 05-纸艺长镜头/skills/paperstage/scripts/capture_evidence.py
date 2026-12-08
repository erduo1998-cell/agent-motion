"""Capture a real public PDF or web passage, with highlight positions in the unmodified screenshot."""
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from evidence import digest


def pdf_passage(pdf, quote, page_number, out):
    xml = subprocess.check_output(['pdftotext','-bbox-layout',str(pdf),'-'])
    pages = ET.fromstring(xml).findall('.//{*}page')
    norm = lambda s: ''.join(c for c in s.casefold() if c.isalnum())
    needle = norm(quote)
    if not needle:
        raise ValueError('原文为空')
    for number, page in enumerate(pages,1):
        if page_number and number!=page_number: continue
        entries, joined, cursor = [], [], 0
        for line in page.findall('.//{*}line'):
            for word in line.findall('{*}word'):
                text = norm(word.text or '')
                entries.append((cursor,cursor+len(text),line,word.attrib))
                cursor += len(text)
                joined.append(text)
        text = ''.join(joined)
        begin = text.find(needle)
        if begin<0: continue
        regions = {}
        for start,stop,line,a in entries:
            if stop<=begin or start>=begin+len(needle): continue
            x,y,X,Y=[float(a[k])*2 for k in ('xMin','yMin','xMax','yMax')]
            prior = regions.get(line,(x,y,X,Y))
            regions[line]=(min(prior[0],x),min(prior[1],y),max(prior[2],X),max(prior[3],Y))
        subprocess.run(['pdftoppm','-f',str(number),'-l',str(number),'-r','144','-png','-singlefile',
                        str(pdf),str(out/'viewport')],check=True,stdout=subprocess.DEVNULL)
        return number, list(regions.values())
    raise ValueError('原始 PDF 中找不到这段原话，请检查页码和摘句')


WEB_RANGE = r"""({quote,selector})=>{
 const norm=s=>s.replace(/\s+/gu,' ').trim();
 const wanted=norm(quote);
 const nodes=selector?[document.querySelector(selector)]:Array.from(document.querySelectorAll('p,li,td,tr,h1,h2,h3,h4,blockquote,figcaption,article,main,body'));
 const block=nodes.filter(n=>n && n.getClientRects().length && norm(n.innerText).includes(wanted)).sort((a,b)=>a.innerText.length-b.innerText.length)[0];
 if(!block)throw Error('网页正文中找不到原话；核对页面、选区和引文。');
 const walk=document.createTreeWalker(block,NodeFilter.SHOW_TEXT), map=[], chars=[];
 for(let n=walk.nextNode();n;n=walk.nextNode()){
   for(let i=0;i<n.length;i++){
     const c=n.data[i];if(/\s/u.test(c))continue; chars.push(c);map.push([n,i]);
   }
 }
 const pattern=quote.replace(/\s/gu,''),p=chars.join('').indexOf(pattern);
 if(p<0 || !pattern)throw Error('无法定位原文字符');
 const [s,a]=map[p],[e,b]=map[p+pattern.length-1];
 const r=document.createRange();r.setStart(s,a);r.setEnd(e,b+1);
 const mid=r.getBoundingClientRect();scrollBy({top:mid.top+mid.height/2-innerHeight/2,behavior:'instant'});
 return [...r.getClientRects()].filter(b=>b.width>0 && b.height>0).map(b=>[b.left,b.top,b.right,b.bottom]);
}"""


def capture(episode, proof, selector=None, local=None):
    source=proof['url']
    dest=episode/'evidence'/proof['id']
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists(): raise ValueError('已有该句截图，如需重新取证请在新片根运行')
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        out=Path(scratch)/'capture'
        out.mkdir()
        pdf=out/'source.pdf'
        is_pdf=proof['page'] is not None or source.lower().split('?')[0].endswith('.pdf')
        if local and not (source.startswith('input/') and local.resolve().is_relative_to(episode.resolve()/'input')
                          and local.resolve()==(episode/source).resolve() and is_pdf):
            raise ValueError('本地 PDF 必须是本片 input 中登记的原件')
        if not local and not source.startswith(('https://','http://')):
            raise ValueError('需要真实公开 URL 或明确指定的本片原始 PDF')
        if is_pdf:
            if local: shutil.copyfile(local,pdf)
            else: subprocess.run(['curl','-fsSL','--proto','=http,https','--proto-redir','=http,https','--max-time','60',source,'-o',str(pdf)],check=True)
            number,rects=pdf_passage(pdf,proof['quote'],proof['page'],out)
            raw=pdf
        else:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel='chrome')
                tab=browser.new_page(viewport={'width':1280,'height':800},device_scale_factor=1)
                res=tab.goto(source,wait_until='domcontentloaded',timeout=60000)
                if not res or res.status>=400: raise ValueError('网页拒绝访问，请换可核实的原始来源')
                tab.evaluate('document.fonts.ready')
                rects=tab.evaluate(WEB_RANGE,dict(quote=proof['quote'],selector=selector))
                tab.screenshot(path=out/'viewport.png',animations='disabled')
                browser.close()
            number=None;raw=out/'viewport.png'
        dims=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height',
            '-of','csv=p=0:s=x',str(out/'viewport.png')],text=True)
        width,height=map(int,dims.strip().split('x'))
        if not rects or any(x<-.5 or y<-.5 or X>width+.5 or Y>height+.5 for x,y,X,Y in rects):
            raise ValueError('引文超出截图，选同一屏内更短的原句')
        line=max(y1-y0 for _,y0,_,y1 in rects)
        x=max(0,math.floor(min(r[0] for r in rects)-line*1.25))
        y=max(0,math.floor(min(r[1] for r in rects)-line*1.35))
        w=min(width,math.ceil(max(r[2] for r in rects)+line*1.25))-x
        h=min(height,math.ceil(max(r[3] for r in rects)+line*1.35))-y
        # The excerpt pixels remain untouched. Highlight these coordinates in the scene.
        subprocess.run(['ffmpeg','-v','error','-i',str(out/'viewport.png'),'-vf',f'crop={w}:{h}:{x}:{y}',
                        '-frames:v','1',str(out/'excerpt.png')],check=True)
        rec={k:proof[k] for k in ('id','url','quote','page')}
        rec.update(kind='pdf' if is_pdf else 'html',capturedPage=number,originalSha=digest(raw),
                   excerptSha=digest(out/'excerpt.png'),crop=[x,y,w,h],
                   marks=[[max(0,(x0-x)/w),max(0,(y0-y)/h),(x1-x0)/w,(y1-y0)/h] for x0,y0,x1,y1 in rects])
        (out/'capture.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2)+'\n', encoding='utf-8')
        out.rename(dest)
    return dest


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--episode',type=Path,required=True)
    parser.add_argument('--id',required=True)
    parser.add_argument('--selector',help='optional CSS selector for a passage occurring more than once')
    parser.add_argument('--original',type=Path,help='registered local PDF in the episode input directory')
    args=parser.parse_args()
    board=json.loads((args.episode/'direction/board.json').read_text(encoding='utf-8'))
    proofs={p['id']:p for s in board['stops'] for p in s.get('proofs',[])}
    if args.id not in proofs: parser.error('未登记的实证句 ID')
    try: print(capture(args.episode,proofs[args.id],args.selector,args.original))
    except (OSError,ValueError,subprocess.CalledProcessError) as e: parser.exit(2,str(e)+'\n')
