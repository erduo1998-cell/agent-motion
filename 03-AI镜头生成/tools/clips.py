"""Compile a frozen board; submit once; resume the original provider job."""
import argparse
import base64
from contextlib import contextmanager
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

PROVIDER_ACTIVE = ('queued', 'pending', 'running', 'processing')
ACTIVE = ('submission_unknown', 'submitted') + PROVIDER_ACTIVE
FINISHED = ('succeeded', 'failed', 'canceled', 'cancelled', 'expired')


def receipt(db, shot):
    # Read state and history at the same ledger revision even while another
    # command is returning from the provider.
    owns_snapshot = not db.in_transaction
    if owns_snapshot:
        db.execute('BEGIN')
    try:
        row = db.execute('SELECT shot,fingerprint,provider,state,remote,start_ms,end_ms,file_sha256 '
                         'FROM jobs WHERE shot=?', (shot,)).fetchone()
        if row is None:
            raise ValueError('Compile this shot in the same work directory first.')
        attempts = db.execute('SELECT id, outcome, remote, note, created_at, updated_at FROM attempts '
                              'WHERE shot=? ORDER BY id', (shot,)).fetchall()
        return dict(row, history=[dict(attempt) for attempt in attempts],
                    attempt=attempts[-1]['id'] if attempts else 0)
    finally:
        if owns_snapshot:
            db.rollback()


@contextmanager
def shot_lock(work, shot):
    # A process-owned SQLite lock spans the network call without holding the
    # main ledger's write lock. A crashed process automatically drops this lock.
    folder = work / '.shot-locks'
    folder.mkdir(mode=0o700, exist_ok=True)
    lock = sqlite3.connect(folder / (sha(shot.encode()) + '.sqlite3'), timeout=0)
    try:
        try:
            lock.execute('BEGIN IMMEDIATE')
        except sqlite3.OperationalError as error:
            if 'locked' not in str(error).lower():
                raise
            raise ValueError('This shot has an active submission or recovery. Check its receipt afterwards.') from None
        yield
    finally:
        lock.close()


def record_outcome(db, shot, attempt, outcome, *, remote=None, note=None):
    if attempt:
        db.execute('UPDATE attempts SET outcome=?, remote=?, note=?, updated_at=CURRENT_TIMESTAMP '
                   'WHERE id=? AND shot=?', (outcome, remote, note, attempt, shot))
    else:
        db.execute('INSERT INTO attempts (shot, outcome, remote, note) VALUES (?,?,?,?)',
                   (shot, outcome, remote, note))


def can_submit(row, retry):
    if row['state'] == 'released':
        if retry != row['attempt']:
            raise ValueError('This attempt was released. Use --retry-attempt with its current receipt number for a new submission.')
        return True
    if row['state'] != 'ready':
        return False
    if retry is not None:
        raise ValueError('--retry-attempt applies only to a manually released attempt.')
    return True


def submit(db, a):
    row = get(db, a.shot)
    if row['fingerprint'] != a.approve:
        raise ValueError('Approval must match this compiled shot fingerprint.')
    previous = receipt(db, a.shot)
    if not can_submit(previous, a.retry_attempt):
        return previous
    maximum = service.amount(a.max_cost)
    cost = service.estimate(json.loads(row['payload']))
    if cost > maximum:
        raise ValueError(f'Live estimate {cost} exceeds the approved maximum.')
    with shot_lock(a.work, a.shot):
        with db:
            db.execute('BEGIN IMMEDIATE')
            current = receipt(db, a.shot)
            if current['attempt'] != previous['attempt'] or not can_submit(current, a.retry_attempt):
                return current
            placeholders = ','.join('?' for _ in ACTIVE)
            active = db.execute(f'SELECT COUNT(*) FROM jobs WHERE state IN ({placeholders})', ACTIVE).fetchone()[0]
            if active >= 2:
                raise ValueError('Two jobs are in flight. Poll or reconcile their original receipts before submitting more.')
            attempt = db.execute("INSERT INTO attempts (shot, outcome) VALUES (?, 'unknown')", (a.shot,)).lastrowid
            db.execute("UPDATE jobs SET state='submission_unknown' WHERE shot=?", (a.shot,))
        try:
            response = service.api('POST', '/v2/video_generation', row['payload'])
        except service.SubmissionNotSent as error:
            with db:
                record_outcome(db, a.shot, attempt, 'not_sent', note=str(error))
                db.execute('UPDATE jobs SET state=? WHERE shot=?', (previous['state'], a.shot))
            raise
        except (OSError, ValueError) as error:
            raise ValueError(f'Submission outcome unknown. Inspect the receipt and check the provider account. {error}') from None
        remote = service.remote_id(response)
        if not remote:
            raise ValueError('Submission outcome unknown. Reconcile the original job at the provider.')
        with db:
            db.execute("UPDATE jobs SET remote=?,state='submitted' WHERE shot=?", (remote, a.shot))
            record_outcome(db, a.shot, attempt, 'accepted', remote=remote)
        return receipt(db, a.shot)


def checked_task(remote):
    task = service.status(remote)
    state = str(task.get('status', '')).lower()
    if state not in PROVIDER_ACTIVE + FINISHED:
        raise ValueError('Unrecognized provider status; preserve the job and check again later.')
    return dict(task, status=state)


def poll(db, a):
    row = get(db, a.shot)
    if not row['remote']:
        raise ValueError('No original task ID. Check the provider account, then recover the matching ID.')
    task = checked_task(row['remote'])
    with db:
        db.execute('BEGIN IMMEDIATE')
        current = get(db, a.shot)['state']
        if current not in FINISHED + ('downloaded',):
            db.execute('UPDATE jobs SET state=? WHERE shot=?', (task['status'], a.shot))
        elif current != task['status'] and current != 'downloaded':
            raise ValueError('Provider response conflicts with the stored terminal status. Kept the original receipt.')
    return task


def recover(db, a):
    original = receipt(db, a.shot)
    if original['fingerprint'] != a.approve:
        raise ValueError('Approval must match this compiled shot fingerprint.')
    if a.confirm_not_accepted and (a.attempt is None or not (a.reason or '').strip()):
        raise ValueError('Confirm the attempt number and provide the account reconciliation reason.')
    if a.task_id is not None and not a.task_id.strip():
        raise ValueError('Supply the original provider task ID.')
    with shot_lock(a.work, a.shot):
        row = receipt(db, a.shot)
        if row['attempt'] != original['attempt'] or a.attempt is not None and row['attempt'] != a.attempt:
            raise ValueError('Attempt changed. Inspect the current receipt before recovery.')
        if a.confirm_not_accepted:
            if row['state'] == 'released':
                return row
            if row['state'] != 'submission_unknown' or row['remote']:
                raise ValueError('Only an unknown submission without a remote ID can be released.')
            with db:
                record_outcome(db, a.shot, row['attempt'], 'confirmed_not_accepted', note=a.reason.strip())
                db.execute("UPDATE jobs SET state='released' WHERE shot=?", (a.shot,))
        else:
            remote = a.task_id.strip()
            if row['remote']:
                if row['remote'] != remote:
                    raise ValueError('This shot already has a different provider ID.')
                return row
            if len(row['history']) > 1 and a.attempt is None:
                raise ValueError('Specify --attempt from the receipt when recovering a shot with multiple attempts.')
            task = checked_task(remote)
            with db:
                db.execute('UPDATE jobs SET remote=?,state=? WHERE shot=?', (remote, task['status'], a.shot))
                unknown_attempt = row['attempt'] if row['state'] == 'submission_unknown' else None
                record_outcome(db, a.shot, unknown_attempt, 'recovered', remote=remote)
        return receipt(db, a.shot)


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
            options = cmd.add_mutually_exclusive_group(required=True)
            options.add_argument('--task-id')
            options.add_argument('--confirm-not-accepted', action='store_true')
            cmd.add_argument('--attempt', type=int)
            cmd.add_argument('--reason')
        if name=='submit':
            cmd.add_argument('--max-cost',required=True)
            cmd.add_argument('--retry-attempt',type=int)
    a=parser.parse_args(argv)
    a.work.mkdir(mode=0o700,parents=True,exist_ok=True)
    db=sqlite3.connect(a.work/'jobs.sqlite3',timeout=30)
    db.row_factory=sqlite3.Row
    try:
        db.execute('''CREATE TABLE IF NOT EXISTS jobs (shot TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, provider TEXT,
                   state TEXT NOT NULL, remote TEXT UNIQUE, start_ms INTEGER, end_ms INTEGER, payload BLOB NOT NULL,
                   file_sha256 TEXT)''')
        with db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='attempts'").fetchone():
                db.execute('''CREATE TABLE attempts (id INTEGER PRIMARY KEY, shot TEXT NOT NULL,
                           outcome TEXT NOT NULL, remote TEXT, note TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                           updated_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
                db.execute('''INSERT INTO attempts (shot, outcome, remote, note)
                           SELECT shot, CASE WHEN remote IS NULL THEN 'unknown' ELSE 'accepted' END,
                                  remote, 'Imported from the previous ledger.'
                           FROM jobs WHERE state != 'ready' ''')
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
            result=receipt(db,a.shot)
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
