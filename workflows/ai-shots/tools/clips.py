"""Compile a frozen board; submit once; resume the original provider job."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import h3_service as service

PACK=Path(__file__).resolve().parents[1]
def encoded(data):
    return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def summarize(row):
    return {k:row[k] for k in ('shot','fingerprint','provider','state','remote','start_ms','end_ms','file_sha256')}

def get(db,shot):
    row=db.execute('SELECT * FROM jobs WHERE shot=?',(shot,)).fetchone()
    if row is None:
        raise ValueError('Compile this shot in the same work directory first.')
    return row

def compile_board(db,board_file):
    if board_file.name!='storyboard.json':
        raise ValueError('Pass the frozen storyboard.json from the board stage.')
    folder=board_file.parent
    subprocess.run([sys.executable,str(PACK/'skills/am-board-inserts/scripts/board.py'),'verify',str(folder)],check=True,stdout=subprocess.DEVNULL)
    board_bytes=board_file.read_bytes()
    board_hash=sha(board_bytes)
    board=json.loads(board_bytes)
    plan_bytes=(folder/'plan.json').read_bytes()
    if sha(plan_bytes)!=board['plan']['sha256']:
        raise ValueError('Board belongs to a different plan.')
    plan=json.loads(plan_bytes)
    subprocess.run([sys.executable,str(PACK/'skills/am-plan-inserts/scripts/check_plan.py'),
                    str(folder/'plan.json'),'--srt',str(folder/plan['source']['file'])],check=True,stdout=subprocess.DEVNULL)
    ratio=plan['visual_lock']['aspect']
    if ratio not in {'21:9','16:9','4:3','1:1','3:4','9:16'}:
        raise ValueError('H3 requires a supported aspect ratio.')
    result=[]
    with db:
        for shot in board['units']:
            name=shot['id']
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}',name):
                raise ValueError('Invalid shot identifier.')
            anchors=shot['anchors']
            times=', '.join(f"{a['offset_ms']/1000:g}s" for a in anchors)
            guidance=f'Use the reference images in order around {times}. The times guide the action approximately.'
            text=(f"integrated_multimodal_description: {shot['prompt']}\n{guidance}\n\n"
                  'overall_soundscape: Only sounds from visible actions; no speech or vocals.\n\nnon_diegetic_music: N/A')
            content=[{'type':'text','text':text}]
            for anchor in anchors:
                img=(folder/anchor['file']).read_bytes()
                if sha(img)!=anchor['sha256']:
                    raise ValueError('Reference image changed during compilation.')
                mime='image/png' if img.startswith(b'\x89PNG\r\n\x1a\n') else 'image/jpeg'
                uri='data:'+mime+';base64,'+base64.b64encode(img).decode('ascii')
                content.append({'type':'image_url','image_url':{'url':uri},'role':'reference_image'})
            duration=(shot['end_ms']-shot['start_ms']+999)//1000
            payload=encoded(dict(model='MiniMax-H3',content=content,resolution='768P',duration=duration,ratio=ratio))
            if len(payload)>50*1024*1024:
                raise ValueError('Compiled request exceeds 50 MiB.')
            fingerprint=sha(encoded([board_hash, name, shot['start_ms'], shot['end_ms'], shot['cue_ids'], sha(payload)]))
            existing=db.execute('SELECT fingerprint FROM jobs WHERE shot=?',(name,)).fetchone()
            if existing and existing[0]!=fingerprint:
                raise ValueError(f'{name} changed. Use a new version directory and keep the prior receipt.')
            db.execute('INSERT OR IGNORE INTO jobs (shot,fingerprint,provider,state,start_ms,end_ms,payload) VALUES (?,?,?, ?,?,?,?)',
                       (name,fingerprint,'H3/DMC','ready',shot['start_ms'],shot['end_ms'],payload))
            result.append(summarize(get(db,name)))
    return result

def submit(db,a):
    row=get(db,a.shot)
    if row['fingerprint']!=a.approve:
        raise ValueError('Approval must match this compiled shot fingerprint.')
    if row['state']!='ready':
        return summarize(row)
    cost=service.estimate(json.loads(row['payload']))
    if cost>service.amount(a.max_cost):
        raise ValueError(f'Live estimate {cost} exceeds the approved maximum.')
    # Commit the reservation before the only POST. A crash here leaves an unknown
    # result, even if the server had not yet received the request.
    with db:
        db.execute('BEGIN IMMEDIATE')
        if get(db,a.shot)['state']!='ready':
            return summarize(get(db,a.shot))
        active=db.execute("SELECT COUNT(*) FROM jobs WHERE state IN ('submission_unknown','submitted','queued','pending','running','processing')").fetchone()[0]
        if active>=2:
            raise ValueError('Two jobs are in flight. Poll or reconcile their original receipts before submitting more.')
        won=db.execute("UPDATE jobs SET state='submission_unknown' WHERE shot=? AND state='ready'",(a.shot,)).rowcount
    if not won:
        return summarize(get(db,a.shot))
    response=service.api('POST','/v2/video_generation',row['payload'])
    remote=service.remote_id(response)
    if not remote:
        raise ValueError('Submission outcome unknown. Reconcile the original job at the provider.')
    with db:
        db.execute("UPDATE jobs SET remote=?,state='submitted' WHERE shot=? AND remote IS NULL",(remote,a.shot))
        if get(db,a.shot)['remote']!=remote:
            raise ValueError('Provider receipt conflicts with the recorded recovery ID.')
    return summarize(get(db,a.shot))

def poll(db,a):
    row=get(db,a.shot)
    if not row['remote']:
        raise ValueError('No original task ID. Check the provider account, then recover the matching ID.')
    task=service.status(row['remote'])
    state=str(task.get('status','')).lower()
    task['status']=state
    if state not in ('queued','pending','running','processing','succeeded','failed','canceled','cancelled','expired'):
        raise ValueError('Unrecognized provider status; preserve the job and check again later.')
    with db:
        db.execute("UPDATE jobs SET state=? WHERE shot=? AND state!='downloaded'",(state,a.shot))
    return task

def recover(db,a):
    row=get(db,a.shot)
    if row['fingerprint']!=a.approve or not a.task_id.strip():
        raise ValueError('Confirm the shot fingerprint and the original provider ID.')
    if row['remote'] and row['remote']!=a.task_id:
        raise ValueError('This shot already has a different provider ID.')
    service.status(a.task_id)
    with db:
        db.execute("UPDATE jobs SET remote=?,state='submitted' WHERE shot=? AND remote IS NULL",(a.task_id,a.shot))
        if get(db,a.shot)['remote']!=a.task_id:
            raise ValueError('Concurrent recovery supplied a different ID.')
    return summarize(get(db,a.shot))

def media_info(path):
    cmd=['ffprobe','-v','error','-protocol_whitelist','file','-format_whitelist','mov',
         '-select_streams','v:0','-count_frames','-show_entries','stream=width,height,nb_read_frames,duration:format=duration',
         '-of','json',str(path)]
    output=json.loads(subprocess.check_output(cmd,stderr=subprocess.DEVNULL))
    streams=output.get('streams',[])
    if not streams or int(streams[0].get('nb_read_frames','0'))<1 or float(output['format']['duration'])<=0:
        raise ValueError('Downloaded file has no readable video frames.')
    audio=subprocess.check_output(['ffprobe','-v','error','-protocol_whitelist','file','-format_whitelist','mov',
                                   '-select_streams','a:0','-show_entries','stream=index','-of','csv=p=0',str(path)])
    output['has_audio']=bool(audio.strip())
    return output

def file_hash(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()

def fetch(db,a):
    row=get(db,a.shot)
    output=a.work/(a.shot+'.mp4')
    if output.exists():
        if not row['file_sha256'] or row['file_sha256']!=file_hash(output):
            raise ValueError('Existing media does not match its receipt.')
        info=media_info(output)
    else:
        task=poll(db,a)
        if task.get('status')!='succeeded':
            return summarize(get(db,a.shot))
        url=task.get('content',{}).get('url')
        if not isinstance(url,str) or not url:
            raise ValueError('Completed provider job is missing its media URL.')
        with tempfile.TemporaryDirectory(dir=a.work) as folder:
            part=Path(folder)/'part.mp4'
            service.download(url,part)
            info=media_info(part)
            digest=file_hash(part)
            with db:
                stored=get(db,a.shot)['file_sha256']
                if stored and stored!=digest:
                    raise ValueError('Provider media has changed since the previous verified transfer.')
                db.execute('UPDATE jobs SET file_sha256=? WHERE shot=?',(digest,a.shot))
            try:
                os.link(part,output)
            except FileExistsError:
                if file_hash(output)!=digest:
                    raise ValueError('Concurrent output differs; kept existing file.') from None
    with db:
        db.execute("UPDATE jobs SET state='downloaded' WHERE shot=?",(a.shot,))
    expected=(row['end_ms']-row['start_ms'])/1000
    actual=float(info['format']['duration'])
    # Audio may outlast picture; compare picture duration using the video stream where available.
    video_stream=info['streams'][0]
    video_seconds=float(video_stream.get('duration',actual))
    return dict(summarize(get(db,a.shot)),video=output.name,actual=info,
                requested_resolution='768P',required_seconds=expected,
                picture_seconds=video_seconds,picture_covers_window=video_seconds+0.001>=expected,
                review='creator_review_pending')

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    for name in ('compile','quote','submit','recover','status','fetch','receipt','charges'):
        cmd=sub.add_parser(name)
        cmd.add_argument('--work',type=Path,required=True)
        if name=='compile':
            cmd.add_argument('board',type=Path)
        else:
            cmd.add_argument('shot')
        if name in ('recover','submit'):
            cmd.add_argument('--approve',required=True)
        if name=='recover':
            cmd.add_argument('--task-id',required=True)
        if name=='submit':
            cmd.add_argument('--max-cost',required=True)
    a=parser.parse_args(argv)
    a.work.mkdir(mode=0o700,parents=True,exist_ok=True)
    db=sqlite3.connect(a.work/'jobs.sqlite3',timeout=30)
    db.row_factory=sqlite3.Row
    try:
        db.execute('''CREATE TABLE IF NOT EXISTS jobs (shot TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, provider TEXT,
                   state TEXT NOT NULL, remote TEXT UNIQUE, start_ms INTEGER, end_ms INTEGER, payload BLOB NOT NULL,
                   file_sha256 TEXT)''')
        if a.action=='compile':
            result=compile_board(db,a.board)
        elif a.action=='quote':
            row=get(db,a.shot)
            result=dict(summarize(row),estimated_route_units=str(service.estimate(json.loads(row['payload']))))
        elif a.action=='status':
            poll(db,a)
            result=summarize(get(db,a.shot))
        elif a.action=='charges':
            row=get(db,a.shot)
            if not row['remote']:
                raise ValueError('No provider ID is bound to this shot.')
            from urllib.parse import quote
            bill=service.api('GET','/v1/skills/task-status?task_id='+quote(row['remote'],safe=''))
            result=dict(summarize(row),is_final=bill.get('is_final') is True)
            if result['is_final']:
                result['actual_cost']=str(service.amount(bill.get('cost')))
        elif a.action=='receipt':
            result=summarize(get(db,a.shot))
        else:
            result={'submit':submit,'recover':recover,'fetch':fetch}[a.action](db,a)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:
        db.close()

if __name__=='__main__':
    try:
        main()
    except (OSError,TypeError,KeyError,ValueError,sqlite3.Error,subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
