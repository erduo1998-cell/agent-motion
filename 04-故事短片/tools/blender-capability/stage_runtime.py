"""Lightweight check for production writers, including Blender's bundled Python."""
import fcntl
import hashlib
import hmac
import json
import os
from pathlib import Path
from uuid import UUID


STATE_DIR = '.stage-handoff'
EPISODES = Path(__file__).resolve().parents[2] / 'episodes'


def host_thread():
    if 'CODEX_THREAD_ID' in os.environ:
        raw = os.environ.get('CODEX_THREAD_ID', '')
    else:
        raw = os.environ.get('ANTIGRAVITY_CONVERSATION_ID', '')
        if not raw and 'ANTIGRAVITY_SOURCE_METADATA' in os.environ:
            try:
                raw = json.loads(os.environ['ANTIGRAVITY_SOURCE_METADATA'])['tool']['conversationId']
            except (KeyError, TypeError, json.JSONDecodeError):
                raw = ''
    try:
        value = UUID(raw or '')
        if not value.int:
            raise ValueError
        return str(value)
    except ValueError:
        raise ValueError('缺少有效的宿主 CODEX_THREAD_ID 或 ANTIGRAVITY_CONVERSATION_ID，须由实际 Codex 或 Antigravity 会话执行') from None


def managed_episode(destination):
    path = Path(destination).expanduser().resolve()
    if path.is_relative_to(EPISODES):
        relative = path.relative_to(EPISODES)
        if not relative.parts:
            raise ValueError('制作输出需要指定本集目录')
        return EPISODES / relative.parts[0]
    for parent in (path, *path.parents):
        if (parent / STATE_DIR).is_dir():
            return parent
    return None


def require_stage_job(stage, *destinations):
    """Refuse a managed write unless this process inherits its active worker lease."""
    episodes = {episode for dst in destinations if dst is not None
                if (episode := managed_episode(dst)) is not None}
    if not episodes:
        return
    if len(episodes) != 1:
        raise ValueError('一次制作派工只能写一个受管集')
    episode = episodes.pop()
    denied = f'{episode.name} 的 {stage} 制作尚无有效派工，请用 stage_handoff.py 的 run 启动'
    if os.environ.get('XVIDEO_STAGE') != stage or not os.environ.get('XVIDEO_STAGE_TOKEN'):
        raise ValueError(denied)
    try:
        packet = json.loads(Path(os.environ['XVIDEO_STAGE_PACKET']).read_bytes())
        if packet['episode'] != str(episode) or packet['stage'] != stage or packet['state'] != 'working':
            raise ValueError(denied)
        records = json.loads((episode / STATE_DIR / 'ledger.json').read_bytes())
        current = records['stages'][stage][-1]
        actor = os.environ['XVIDEO_STAGE_ACTOR']
        identity = current['worker_host'] if actor == current['worker'] else current['contributor_hosts'].get(actor)
        if (actor != packet['actor'] or actor not in (current['worker'], *current['contributors'])
                or identity != host_thread()
                or current['state'] != 'working' or current['attempt'] != packet['attempt']
                or current['attempt'] != os.environ['XVIDEO_STAGE_ATTEMPT']):
            raise ValueError(denied)
        # A packet copied from stdout (or from a finished run) cannot open a writer.
        # The dispatcher holds the actor's exclusive lease through exit, including when a
        # wrapper launches Blender/Python with its extra file descriptors closed.
        actor_lock = f'{stage}.{hashlib.sha256(actor.encode()).hexdigest()[:16]}.lock'
        with (episode / STATE_DIR / actor_lock).open('rb') as lease:
            try:
                fcntl.flock(lease.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                expected = hashlib.sha256(os.environ['XVIDEO_STAGE_TOKEN'].encode()).hexdigest()
                if hmac.compare_digest(lease.read().decode(), expected):
                    parents = {}
                    for name, receipt in current['parents'].items():
                        signed = records['stages'][name][-1]
                        if signed['state'] != 'passed' or signed['receipt'] != receipt:
                            raise ValueError(denied)
                        parents[name] = signed
                    return {'episode': str(episode), 'inputs': parents}
    except (KeyError, IndexError, TypeError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(denied) from exc
    raise ValueError(denied)
