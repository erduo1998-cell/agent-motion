"""Bind a director's SRT interpretation to the frozen Paperstage set before assigning art."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import tempfile
import subprocess
import wave

from excerpt import read_srt

SKILL = Path(__file__).resolve().parents[1]
LEGACY_FORMAT = 'paperstage-4.8'
PREVIOUS_FORMAT = 'paperstage-4.9'
REFERENCE_SET_FORMAT = 'paperstage-4.9.1'
FIRST_EVIDENCE_FORMAT = 'paperstage-5.0'
SELECTIVE_FORMAT = 'paperstage-5.0.1'
BEAT_FORMAT = 'paperstage-5.1'
FOLD_FORMAT = 'paperstage-5.2'
FORMAT = 'paperstage-5.3'
LAYERS = ('subject', 'near', 'side', 'far')


def fields(data, allowed, where):
    if not isinstance(data, dict):
        raise ValueError(f'{where} 要填写对象')
    extra = set(data) - set(allowed)
    if extra:
        raise ValueError(f'{where} 不接受这些字段：{", ".join(sorted(extra))}')


def words(data, key, where):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{where} 缺少 {key}')
    return value.strip()


def file_hash(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def cue_range(item, total, where):
    pair = item.get('cues')
    if (not isinstance(pair, list) or len(pair) != 2 or any(type(v) is not int for v in pair)
            or not 1 <= pair[0] <= pair[1] <= total):
        raise ValueError(f'{where}.cues 需要连续字幕序号 [起,止]')
    return pair


def normalized(text):
    return ''.join(c for c in text.casefold() if c.isalnum())


def compile_base(plan, audio, srt):
    rows = read_srt(srt)
    with wave.open(str(audio), 'rb') as f:
        duration = f.getnframes()/f.getframerate()
    if not 0 < duration <= 60 or not rows or rows[-1][2] > math.ceil(duration*1000)+1:
        raise ValueError('配音应为一分钟内的 PCM WAV，SRT 须在同一音频窗口内')
    fields(plan, ('hook', 'stops', 'size', 'fps'), '整期')
    size, fps = plan.get('size', [1920,1080]), plan.get('fps',30)
    if (not isinstance(size,list) or len(size)!=2 or any(type(v) is not int or v<8 or v%2 for v in size)
            or type(fps) is not int or not 1<=fps<=120):
        raise ValueError('画幅需要偶数宽高，帧率需为 1–120 的整数')
    hook = plan.get('hook')
    fields(hook, ('text','cues'), '开场')
    title = words(hook,'text','开场')
    first,last = cue_range(hook,len(rows),'开场')
    def spoken(a,b):
        return ''.join(row[3] for row in rows[a-1:b])
    if first!=1 or not normalized(title) or normalized(title) not in normalized(spoken(1,last)):
        raise ValueError('开场标题取自开头实际 SRT')
    items = plan.get('stops')
    if not isinstance(items,list) or not items:
        raise ValueError('需要至少一处有口播内容与动作的场景')
    result = []
    for i,station in enumerate(items):
        ref = f'场景 {i+1}'
        fields(station, ('cues','meaning','action','actionCue','sideOfRoute','caption',*LAYERS),ref)
        a,b = cue_range(station,len(rows),ref)
        if a!=last+1 and not (i==0 and 1<=a<=last and b>=last):
            raise ValueError(f'{ref} 的字幕与前一段之间有遗漏或重复')
        last=b
        meaning=words(station,'meaning',ref)
        action=words(station,'action',ref)
        cue=station.get('actionCue',a)
        if type(cue) is not int or not a<=cue<=b:
            raise ValueError(f'{ref}.actionCue 必须属于本段')
        caption=station.get('caption','')
        if not isinstance(caption,str) or (caption and (not normalized(caption) or normalized(caption) not in normalized(spoken(a,b)))):
            raise ValueError(f'{ref} 的短字样必须可追溯到本段 SRT')
        side=station.get('sideOfRoute','right' if i%2==0 else 'left')
        if side not in ('left','right'):
            raise ValueError(f'{ref}.sideOfRoute 仅支持 left 或 right')
        layers={}
        for key in LAYERS:
            data=station.get(key)
            fields(data, ('motif','asset','form','motion','part','pieces') if key=='subject' else ('motif','asset'),f'{ref}.{key}')
            motif=words(data,'motif',f'{ref}.{key}')
            asset=words(data,'asset',f'{ref}.{key}')
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',asset):
                raise ValueError(f'{ref}.{key}.asset 需要独立的文件标识')
            layers[key]={'asset':asset,'motif':motif}
            if key=='subject':
                form=data.get('form')
                motion=data.get('motion')
                if form not in ('cutout','document','structure') or motion not in ('open','turn','rise','slide'):
                    raise ValueError(f'{ref}.subject 需指定 form 和 motion')
                layers[key].update(form=form,motion=motion)
                if form=='structure' or 'pieces' in data:
                    pieces=data.get('pieces')
                    if not isinstance(pieces,list) or not pieces:
                        raise ValueError(f'{ref}.subject.pieces 需要真实立体构件')
                    for j,piece in enumerate(pieces):
                        at=f'{ref}.subject.pieces[{j}]'
                        fields(piece,('shape','at','size','yaw','stock'),at)
                        if piece.get('shape') not in ('block','cylinder','ellipsoid','fold') or piece.get('stock','paper') not in ('paper','edge','ink','accent'):
                            raise ValueError(f'{at} 的形体或纸材未登记')
                        for field in ('at','size'):
                            vector=piece.get(field)
                            if (not isinstance(vector,list) or len(vector)!=3 or any(type(v) not in (int,float) or not math.isfinite(v) for v in vector)
                                    or (field=='size' and any(v<=0 or v>4.2 for v in vector))
                                    or (field=='at' and any(abs(v)>3.2 for v in vector))):
                                raise ValueError(f'{at}.{field} 需要位于主体范围内的三维坐标或尺寸')
                        yaw=piece.get('yaw',0)
                        if type(yaw) not in (int,float) or not math.isfinite(yaw) or abs(yaw)>180:
                            raise ValueError(f'{at}.yaw 用 -180 至 180 度')
                    layers[key]['pieces']=pieces
                if 'part' in data:
                    part=data['part']
                    if not isinstance(part,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',part):
                        raise ValueError(f'{ref}.subject.part 需要独立的活动件素材标识')
                    layers[key]['part']=part
        ids=[v['asset'] for v in layers.values()]
        if len(set(ids))!=len(ids) or layers['subject'].get('part') in ids:
            raise ValueError(f'{ref} 的主体、近处地印、侧景、远景和活动件须为独立素材')
        result.append(dict(cues=[a,b],begin=rows[a-1][1]/1000,actionAt=rows[cue-1][1]/1000,
                           meaning=meaning,action=action,sideOfRoute=side,caption=caption,**layers))
    if last!=len(rows):
        raise ValueError('场景须覆盖最后一句口播')
    return dict(format=LEGACY_FORMAT,schema=6,durationSeconds=duration,size=size,fps=fps,title=title,stops=result,
                sources={'voice.wav':file_hash(audio),'narration.srt':file_hash(srt)})


def compile_content(plan,audio,srt,version=FORMAT,*,existing=False):
    from editorial import arrange_from_structure, stage_choices
    if not isinstance(plan,dict): raise ValueError('整期清单应为对象')
    fps=plan.get('fps',30)
    if type(fps) is not int or not 1<=fps<=120: raise ValueError('fps 需要 1–120 的整数')
    rows=read_srt(srt)
    selections=None
    if version in (FORMAT,FOLD_FORMAT,BEAT_FORMAT) or (version==SELECTIVE_FORMAT and (isinstance(plan.get('story'),dict) and 'structure' in plan['story'])):
        selections=arrange_from_structure(plan,rows)
    base,staging=stage_choices(plan,rows,master=version in (FORMAT,FOLD_FORMAT,BEAT_FORMAT,SELECTIVE_FORMAT,FIRST_EVIDENCE_FORMAT,REFERENCE_SET_FORMAT),
                              evidenced=version in (FORMAT,FOLD_FORMAT,BEAT_FORMAT,SELECTIVE_FORMAT,FIRST_EVIDENCE_FORMAT),selective=version in (FORMAT,FOLD_FORMAT,BEAT_FORMAT,SELECTIVE_FORMAT),selections=selections, timed=version in (FORMAT,FOLD_FORMAT,BEAT_FORMAT), continuous=version in (FOLD_FORMAT,FORMAT))
    board=compile_base(base,audio,srt)
    board.update(format=version,story=plan['story'])
    if version in (FORMAT,FOLD_FORMAT,BEAT_FORMAT,SELECTIVE_FORMAT,FIRST_EVIDENCE_FORMAT):
        mode=plan.get('atmosphere','particles' if version in (FOLD_FORMAT,FORMAT) else 'mist')
        if mode not in ('mist','particles'): raise ValueError('全片空气表现选 mist 或 particles')
        board['atmosphere']=mode
    for station,extra in zip(board['stops'],staging): station.update(extra)
    if version in (FORMAT,FOLD_FORMAT,BEAT_FORMAT):
        from performance import compile_beats
        compile_beats(plan,board,rows)
        if version in (FOLD_FORMAT,FORMAT):
            from scene_layout import prepare_layout, source_decisions
            source_decisions(plan['story']['structure'])
            prepare_layout(plan,board,rows)
    return board


def verify_instance(root, audio=None, subtitles=None, final=False, require_origin=False):
    plan=json.loads((root/'direction/content.json').read_text(encoding='utf-8'))
    voice=root/'input/voice.wav'
    srt=root/'input/narration.srt'
    board=json.loads((root/'direction/board.json').read_text(encoding='utf-8'))
    version=board.get('format')
    if version not in (LEGACY_FORMAT,PREVIOUS_FORMAT,REFERENCE_SET_FORMAT,FIRST_EVIDENCE_FORMAT,SELECTIVE_FORMAT,BEAT_FORMAT,FOLD_FORMAT,FORMAT): raise ValueError('未知的工程格式')
    compiled=compile_base(plan,voice,srt) if version==LEGACY_FORMAT else compile_content(plan,voice,srt,version,existing=True)
    if compiled!=board:
        raise ValueError('输入或版图与建片时不符；用正式声字和更新后的 content.json 重新建立片根')
    if (root/'scene.mjs').read_bytes()!=(SKILL/'templates/scene.mjs').read_bytes():
        raise ValueError('本期入口偏离冻结摄影棚')
    if final and (audio is None or subtitles is None or file_hash(audio)!=board['sources']['voice.wav']
                  or file_hash(subtitles)!=board['sources']['narration.srt']):
        raise ValueError('成片必须绑定建片时的同版原声与 SRT')
    if final:
        hashes={}
        for i,station in enumerate(board['stops'],1):
            art=[station[layer]['asset'] for layer in LAYERS]
            if station['subject'].get('part'):
                art.append(station['subject']['part'])
            art.extend(p['asset'] for p in station.get('props',[]))
            art.extend(dict.fromkeys(b['art'] for b in station.get('performance',[]) if b['kind']=='value'))
            for asset in art:
                if asset not in hashes:
                    hashes[asset]=file_hash(root/'art'/(asset+'.png'))
            if len({hashes[id_] for id_ in art})!=len(art):
                raise ValueError(f'场景 {i} 有不同空间位置共用了完全相同的图片')

        if version in (FORMAT,FOLD_FORMAT,BEAT_FORMAT,SELECTIVE_FORMAT,FIRST_EVIDENCE_FORMAT):
            from evidence import verify_proofs
            verify_proofs(root,board)
        if version in (FORMAT,FOLD_FORMAT,BEAT_FORMAT,SELECTIVE_FORMAT,FIRST_EVIDENCE_FORMAT,REFERENCE_SET_FORMAT,PREVIOUS_FORMAT):
            from accept_art import verify_art
            verify_art(root,board,require_origin)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--content',type=Path)
    for name in ('audio','srt','out'):
        p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args()
    try:
        if args.content is None: raise ValueError('新题材需要 --content 与本期声字')
        plan=json.loads(args.content.read_text(encoding='utf-8'))
        board=compile_content(plan,args.audio,args.srt)
        # Use the same route function before assigning art on hosts with Node.
        angles=None
        if shutil.which('node'):
            check=subprocess.run(['node',str(SKILL/'scripts/check-route.mjs')],input=json.dumps(board),
                                 text=True,capture_output=True)
            if check.returncode:
                raise ValueError(check.stderr.strip())
            angles=json.loads(check.stdout)
        if args.out.exists():
            raise ValueError('请指定新的片根，已有工程保留')
        args.out.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
            root=Path(tmp)/'film'
            for name in ('input','direction','art'):
                (root/name).mkdir(parents=True)
            shutil.copyfile(args.audio,root/'input/voice.wav')
            shutil.copyfile(args.srt,root/'input/narration.srt')
            shutil.copyfile(args.content,root/'direction/content.json')
            (root/'direction/board.json').write_text(json.dumps(board,ensure_ascii=False,indent=2)+'\n', encoding='utf-8')
            from editorial import art_assignments
            (root/'direction/art-brief.json').write_text(json.dumps(art_assignments(board,angles),ensure_ascii=False,indent=2)+'\n', encoding='utf-8')
            shutil.copyfile(SKILL/'templates/scene.mjs',root/'scene.mjs')
            verify_instance(root)
            root.rename(args.out)
    except (ValueError, OSError, wave.Error, IndexError) as e:
        p.exit(2,f'Paperstage：{e}\n')
    print(f'{args.out} · {len(board["stops"])} 站，场景清单合格，可以准备独立素材。')


if __name__=='__main__':
    main()
