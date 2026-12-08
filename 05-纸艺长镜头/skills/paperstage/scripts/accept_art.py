"""Bind the actual image-generator return, its prompt and a cut-paper asset to one brief."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
import re
import shutil
import subprocess
import tempfile

from editorial import art_assignments
from art_style import BRIEF

IMAGE_TOOLS=('image_gen','generate_image')
BROWSER_TOOL='browser-download'
NATIVE_TOOL='native-return'
MANUAL_TOOL='user-supplied'
DECLARED_TOOLS=(BROWSER_TOOL,NATIVE_TOOL,MANUAL_TOOL)
TOOLS=(*IMAGE_TOOLS,*DECLARED_TOOLS,'source-photo')
IMAGE_EXTENSIONS=('png','jpg','jpeg','webp')
CURRENT_STYLE_FORMATS=('paperstage-5.0','paperstage-5.0.1','paperstage-5.1','paperstage-5.2','paperstage-5.3')
FLOW_PROJECT_PATHS={
    'flow.google.com':r'/project/[A-Za-z0-9_-]{1,128}',
    'labs.google':r'/fx/(?:[A-Za-z-]+/)?(?:tools/)?flow/project/[A-Za-z0-9_-]{1,128}',
}
PRINT_ORIGINS=('host-return',*DECLARED_TOOLS)
AGY_CHAT=re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',re.I)
SKILL=Path(__file__).resolve().parents[1]

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def read_json(path): return json.loads(path.read_text(encoding='utf-8'))

def style_declaration(path,kind='declared-image-input'):
    if not path or not path.is_file():
        raise ValueError('新版分件生图交件需要 --style-reference，指向本次作为图像输入传给模型的风格原图')
    if digest(path)!=BRIEF['sha256']:
        raise ValueError('风格参考与本期派工指定的朱红微缩原图不一致')
    return {'kind':kind,'file':BRIEF['reference'],'sha256':BRIEF['sha256']}

def metric_design(asset,jobs,prompt):
    """Snapshot the director's generated face brief, preserving every printed string."""
    requirements=[]
    for job in jobs:
        if job.get('slot')!='metric': continue
        copy=job.get('copy')
        if (not isinstance(copy,list) or not copy or any(not isinstance(line,str) or not line.strip() for line in copy)
                or not isinstance(job.get('metric'),dict) or not job['metric'] or not job.get('artDirection')):
            raise ValueError('缺少完整读数牌字面、数据或设计要求：'+asset)
        missing=[line for line in copy if line not in prompt]
        if missing: raise ValueError(f'{asset} 实际生图提示词缺少导演指定的字面：'+ '、'.join(missing))
        requirements.append({key:job[key] for key in ('station','copy','metric','artDirection','view','action','neighbors')
                             if key in job})
    return {'asset':asset,'requirements':requirements} if requirements else None

def signature(path):
    with path.open('rb') as f: header=f.read(16)
    if header.startswith(b'\x89PNG\r\n\x1a\n'): return 'png'
    if header.startswith(b'\xff\xd8\xff'): return 'jpg'
    if header[:4]==b'RIFF' and header[8:12]==b'WEBP': return 'webp'
    raise ValueError('给 --source 传 PNG、JPEG 或 WebP 原图')

def derive(raw,out,crop,key):
    if crop is not None and (not isinstance(crop,(list,tuple)) or len(crop)!=4 or any(type(v) is not int for v in crop) or min(crop[:2])<0 or min(crop[2:])<=0):
        raise ValueError('crop 使用 x y width height')
    if key is not None and (not isinstance(key,str) or not re.fullmatch(r'[0-9A-Fa-f]{6}',key)): raise ValueError('key 使用六位 RGB')
    ext=signature(raw)
    if crop or key or ext!='png':
        filters=['format=rgba']
        if crop:
            x,y,w,h=crop
            size=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','csv=p=0:s=x',str(raw)],text=True)
            iw,ih=map(int,size.strip().split('x'))
            if x+w>iw or y+h>ih: raise ValueError('图集裁切超过原图大小')
            filters.append(f'crop={w}:{h}:{x}:{y}')
        if key: filters.append('colorkey=0x'+key+':0.08:0.04')
        subprocess.run(['ffmpeg','-v','error','-i',str(raw),'-frames:v','1','-vf',','.join(filters),str(out)],check=True)
    else: shutil.copyfile(raw,out)

def origin_roots(tool):
    if tool=='image_gen':
        return {'codex':Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')/'generated_images'}
    return {name:Path.home()/'.gemini'/name/'brain' for name in ('antigravity-cli','antigravity')}


def matches_result(path,result_id):
    return path.name==result_id or (
        path.stem==result_id and path.suffix.lower().lstrip('.') in IMAGE_EXTENSIONS)


def host_path(host,relative,tool,result_id):
    if relative.is_absolute() or '..' in relative.parts or not relative.parts:
        return None
    if tool=='generate_image' and (len(relative.parts)!=2 or not AGY_CHAT.fullmatch(relative.parts[0])):
        return None
    root=host.resolve()
    full=(root/relative).resolve()
    if full.is_relative_to(root) and full==root/relative and matches_result(full,result_id):
        return full
    return None


def generator_origin(source,result_id,tool):
    # Only inspect the exact file returned by this call. Never enumerate host chats.
    local=source.resolve()
    for provider,host in origin_roots(tool).items():
        base=host.resolve()
        if not local.is_relative_to(base):
            continue
        relative=local.relative_to(base)
        if host_path(host,relative,tool,result_id):
            return {'kind':'host-return','provider':provider,'file':relative.as_posix()}
    raise ValueError('请传本次生图工具实际返回的原件。通用内置生图工具使用 --tool native-return。')


def photo_origin(jobs):
    return {'kind':'source-photo',**jobs[0]['photo']} if jobs[0]['slot']=='overview-photo' else None


def reported_origin(tool,result_id,provider=None,page_url=None):
    # Receipts describe the handoff. The archive independently binds the exact
    # bytes, without claiming that the image service signed the declaration.
    if (not isinstance(result_id,str) or Path(result_id).name!=result_id or '\\' in result_id
            or any(ord(c)<32 for c in result_id) or Path(result_id).suffix.lower().lstrip('.') not in IMAGE_EXTENSIONS):
        raise ValueError('使用交件原图的文件名及 PNG、JPEG 或 WebP 扩展名')
    if provider is not None and (not isinstance(provider,str) or not 1<=len(provider.strip())<=120
                                 or any(ord(c)<32 for c in provider)):
        raise ValueError('--provider 使用实际生图工具或服务的简短名称')
    if tool==NATIVE_TOOL and not provider: raise ValueError('通用内置生图需要 --provider 工具名')
    origin={'kind':tool,'provider':provider.strip() if provider else 'user','file':result_id}
    if tool==BROWSER_TOOL:
        if not isinstance(page_url,str): raise ValueError('网页生图需要 --page-url 来源项目页')
        page=urlsplit(page_url)
        if page.scheme!='https' or not page.hostname or page.username or page.password:
            raise ValueError('网页生图使用实际 HTTPS 项目页或结果页')
        pattern=FLOW_PROJECT_PATHS.get(page.netloc)
        if pattern:
            project=re.match(pattern+r'(?=/|$)',page.path)
            if not project or project.group().endswith('/new'):
                raise ValueError('网页生图需要 Google Flow 项目网址')
            origin.update(provider='google-flow',page=f'https://{page.netloc}{project.group()}')
        elif provider and provider.strip().casefold()!='google-flow' and page.path.strip('/'):
            origin['page']=f'https://{page.netloc}{page.path}'
        else:
            raise ValueError('其他生图网站需要 --provider 服务名和可定位的页面')
    return origin


def accept(root, asset, source, tool, result_id, prompt, crop=None, key=None, style_reference=None, *, page_url=None, provider=None):
    board=read_json(root/'direction/board.json')
    jobs=art_assignments(board)
    if asset not in jobs: raise ValueError('素材未在本期清单登记：'+asset)
    if tool not in TOOLS or not result_id.strip():
        raise ValueError('需要素材来源及其原文件标识')
    if not source.is_file() or (root/'art').resolve() in source.resolve().parents:
        raise ValueError('请传入场景以外的素材原件')
    if page_url is not None and tool!=BROWSER_TOOL:
        raise ValueError('--page-url 用于网页下载的原图')
    if provider is not None and tool not in DECLARED_TOOLS:
        raise ValueError('--provider 用于通用内置、网页或用户交件')
    photo=photo_origin(jobs[asset])
    if tool=='source-photo':
        if not photo or result_id!=photo['file'] or key is not None:
            raise ValueError('真实照片只能登记在约定的开场资料照位置，且原文件标识必须一致：'+asset)
        if result_id.startswith('input/') and source.resolve()!=(root/result_id).resolve():
            raise ValueError('请直接使用输入目录内的原始照片：'+asset)
        origin=photo
        prompt=photo['caption']
    else:
        if photo or not prompt.strip():
            raise ValueError('资料照片需使用原件登记；生图需保留实际提示词：'+asset)
        if tool in DECLARED_TOOLS:
            if source.name!=result_id or (root/'direction/generated').resolve() in source.resolve().parents:
                raise ValueError('请传入本次工具或用户交付的原件与原文件名：'+asset)
            origin=reported_origin(tool,result_id,provider,page_url)
        else:
            origin=generator_origin(source,result_id,tool)
    design=metric_design(asset,jobs[asset],prompt)
    if design and origin['kind'] not in PRINT_ORIGINS: raise ValueError('读数牌需要本期生成的完整设计稿：'+asset)
    style=None
    if origin['kind'] in DECLARED_TOOLS or (origin['kind']=='host-return' and board['format'] in CURRENT_STYLE_FORMATS):
        mode='requested-image-input' if tool==MANUAL_TOOL else 'declared-image-input'
        style=style_declaration(style_reference,mode)
    ext=signature(source)
    raw_hash=digest(source)
    generated=root/'direction/generated'
    receipts=root/'direction/art-receipts'
    for path in (generated,receipts): path.mkdir(exist_ok=True)
    name=raw_hash+'.'+ext
    with tempfile.TemporaryDirectory(dir=root/'direction') as tmp:
        tmp=Path(tmp)
        raw=tmp/name
        shutil.copyfile(source,raw)
        if digest(raw)!=raw_hash: raise ValueError('读取时源图发生变化')
        out=tmp/'cut.png'
        derive(raw,out,crop,key)
        rec=dict(asset=asset,tool=tool,origin=origin,result=result_id,prompt=prompt,original=name,sha256=digest(out),crop=crop,key=key)
        if tool==MANUAL_TOOL: rec['promptKind']='requested'
        if style: rec['styleReference']=style
        if design: rec['metricDesign']=design
        r=tmp/'receipt.json'
        r.write_text(json.dumps(rec,ensure_ascii=False,indent=2)+'\n', encoding='utf-8')
        os.replace(raw,generated/name)
        os.replace(out,root/'art'/(asset+'.png'))
        os.replace(r,receipts/(asset+'.json'))

def verify_art(root,board,require_origin=False):
    seen=set()
    records={}
    expected_styles={}
    for asset,jobs in art_assignments(board).items():
        path=root/'direction/art-receipts'/(asset+'.json')
        if not path.is_file():
            kind='照片原件' if photo_origin(jobs) else '生图交件'
            raise ValueError(f'{asset} 缺{kind}；请用 accept_art.py 登记')
        rec=read_json(path)
        if (not isinstance(rec,dict) or rec.get('asset')!=asset or rec.get('tool') not in TOOLS
                or not all(isinstance(rec.get(k),str) and rec[k].strip() for k in ('result','prompt','original','sha256'))
                or not re.fullmatch(r'[a-f0-9]{64}\.(png|jpg|webp)',rec['original'])):
            raise ValueError('生图交件记录无效：'+asset)
        origin=rec.get('origin',{})
        if not isinstance(origin,dict) or origin.get('kind') not in (*PRINT_ORIGINS,'source-photo'):
            raise ValueError('缺少受理时的生图来源：'+asset)
        kind=origin['kind']
        if kind==MANUAL_TOOL and rec.get('promptKind')!='requested':
            raise ValueError('用户生图的交件应记录本期所请的提示词：'+asset)
        design=metric_design(asset,jobs,rec['prompt'])
        if design!=rec.get('metricDesign') or (design and kind not in PRINT_ORIGINS):
            raise ValueError('读数牌的生图交件与本期设计要求不符：'+asset)
        if kind in DECLARED_TOOLS or (kind=='host-return' and board['format'] in CURRENT_STYLE_FORMATS):
            mode='requested-image-input' if kind==MANUAL_TOOL else 'declared-image-input'
            if mode not in expected_styles: expected_styles[mode]=style_declaration(SKILL/BRIEF['reference'],mode)
            if rec.get('styleReference')!=expected_styles[mode]:
                raise ValueError('缺少或不符的风格原图输入声明：'+asset)
        photo=photo_origin(jobs)
        if kind=='source-photo':
            if not photo or origin!=photo or rec['tool']!='source-photo' or rec['result']!=photo['file'] or rec.get('key') is not None:
                raise ValueError('开场照片交件与原件登记不一致：'+asset)
            if photo['file'].startswith('input/'):
                original=root/photo['file']
                if not original.is_file() or digest(original)!=Path(rec['original']).stem:
                    raise ValueError('开场本地照片与输入原件不一致：'+asset)
        elif photo:
            raise ValueError('素材来源与开场照片的用途不一致：'+asset)
        elif kind in DECLARED_TOOLS:
            if rec['tool']!=kind or origin!=reported_origin(kind,rec['result'],origin.get('provider'),origin.get('page')):
                raise ValueError('生图交件路径或文件名与登记不一致：'+asset)
        elif rec['tool'] not in IMAGE_TOOLS:
            raise ValueError('内置生图工具与原件登记不一致：'+asset)
        else:
            name=origin.get('file','')
            provider=origin.get('provider','codex')
            host=origin_roots(rec['tool']).get(provider) if isinstance(provider,str) else None
            original=host_path(host,Path(name),rec['tool'],rec['result']) if host and isinstance(name,str) and name else None
            if original is None:
                raise ValueError('生图返回标识、宿主或来源路径不匹配：'+asset)
            if require_origin and not original.is_file():
                raise ValueError('正式导出找不到生图工具返回的源文件：'+asset)
            if original.is_file() and digest(original)!=Path(rec['original']).stem:
                raise ValueError('归档原图与实际工具返回不符：'+asset)
        raw=root/'direction/generated'/rec['original']
        if raw not in seen:
            if not raw.is_file() or digest(raw)!=raw.stem: raise ValueError('生成原图缺失或已变化：'+asset)
            seen.add(raw)
        image=root/'art'/(asset+'.png')
        if not image.is_file() or digest(image)!=rec['sha256']: raise ValueError('登记后素材发生变化：'+asset)
        if rec.get('crop') is None and rec.get('key') is None and raw.suffix=='.png':
            expected=raw.stem
        else:
            with tempfile.TemporaryDirectory() as tmp:
                derived=Path(tmp)/'print.png'
                derive(raw,derived,rec.get('crop'),rec.get('key'))
                expected=digest(derived)
        if expected!=rec['sha256']: raise ValueError('交付素材不能从登记的生图原图得到：'+asset)
        records[asset]=rec
    if board['format'] in ('paperstage-5.2','paperstage-5.3'):
        groups=[list(records)]
        if len({rec['sha256'] for rec in records.values()})!=len(records):
            raise ValueError('全片存在相同的成图；请按本场用途更换独立素材')
    else:
        groups=[]
        for page in [*board['stops'],board.get('opening')]:
            if not page: continue
            layers=([page[key]['asset'] for key in ('subject','near','side','far')]+[p['asset'] for p in page['props']]
                    if 'subject' in page else [page['asset']])
            metric_ids=dict.fromkeys(b['art'] for b in page.get('performance',[]) if b.get('kind')=='value' and b.get('art'))
            if any(asset in layers for asset in metric_ids): raise ValueError('读数牌须使用独立于场内物件的素材 ID')
            groups.append(layers+list(metric_ids))
    for layers in groups:
        for i,asset in enumerate(layers):
            for other in layers[:i]:
                r,s=records[asset],records[other]
                if r['original']!=s['original']: continue
                a,b=r.get('crop'),s.get('crop')
                if not a or not b: raise ValueError(f'{asset} 与 {other} 需用各自的生成元素或不同图集区域')
                x,y,w,h=a; xx,yy,ww,hh=b
                overlap=max(0,min(x+w,xx+ww)-max(x,xx))*max(0,min(y+h,yy+hh)-max(y,yy))
                if overlap>.15*min(w*h,ww*hh):
                    raise ValueError(f'{asset} 与 {other} 取用了重叠的图集元素')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('episode','source'): p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--prompt-file',type=Path,help='actual prompt used by the image generator')
    for key in ('asset','result'): p.add_argument('--'+key,required=True)
    p.add_argument('--tool',choices=TOOLS,default='image_gen')
    p.add_argument('--page-url',help='stable HTTPS page where the original was generated and downloaded')
    p.add_argument('--provider',help='actual native tool or website name for portable receipts')
    p.add_argument('--crop',type=int,nargs=4)
    p.add_argument('--key',help='optional RGB of a solid matte, e.g. FF00FF')
    p.add_argument('--style-reference',type=Path,help='style PNG supplied as image input for this generation')
    args=p.parse_args()
    try:
        accept(args.episode,args.asset,args.source,args.tool,args.result,args.prompt_file.read_text(encoding='utf-8') if args.prompt_file else '',
               args.crop,args.key,args.style_reference,page_url=args.page_url,provider=args.provider)
    except (ValueError,OSError,subprocess.CalledProcessError) as e: p.exit(2,str(e)+'\n')

if __name__=='__main__': main()
