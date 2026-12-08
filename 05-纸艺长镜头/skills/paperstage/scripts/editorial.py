"""Translate editorial decisions into timed, camera-aware asset assignments."""
from urllib.parse import urlsplit
import math
import re

ROLES=('subject','near','side','far')
VIEWS={
    'subject':'随主折页立起、低机位侧前方近看。底边落地，保持剪影，主光来自左前上方。',
    'near':'平印在近处地纸，掠过时沿透视缩短。俯视素材，负形宽，纸底透出。',
    'side':'侧后独立立片，偏转约15度，低机位看。淡墨、有落地边，两侧留出主物轮廓。',
    'far':'远处独立离地层，偏转约6度。长而低的轮廓，最浅的墨，远近关系交由场景。',
    'left':'主物左侧独立立片，近处三分之四视角，底边落地，右侧给主物留白。',
    'right':'主物右侧独立立片，近处三分之四视角，底边落地，左侧给主物留白。',
    'behind':'主物后方独立立片，略偏侧后，低对比，轮廓须从主物侧边可见。'
}

def required(obj,key,where):
    val=obj.get(key)
    if not isinstance(val,str) or not val.strip():
        raise ValueError(f'{where} 缺少 {key}')
    return val.strip()

def object_fields(obj,allowed,where):
    if not isinstance(obj,dict) or set(obj)-set(allowed):
        raise ValueError(f'{where} 格式或字段不符，请对照内容清单范例')

def story_facts(story):
    object_fields(story,['genre','subject','sources','searchNote','structure'],'story')
    genre=required(story,'genre','story')
    required(story,'subject','story')
    if genre not in ('news','history','explainer','fiction'):
        raise ValueError('story.genre 选择 news、history、explainer 或 fiction')
    sources=story.get('sources',[])
    if not isinstance(sources,list): raise ValueError('story.sources 应为列表')
    registered=set()
    for src in sources:
        object_fields(src,['id','title','date','publisher','locator','observation'],'史料')
        for key in ('id','title','date','publisher','locator','observation'): required(src,key,'史料')
        location=urlsplit(src['locator'])
        if not ((location.scheme in ('https','http') and location.hostname) or
                (src['locator'].startswith('input/') and '..' not in src['locator'].split('/'))):
            raise ValueError('史料 locator 应指向已打开的报道、图说或项目内 input 文件')
        if src['id'] in registered: raise ValueError('重复的史料 ID')
        registered.add(src['id'])
    if genre in ('news','history') and not registered:
        required(story,'searchNote','没有可核实史料，交代查过哪里及缺口')
    return registered

def arrange_from_structure(plan, rows):
    """Transfer the director's whole-narration reading windows to their physical sets."""
    story=plan.get('story')
    if not isinstance(story,dict) or not isinstance(story.get('structure'),list) or not story['structure']:
        raise ValueError('先在 story.structure 写出从开头到结尾的 SRT 叙事结构，再安排场景')
    windows=[]
    next_cue=1
    for block in story['structure']:
        object_fields(block,['cues','purpose','reading','sourceUse','sourceGap'],'story.structure')
        required(block,'purpose','story.structure')
        span=block.get('cues')
        if (not isinstance(span,list) or len(span)!=2 or any(type(n) is not int for n in span)
                or span[0]!=next_cue or not span[0]<=span[1]<=len(rows)):
            raise ValueError('全文结构应按顺序覆盖同版 SRT，每个语义段可跨多条字幕')
        next_cue=span[1]+1
        if 'reading' not in block: continue
        reading=block['reading']
        object_fields(reading,['cues','source','quote','page','purpose','mark'],'story.structure.reading')
        cues=reading.get('cues')
        if (not isinstance(cues,list) or len(cues)!=2 or any(type(n) is not int for n in cues)
                or not span[0]<=cues[0]<=cues[1]<=span[1]):
            raise ValueError('原文时窗只取本语义段实际展开材料的字幕')
        windows.append(reading)
    if next_cue!=len(rows)+1: raise ValueError('全文结构须覆盖最后一条字幕')
    stops=plan.get('stops')
    if not isinstance(stops,list): raise ValueError('需要场景清单')
    for station in stops:
        if not isinstance(station,dict): raise ValueError('场景应为对象')
        evidence=station.get('evidence')
        if isinstance(evidence,dict) and 'readings' in evidence:
            raise ValueError('新片的原文带读统一取自 story.structure，请移除逐站另选的 readings')
    selections=[[] for station in stops]
    for reading in windows:
        first,last=reading['cues']
        owners=[i for i,s in enumerate(stops) if isinstance(s.get('cues'),list) and len(s['cues'])==2
                and all(type(n) is int for n in s['cues']) and s['cues'][0]<=first<=last<=s['cues'][1]]
        if len(owners)!=1:
            raise ValueError(f'字幕 {first}–{last} 正在连续解读同一份材料；将这次带读编进同一个阅读机位')
        selections[owners[0]].append(reading)
    return selections

def stage_choices(plan, rows, master=True, evidenced=False, selective=False, selections=None, timed=False, continuous=False):
    story=plan.get('story')
    source_ids=story_facts(story)
    stops=plan.get('stops')
    if not isinstance(stops,list) or not stops: raise ValueError('需要场景清单')
    base={k:v for k,v in plan.items() if k!='story' and not (evidenced and k=='atmosphere')}
    if continuous and isinstance(base.get('hook'),dict):
        base['hook']={k:v for k,v in base['hook'].items() if k not in ('figures','wings','overview','motif','identity')}
    if timed and isinstance(base.get('hook'),dict):
        base['hook']={k:v for k,v in base['hook'].items() if k not in ('asset','performance')}
    base['stops']=[]
    staging=[]
    for index,page in enumerate(stops,1):
        where=f'场景 {index}'
        if not isinstance(page,dict): raise ValueError(where+' 格式不符')
        extra=('evidence','props','entrances','print','setting') if master else ('evidence','props','entrances')
        if timed: extra+=("performance",)
        if continuous: extra+=("figures","identity")
        core={k:v for k,v in page.items() if k not in extra}
        subject=page.get('subject',{})
        if not isinstance(subject,dict) or subject.get('form') not in ('document','cutout') or 'pieces' in subject or 'part' in subject:
            raise ValueError(where+' 主物用生图纸件；附属道具使用独立 props')
        if master:
            setting=page.get('setting')
            if setting not in ('landscape','desk','room'):
                raise ValueError(where+' 的 setting 需指定侧后景与远景的实际承印面')
            copy=page.get('print')
            if copy is not None or subject['form']=='document':
                if not page.get('caption'):
                    raise ValueError(where+' 的印刷面需指定主字样 caption')
                object_fields(copy,['heading','kicker','footer','source'],where+'.print')
                heading=required(copy,'heading',where+'.print')
                if not any(c.isalpha() for c in heading) or len(heading)>40:
                    raise ValueError(where+' 的纸面标题要能辨认主题，不能只有数字')
                source=required(copy,'source',where+'.print')
                if source not in source_ids and source not in ('srt','user'):
                    raise ValueError(where+' 的纸面信息需要对应的已查来源、SRT 或用户原词')
                if source=='srt' and heading not in ''.join(row[3] for row in rows):
                    raise ValueError(where+' 声明来自字幕的标题必须能在字幕中找到')
                for line in ('kicker','footer'):
                    if not isinstance(copy.get(line,''),str) or len(copy.get(line,''))>60:
                        raise ValueError(where+'.print.'+line+' 应为短字样')
        evidence=page.get('evidence')
        if evidence is not None or story['genre'] in ('news','history'):
            keys=('use','sources','visual')
            if evidenced: keys+=('readings' if selective else 'claims',)
            object_fields(evidence,keys,where+'.evidence')
            required(evidence,'visual',where+'.evidence')
            use=evidence.get('use'); refs=evidence.get('sources')
            if (use not in ('event','context','illustration') or not isinstance(refs,list)
                    or any(not isinstance(r,str) or r not in source_ids for r in refs)
                    or (use!='illustration' and not refs)):
                raise ValueError(where+' 现场/形貌必须指向相应史料，未核实细节只作示意')
        props=page.get('props',[])
        if not isinstance(props,list): raise ValueError(where+'.props 应为列表')
        reserved={page.get(role,{}).get('asset') for role in ROLES if isinstance(page.get(role),dict)}
        slots=set()
        for prop in props:
            object_fields(prop,['asset','motif','slot'],where+'.props')
            asset=required(prop,'asset',where)
            required(prop,'motif',where)
            slot=prop.get('slot')
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',asset) or asset in reserved or asset in ('subject','caption') or slot not in ('left','right','behind') or slot in slots:
                raise ValueError(where+' 配件须有独立 ID 与可用的空间位置')
            reserved.add(asset); slots.add(slot)
        queue=page.get('entrances')
        targets={'subject',*(p['asset'] for p in props)}
        if page.get('caption') and not (master and subject['form']=='document'): targets.add('caption')
        if not isinstance(queue,list) or len(queue)!=len(targets): raise ValueError(where+' 出场顺序须覆盖主物、每件配件和短字')
        times={}
        for n,event in enumerate(queue):
            object_fields(event,['target','cue','offset'],where+'.entrances')
            key=event.get('target'); cue=event.get('cue'); offset=event.get('offset',0)
            span=page.get('cues')
            if (not isinstance(key,str) or key not in targets or key in times or not isinstance(span,list) or len(span)!=2
                    or not all(type(x) is int for x in span) or type(cue) is not int
                    or not 1<=span[0]<=cue<=span[1]<=len(rows) or type(offset) not in (float,int)
                    or not math.isfinite(offset) or offset<0):
                raise ValueError(where+' 入场需指向本段有效字幕及对象')
            start,end=rows[cue-1][1:3]
            at=start/1000+offset
            if at>=end/1000 or (n and at-prev<1/plan.get('fps',30)-1e-8):
                raise ValueError(where+' 各次入场须按顺序落在相应字幕内，至少隔一帧')
            if not n and (key!='subject' or cue!=span[0] or (not timed and offset!=0)):
                raise ValueError(where+' 主体必须随本站起折首先出现')
            times[key]=at
            prev=at
        staging.append(dict(props=props,entrances=times,evidence=evidence))
        if master: staging[-1].update(setting=setting,print=copy)
        if evidenced:
            from evidence import claims_for, readings_for
            sources={s['id']:s for s in story.get('sources',[])}
            if selective:
                selected=None if selections is None else selections[index-1]
                staging[-1]['proofs']=readings_for(page,rows,sources,index,selected,continuous=continuous)
            else:
                staging[-1]['proofs']=claims_for(page,rows,sources,index)
        base['stops'].append(core)
    return base,staging

def art_assignments(board,angles=None):
    jobs={}
    for i,page in enumerate(board['stops'],1):
        features=[(r,page[r]) for r in ROLES]+[(p['slot'],p) for p in page['props']]
        for role,part in features:
            asset=part['asset']
            jobs.setdefault(asset,[]).append(dict(station=i,slot=role,view=VIEWS[role],
                sideOfRoute=page['sideOfRoute'],motif=part['motif'],action=page['action'],
                evidence=page['evidence'],neighbors=[p['asset'] for _,p in features if p['asset']!=asset]))
            if board['format'] in ('paperstage-5.0','paperstage-5.0.1','paperstage-5.1','paperstage-5.2','paperstage-5.3'):
                from art_style import BRIEF
                jobs[asset][-1]['style']=BRIEF
                if page.get('performance'):
                    jobs[asset][-1]['performance']=page['performance']
                    if any(b['kind']=='value' for b in page['performance']):
                        jobs[asset][-1]['dataArt']='主体按其真实外形独立生图，主物留出安静区。开场的数量变化交由实体持续运动。走势小牌另有完整 AI 稿。所有带方向的行情符号统一红涨绿跌，朱红纸材只用在没有方向含义的物件。'
    if board['format'] in ('paperstage-5.1','paperstage-5.2','paperstage-5.3'):
        areas=[(0,board.get('opening',{})),*enumerate(board['stops'],1)]
        from art_style import BRIEF
        for i,area in areas:
            for b in area.get('performance',[]):
                if b['kind']!='value' or not b.get('art'): continue
                design=('完整、正视且满版的微缩纸艺金融或计量印刷品。按本期案例与功能做设计，'
                        '关键读数和单位在上部约六成，走势或图案占下部。画面中所需字样和数据全部由这张图完成。'
                        '变化含起点时按阅读顺序同时设计起点和结果。整幅印面直接贴纸。原始来源另作证据页。'
                        '行情用绿跌红涨。普通数量用中性墨色。印面以外的底脚、镜头光与台面属于摄影棚。')
                jobs.setdefault(b['art'],[]).append(dict(station=i,slot='metric',copy=b['copy'],metric=b['metric'],
                    artDirection=design,style=BRIEF,action=area.get('action',board['title']),
                    view='正面无透视印刷稿，沿实体小牌平贴',neighbors=[area.get('subject',{}).get('asset',area.get('asset'))]))
    if board['format'] in ('paperstage-5.2','paperstage-5.3'):
        from art_style import BRIEF
        def add(item,station,role,view):
            jobs[item['asset']]=[dict(station=station,slot=role,view=view,motif=item['motif'],style=BRIEF)]
        opening=board.get('opening')
        if opening: add(opening,0,'subject',VIEWS['subject'])
        decor=board['openingDecor']
        for i,wing in enumerate(decor.get('wings',[])):
            add(wing,0,'overview',('左','右')[i]+'翼独立淡印，俯拍阅读，实物纸面，与后面各站异形。')
        if (overview:=decor.get('overview')):
            headline=overview['title']
            add(overview['lead'],0,'overview-lead','左侧超大幅浅墨底印。正视平面素材、透明底、进纸纤维；没有字体、外框、背景或预制透视。')
            for item in overview['details']:
                if 'photo' in item:
                    jobs[item['asset']]=[dict(station=0,slot='overview-photo',motif=item['motif'],photo=item['photo'],
                        view='真实资料照片，保留实际拍摄语境，摄影棚统一转为淡印。')]
                else:
                    add(item,0,'overview-detail','底部低对比补充线索。正面平铺的透明线描，无字及预制透视。')
            for item in [overview['lead'],*overview['details']]:
                jobs[item['asset']][0].update(headline=headline,episodeMeaning=overview['summary'],
                    keywords=overview['keywords'])
        for index,area in enumerate([board['openingDecor'],*board['stops']]):
            group=area['figures']
            add(group,index,'figures','无脸哑光深墨色微缩群像，本段特有的姿势、职业轮廓和相互动作。透明底，脚底接地，独立于主物，位于 '+group['slot'])
        for entries in jobs.values():
            for job in entries:
                index=job['station']
                obj=(opening or {}).get('asset') if index==0 else board['stops'][index-1]['subject']['asset']
                if job['slot'] in ('figures','subject','left','right','behind'):
                    job['sharedView']={'hero':obj or board['title'],
                        'direction':'本场人物与主物共用地平线、视高和地面透视。接触家具时，在同一张图同一视角生成接触组合；分开出件的配角与主物同批或以实际主件为参考，脚落地，视线朝向互动对象。'}
                    if angles: job['sharedView']['camera']=angles[index]
    return jobs
