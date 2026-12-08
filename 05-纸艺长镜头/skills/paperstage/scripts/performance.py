"""Bind visible actions, readouts and held readings to words in the original SRT."""
import math
import re
from editorial import object_fields, required

ANCHOR = ('cue', 'word', 'offset')
METRIC = ('mode', 'value', 'unit', 'precision', 'basis', 'source', 'domain','fromValue')
MODES = ('level', 'fall', 'rise', 'below', 'above', 'change')


def anchor(data, span, rows):
    cue = data.get('cue')
    if type(cue) is not int or not span[0] <= cue <= span[1]:
        raise ValueError('表演词点超出本站字幕')
    _, start, end, line = rows[cue-1]
    word = required(data, 'word', '表演词点')
    if word not in line:
        raise ValueError(f'字幕 {cue} 找不到原词 {word}')
    offset = data.get('offset')
    if type(offset) not in (int, float) or not math.isfinite(offset) or not 0 <= offset < (end-start)/1000:
        raise ValueError(f'字幕 {cue} 需填写回听本句所得的词点 offset')
    return start/1000 + offset


def metric(data, sources, spoken):
    object_fields(data, METRIC, '读数')
    mode = data.get('mode')
    value = data.get('value')
    if mode not in MODES or type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError('读数需要有限数值及有效的变化方式')
    if 'fromValue' in data:
        n=data['fromValue']
        if mode not in ('fall','rise') or type(n) not in (float,int) or not math.isfinite(n):
            raise ValueError('起始读数仅用于同单位的完整上升或下降表演')
    if data.get('domain') not in ('market', 'quantity'):
        raise ValueError('读数需区分行情 market 和一般数量 quantity')
    unit = required(data, 'unit', '读数')
    source = required(data, 'source', '读数')
    if source not in sources and source != 'srt':
        raise ValueError('读数的单位和口径需有本期来源')
    if data.get('precision', 'exact') not in ('exact', 'approx', 'over', 'under'):
        raise ValueError('未知读数精度')
    basis = data.get('basis', '')
    if not isinstance(basis, str) or len(basis) > 18 or len(unit) > 12:
        raise ValueError('单位和时间口径须适合印在读数牌上')
    if source == 'srt':
        if unit not in spoken or basis not in spoken:
            raise ValueError('字幕外补足的单位或口径需要已核对的来源')
        values = [float(n.replace(',', '')) * {'万':1e4,'亿':1e8,'':1}[m]
                  for n,m in re.findall(r'(\d[\d,]*(?:\.\d+)?)([万亿]?)', spoken)]
        if abs(value) not in values and not (abs(value)==50 and unit=='%' and
                                             any(w in spoken for w in ('一半','腰斩','半数'))):
            raise ValueError('读数无法由字幕数字还原，中文数词或换算口径可登记来源')
        if 'fromValue' in data and abs(data['fromValue']) not in values:
            raise ValueError('起始数值需来自本段字幕或已核对来源')
    return {**data, 'precision':data.get('precision', 'exact'), 'basis':basis}


def metric_copy(data):
    def number(n):
        return format(n,',.8f').rstrip('0').rstrip('.').replace('-', '−')
    amount = number(data['value'])
    if data['mode']=='change' and data['value']>0: amount='+'+amount
    label={'exact':'','approx':'约','under':'低于','over':'略高于'}[data['precision']]
    action={'above':'突破','below':'跌破'}.get(data['mode'],'')
    unit=data['unit']
    def with_unit(s):
        return s+unit if unit=='%' else s+' '+unit
    parts=[data['basis']]
    if 'fromValue' in data: parts.append(with_unit(number(data['fromValue'])))
    parts.extend([action or label,with_unit(amount)])
    return [part for part in parts if part]


def compile_beats(plan, board, rows):
    sources = {s['id'] for s in plan['story'].get('sources', [])}
    pages = list(zip(plan['stops'], board['stops']))
    for _, out in pages:
        out['begin'] = out['entrances']['subject']
    hook = plan['hook']
    if 'asset' in hook or 'performance' in hook:
        if not isinstance(hook.get('asset'),str) or not hook['asset'].strip():
            raise ValueError('开场动作需要独立的 hook.asset')
        assets = {p[r]['asset'] for p in plan['stops'] for r in ('subject','side','near','far')}
        if board.get('format') not in ('paperstage-5.2','paperstage-5.3') and hook.get('asset') not in assets:
            raise ValueError('开场实体须指向本期已分配的素材 ID')
        opening = dict(asset=hook['asset'],cues=hook['cues'],entrances={'subject':0})
        board['opening'] = opening
        if 'performance' in hook:
            pages.insert(0, (hook, opening))
        else:
            opening['performance'] = []
    elif board.get('format') not in ('paperstage-5.2','paperstage-5.3') and any(b.get('kind')=='value' for b in (plan['stops'][0].get('performance') or []) if isinstance(b,dict)):
        board['opening'] = dict(asset=board['stops'][0]['subject']['asset'], performance=[])
    scene_art={s[role]['asset'] for s in board['stops'] for role in ('subject','near','side','far') if role in s}
    scene_art.update(prop['asset'] for s in board['stops'] for prop in s.get('props',[]))
    print_jobs={}
    for index, (page, out) in enumerate(pages, 1):
        span = out['cues']
        items = page.get('performance')
        if not isinstance(items,list) or not items:
            raise ValueError(f'场景 {index} 缺少 performance，请把应看见的变化绑定到原词')
        beats, moving = [], {}
        targets = out['entrances']
        previous_metric = None
        for item in items:
            object_fields(item, (*ANCHOR,'kind','target','until','through','motion','metric','art','read'), 'performance')
            at = anchor(item, span, rows)
            cue, kind, target = item['cue'], item.get('kind'), item.get('target')
            if kind not in ('reveal','move','hold','value') or not isinstance(target,str):
                raise ValueError('performance 请选择 reveal、move、hold 或 value 并指明对象')
            through = item.get('through',cue)
            if type(through) is not int or not cue <= through <= span[1]:
                raise ValueError('持续表演的字幕范围不符')
            end = at
            if 'until' in item:
                object_fields(item['until'], ANCHOR, '表演落点')
                end = anchor(item['until'],span,rows)
                if end <= at: raise ValueError('表演落点必须晚于起点')
                through = max(through, item['until']['cue'])
            if beats and at < beats[-1]['at']:
                raise ValueError('表演应按口播词点顺序填写')
            beat = dict(kind=kind,target=target,at=at,end=end)
            if kind == 'value':
                if target != 'metric' or 'metric' not in item or 'motion' in item:
                    raise ValueError('读数交给 metric 承印面')
                spoken = ''.join(row[3] for row in rows[cue-1:through])
                data = metric(item['metric'], sources, spoken)
                if data['mode']=='change':
                    trigger=item['word']
                    if (any(w in trigger for w in ('跌','降','减少','腰斩','掉一半')) and data['value']>=0 or
                        any(w in trigger for w in ('涨','增加','增长')) and data['value']<=0):
                        raise ValueError('变化读数的正负号与口播动词不符')
                if data['mode']!='level' and end-at < 1/board['fps']:
                    raise ValueError('变化读数需要起词与落点，留出可见的变化过程')
                if data['mode'] in ('rise','fall'):
                    start_value=data.get('fromValue')
                    if start_value is None:
                        if previous_metric is None or previous_metric['unit']!=data['unit']:
                            raise ValueError('把起点和终点写进同一动作，使用同单位的 fromValue')
                        start_value=previous_metric['value']
                    diff=data['value']-start_value
                    if not (diff>0 if data['mode']=='rise' else diff<0):
                        raise ValueError('数字落点与涨跌方向不符')
                if 'metric' in moving and at<moving['metric']: raise ValueError('两次读数变化重叠')
                moving['metric'] = end
                art=item.get('art')
                if not isinstance(art,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',art) or art in scene_art:
                    raise ValueError('每张读数牌须指定独立的完整 AI 印刷设计稿 art')
                if art in print_jobs and print_jobs[art]!=data:
                    raise ValueError('不同的读数内容必须各有完整成图')
                print_jobs[art]=data
                read=item.get('read',False)
                if type(read) is not bool: raise ValueError('read 为布尔值，只有需要看清牌面才推近')
                beat.update(art=art,copy=metric_copy(data),read=read)
                previous_metric = beat['metric'] = data
            else:
                if 'art' in item or 'read' in item: raise ValueError('完整读数图及近读用在 value 上')
                if target not in targets or at+1e-7 < targets[target] or 'metric' in item:
                    raise ValueError('表演对象必须已经进入本机位')
                if kind=='reveal' and abs(at-targets[target]) > .5/board['fps']:
                    raise ValueError('翻起词点与 entrances 不一致')
                if kind=='move':
                    if item.get('motion') not in ('lift','lower','left','right','open','tilt') or end<=at:
                        raise ValueError('实体动作需指定 motion 和完成词点 until')
                    if at<moving.get(target,0): raise ValueError('同一纸件的两个动作重叠')
                    moving[target]=end
                    beat['motion']=item['motion']
                elif 'motion' in item: raise ValueError('只有 move 使用 motion')
            beats.append(beat)
        if out.get('begin') is not None and beats[0]['at'] < out['begin']-1e-8:
            raise ValueError('词点早于本站翻折，请把前段表演写入 hook 或前一站')
        out['performance']=beats
