"""Bind factual narration to independently captured original documents."""
import hashlib
import json
from pathlib import Path


def claims_for(page, rows, sources, index):
    evidence = page.get('evidence') or {}
    claims = evidence.get('claims')
    if not isinstance(claims, list) or not claims:
        raise ValueError(f'场景 {index} 需要按字幕判断哪些句子有原文可证')
    start, end = page['cues']
    if not (type(start) is int and type(end) is int and 1 <= start <= end <= len(rows)):
        raise ValueError('证据段需要有效字幕范围')
    next_cue = start
    proofs = []
    for n, claim in enumerate(claims, 1):
        if not isinstance(claim, dict) or set(claim)-{'cues','kind','source','quote','cue','page','reason'}:
            raise ValueError('原文判断字段无效')
        bounds = claim.get('cues')
        if (not isinstance(bounds, list) or len(bounds) != 2 or not all(type(x) is int for x in bounds)
                or bounds[0] != next_cue or not bounds[0] <= bounds[1] <= end):
            raise ValueError('每句字幕需要连续的证据判断')
        next_cue = bounds[1]+1
        if claim.get('kind') in ('interpretation','unverified'):
            if not isinstance(claim.get('reason'), str) or not claim['reason'].strip():
                raise ValueError('解释或未核实的句子要写明依据边界')
            if any(k in claim for k in ('quote','source','page','cue')):
                raise ValueError('有可展示的原文时请选 documented')
            continue
        if claim.get('kind') != 'documented':
            raise ValueError('判断选 documented、interpretation 或 unverified')
        source = sources.get(claim.get('source'))
        quote = claim.get('quote')
        cue = claim.get('cue', bounds[0])
        if (not source or not isinstance(quote,str) or not quote.strip() or type(cue) is not int
                or not bounds[0] <= cue <= bounds[1]):
            raise ValueError('实证句必须关联真实来源、原文逐字摘句及本段词点')
        page_number = claim.get('page')
        if page_number is not None and (type(page_number) is not int or page_number < 1):
            raise ValueError('原文页码从 1 开始')
        proofs.append(dict(id=f's{index}-c{n}', source=source['id'], url=source['locator'],
                           publisher=source['publisher'], date=source['date'], quote=quote.strip(), page=page_number,
                           at=rows[cue-1][1]/1000))
    if next_cue != end+1 or (evidence.get('use')=='event' and not proofs):
        raise ValueError('现场实证须有对应原文；字幕不得遗漏')
    return proofs


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def readings_for(page, rows, sources, index, readings=None, *, continuous=False):
    """Only passages the director has explicitly selected get a space on the set."""
    if readings is None: readings=(page.get('evidence') or {}).get('readings',[])
    if not isinstance(readings,list):
        raise ValueError('readings 仅列需要观众阅读原文的时窗')
    proofs=[]
    if not readings:
        return proofs
    start,end=page['cues']
    previous=start-1
    fields={'cues','source','quote','page','purpose'}
    if continuous:
        fields.add('mark')
    for n,reading in enumerate(readings,1):
        if not isinstance(reading,dict) or set(reading)-fields:
            raise ValueError('原文带读字段无效')
        bounds=reading.get('cues')
        if (not isinstance(bounds,list) or len(bounds)!=2 or any(type(x) is not int for x in bounds)
                or not 1<=start<=bounds[0]<=bounds[1]<=end<=len(rows) or bounds[0]<=previous):
            raise ValueError('只填写本站内实际解读正文的字幕范围，带读时窗不可重叠')
        source_id=reading.get('source')
        source=sources.get(source_id) if isinstance(source_id,str) else None
        quote=reading.get('quote')
        purpose=reading.get('purpose')
        if not source or not isinstance(quote,str) or not quote.strip() or not isinstance(purpose,str) or not purpose.strip():
            raise ValueError('带读需要真实来源、原文逐字摘句，以及这段原话说明了什么')
        number=reading.get('page')
        if number is not None and (type(number) is not int or number<1):
            raise ValueError('PDF 页码从 1 开始')
        proof=dict(id=f's{index}-c{n}',source=source_id,url=source['locator'],publisher=source['publisher'],
                   date=source['date'],quote=quote.strip(),page=number,
                   at=rows[bounds[0]-1][1]/1000,until=rows[bounds[1]-1][2]/1000)
        if 'mark' in reading:
            from editorial import object_fields
            from performance import ANCHOR, anchor
            mark=reading['mark']
            object_fields(mark,ANCHOR,'reading.mark')
            proof['markAt']=anchor(mark,bounds,rows)
            # The marker sweeps for .68 seconds. Hold the completed quote on paper too.
            if proof['until']-proof['markAt']<1.0-1e-9:
                raise ValueError('原文标黄词点后至少留 1 秒，让高亮划完并读到完整引文')
        proofs.append(proof)
        previous=bounds[1]
    return proofs


def verify_proofs(root, board):
    for station in board['stops']:
        for proof in station.get('proofs',[]):
            folder = root/'evidence'/proof['id']
            manifest = folder/'capture.json'
            if not manifest.is_file():
                raise ValueError('缺少原文截图与标注 '+proof['id']+'，先运行 capture_evidence.py')
            rec = json.loads(manifest.read_text(encoding='utf-8'))
            if any(rec.get(k)!=proof[k] for k in ('url','quote','id','page')):
                raise ValueError('原文截图与本句来源不符 '+proof['id'])
            raw = {'pdf':'source.pdf','html':'viewport.png'}.get(rec.get('kind'))
            if not raw or digest(folder/raw)!=rec.get('originalSha') or digest(folder/'excerpt.png')!=rec.get('excerptSha'):
                raise ValueError('原文或其截图发生变化 '+proof['id'])
            if not rec.get('marks') or any(len(r)!=4 or not all(isinstance(x,(int,float)) and 0<=x<=1 for x in r)
                    or min(r[2:])<=0 or r[0]+r[2]>1.001 or r[1]+r[3]>1.001 for r in rec['marks']):
                raise ValueError('标注必须落在原文截图内 '+proof['id'])
