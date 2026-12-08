"""Allocate each photographed print once and keep source wording tied to its passage."""
import re
from urllib.parse import urlsplit
from editorial import object_fields, required
from performance import anchor

ROLES = ('subject','near','side','far')


def asset_id(item, where):
    value = required(item,'asset',where)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', value):
        raise ValueError(where+' 需要独立的素材 ID')
    return value


def source_decisions(structure):
    for block in structure:
        role=block.get('sourceUse')
        if role not in ('scene','context','statement'):
            raise ValueError('story.structure.sourceUse 要区分场面、背景与正在讲解的可归属陈述')
        gap=block.get('sourceGap')
        if gap is not None and (not isinstance(gap,str) or not gap.strip() or 'reading' in block):
            raise ValueError('无法对上原话时写清 sourceGap；已选原文的段落请删除这个缺口')
        if role!='statement' and (block.get('reading') or gap):
            raise ValueError('选了 reading 或 sourceGap 的段落需明确登记为 statement')
        if role=='statement' and not block.get('reading') and not gap:
            raise ValueError('口播正在转述某方的具体回应，请提供真实 reading 或说明未能证实的内容')


def opening_overview(plan,rows):
    info=plan['hook'].get('overview')
    object_fields(info,('title','subtitle','summary','keywords','lead','details'),'hook.overview')
    title=required(info,'title','开场总标题')
    summary=required(info,'summary','开场全段结论')
    subtitle=required(info,'subtitle','开场副题') if 'subtitle' in info else None
    if subtitle and (len(subtitle)>24 or any(c in subtitle for c in '\r\n')):
        raise ValueError('开场副题须是一行短语')
    if len(title)>28 or title.strip()==plan['hook']['text'].strip():
        raise ValueError('开场总标题需要概括整段事件，使用简短且有别于口播钩子的字样')
    keywords=info.get('keywords')
    if not isinstance(keywords,list) or not 1<=len(keywords)<=3:
        raise ValueError('开场关键词需选 1 至 3 条整段叙事线索')
    anchors=[]
    for hint in keywords:
        object_fields(hint,('text','cue'),'开场线索')
        value=required(hint,'text','开场线索')
        cue=hint.get('cue')
        if len(value)>16 or any(c in value for c in '\r\n') or type(cue) is not int or not 1<=cue<=len(rows):
            raise ValueError('开场关键词须是短语，并引用这条线索在全文的字幕序号')
        anchors.append(dict(text=value,cue=cue))
    if len({x['text'] for x in anchors})!=len(anchors):
        raise ValueError('开场线索应对应不同内容')
    lead=info.get('lead')
    object_fields(lead,('asset','motif'),'开场大图')
    asset_id(lead,'开场大图')
    required(lead,'motif','开场大图')
    details=info.get('details',[])
    if not isinstance(details,list) or len(details)>2:
        raise ValueError('开场底部最多两件轻淡的资料或图案')
    sources={item['id'] for item in plan['story'].get('sources',[])}
    for item in details:
        object_fields(item,('asset','motif','photo'),'开场底部印花')
        asset_id(item,'开场底部印花')
        required(item,'motif','开场底部印花')
        if 'photo' not in item: continue
        photo=item['photo']
        object_fields(photo,('source','file','caption','credit','rights'),'开场资料照片')
        for field in ('source','file','caption','credit','rights'):
            required(photo,field,'开场资料照片')
        location=urlsplit(photo['file'])
        if photo['source'] not in sources or not (
                (location.scheme=='https' and location.hostname) or
                (photo['file'].startswith('input/') and '..' not in photo['file'].split('/'))):
            raise ValueError('开场资料照片需要已登记的图说来源和真实图像原文件路径')
    if any(c in title for c in '\r\n'):
        raise ValueError('开场总标题须是一行短标题')
    return dict(title=title,subtitle=subtitle,summary=summary,keywords=anchors,lead=lead,details=details)


def prepare_layout(plan,board,rows):
    hook=plan['hook']
    def figure(area,span):
        item=area.get('figures')
        object_fields(item,('asset','motif','slot','cue','offset','word'),'figures')
        asset_id(item,'figures')
        required(item,'motif','figures')
        if item.get('slot') not in ('left','right','behind'):
            raise ValueError('figures.slot 选择 left、right 或 behind')
        return {k:item[k] for k in ('asset','motif','slot')} | {'at':anchor(item,span,rows)}

    decor=dict(figures=figure(hook,hook['cues']))
    if board['format']=='paperstage-5.3':
        if 'wings' in hook: raise ValueError('开场改用 hook.overview 的整期纸面版图')
        decor['overview']=opening_overview(plan,rows)
        prints=[decor['overview']['lead'],*decor['overview']['details']]
    else:
        wings=hook.get('wings')
        if not isinstance(wings,list) or len(wings)!=2:
            raise ValueError('开场两翼分别提供一张专用题材印花 hook.wings')
        for w in wings:
            object_fields(w,('asset','motif'),'hook.wings')
            asset_id(w,'开场印花')
            required(w,'motif','开场印花')
        decor['wings']=prints=wings
    board['openingDecor']=decor
    identities=set()
    def unique_identity(value):
        tag=re.sub(r'[\W_]+','',value.casefold())
        if not tag or tag in identities:
            raise ValueError('开场与阅读站的主视觉造型重复：'+value+'；请选择不同的叙事物件')
        identities.add(tag)
    if 'asset' in hook:
        asset_id(hook,'开场主体')
        board['opening']['motif']=required(hook,'motif','开场主体')
        unique_identity(required(hook,'identity','开场主体'))
    for page,station in zip(plan['stops'],board['stops']):
        station['figures']=figure(page,station['cues'])
        if station['figures']['at']<station['begin']:
            raise ValueError('人物动作的词点需在该站主体起折后或同一刻')
        unique_identity(required(page,'identity','主视觉'))
    all_ids=[]
    if 'opening' in board: all_ids.append(board['opening']['asset'])
    all_ids.extend(w['asset'] for w in prints)
    all_ids.append(board['openingDecor']['figures']['asset'])
    for station in board['stops']:
        all_ids.extend(station[k]['asset'] for k in ROLES)
        if station['subject'].get('part'): all_ids.append(station['subject']['part'])
        all_ids.extend(p['asset'] for p in station.get('props',[]))
        all_ids.append(station['figures']['asset'])
    for area in [board.get('opening',{}),*board['stops']]:
        all_ids.extend(b['art'] for b in area.get('performance',[]) if b['kind']=='value')
    used=set()
    for asset in all_ids:
        if asset in used: raise ValueError('全片同一素材只能占一个实体位置：'+asset)
        used.add(asset)
