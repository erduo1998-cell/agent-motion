"""Role-sized reading packets. The ledger keeps the complete signed evidence."""
import re

from check_shotlist import ACTIONS, BEATS, FRAMING, JOINS, PERFORMANCE, cue_span, frames, rows
from stage_contracts import read_json
from scene_plan import visual_spec_version

# Direct dependencies are always named. These are additional creative inputs
# used by the department, independent of the ledger's transitive validation.
READ = {
    'alignment': {'script': ('script',)},
    'scope': {'script': ('script', 'sources'), 'voice': ('audio',)},
    'direction': {'script': ('script', 'sources'), 'alignment': ('srt', 'alignment'), 'voice': ('audio',)},
    'set-art': {'scope': ('scope',), 'alignment': ('srt',)},
    'character-assets': {'scope': ('scope',)},
    'look-dev': {'scope': ('scope',), 'direction': ('shotlist',), 'script': ('handoff',)},
    'acting': {'scope': ('scope',), 'direction': ('shotlist',), 'alignment': ('srt',)},
    'camera': {'scope': ('scope',), 'direction': ('shotlist',), 'alignment': ('srt', 'alignment')},
    'assembly': {'voice': ('audio',), 'alignment': ('srt', 'alignment')},
}


def assigned_sets(task):
    return task['sets'] if 'sets' in task else re.findall(r'(?<![A-Za-z0-9_])S\d+(?![A-Za-z0-9_])', task['scope'])


def select_beats(task, beats, *, legacy=False):
    sets = assigned_sets(task)
    bounds = task.get('frames')
    if bounds is not None and (not isinstance(bounds, list) or len(bounds) != 2
                               or any(type(n) is not int for n in bounds) or not 0 <= bounds[0] < bounds[1]):
        raise ValueError('frames 须为零起半开帧窗 [起,止)')
    known = {r[1] for r in beats}
    if not isinstance(sets, list) or any(not isinstance(s, str) or s not in known for s in sets):
        raise ValueError('sets 须为当前分镜中的 SET 编号数组')
    if not sets and not bounds:
        if legacy:
            return []
        raise ValueError('分场协作者的计划须指定 sets 或 frames')
    selected = []
    for row in beats:
        lo, hi = frames(row[4])
        if (not sets or row[1] in sets) and (not bounds or lo < bounds[1] and hi > bounds[0]):
            selected.append(row)
    if not selected:
        raise ValueError('协作者范围未命中已审分镜')
    return selected


def locate_return(findings, previous_plan):
    # Map an old contributor filename through its signed assignment. New-version
    # paths and actor names may differ. A whole-film file has no single owner.
    owners = {name: task for task in previous_plan.values() for name in task['outputs']}
    located = []
    for finding in findings:
        item = dict(finding)
        task = owners.get(item['file'])
        if task and 'sets' not in item and 'frames' not in item:
            sets = assigned_sets(task)
            if sets:
                item['sets'] = sets
            if task.get('frames'):
                item['frames'] = task['frames']
        located.append(item)
    return located


def repair_locations(findings, beats=None, window=None):
    locations = []
    for item in findings:
        # Older reports and whole-film observations stay visible to all potentially affected crew.
        if beats:
            if item.get('sets') and not any(b[1] in item['sets'] for b in beats):
                continue
            if item.get('frames'):
                lo, hi = item['frames']
                if window:
                    lo, hi = max(lo, window[0]), min(hi, window[1])
                if lo >= hi or not any(frames(b[4])[0] < hi and frames(b[4])[1] > lo and
                                       (not item.get('sets') or b[1] in item['sets']) for b in beats):
                    continue
        locations.append(dict(file=item['file'], at=item['at'], excerpt=item['observed'],
                              **{k: item[k] for k in ('sets', 'frames', 'return_to') if k in item}))
    return locations


def handoff_packet(episode, approved, spec, row, actor, worker):
    stage = row['stage']
    member = actor in row['contributors']
    fields = ('stage', 'state', 'attempt', 'worker', 'director_host', 'reviewer', 'worker_host',
              'reviewer_host', 'submission_sha256', 'outputs')
    packet = {k: row[k] for k in fields if k in row}
    packet.update(episode=str(episode), actor=actor, skill=spec.worker_skill if worker else spec.review_skill,
                  required_outputs=spec.outputs)
    packet['inputs'] = {p: {k: approved[p][k] for k in ('attempt', 'receipt', 'state', 'worker', 'reviewer', 'outputs')}
                        for p in spec.dependencies}
    packet['read'] = {stage_name: {k: approved[stage_name]['outputs'][k] for k in names}
                      for stage_name, names in READ.get(stage, {}).items() if stage_name in approved}
    if 'repair' in row:
        packet['repair'] = {k: row['repair'][k] for k in ('stage', 'attempt', 'report') if k in row['repair']}
        if worker:
            packet['repair']['locations'] = repair_locations(row['repair'].get('findings', []))

    if not member:
        if worker:
            for k in ('contributor_plan', 'contributor_results'):
                if k in row:
                    packet[k] = row[k]
        else:
            packet['evidence'] = list(row['files'])
        return packet
    task = row['contributor_plan'][actor]
    packet['assignment'] = task
    packet['required_outputs'] = task['outputs']
    direction = approved.get('direction')
    if not direction:
        return packet
    shotlist = episode / direction['outputs']['shotlist']
    selected = select_beats(task, rows(shotlist, '逐拍分镜', BEATS), legacy=True)
    if not selected:
        # Previously dispatched free-text assignments remain usable.
        return packet
    if worker and 'repair' in row:
        packet['repair']['locations'] = repair_locations(row['repair'].get('findings', []), selected, task.get('frames'))
    ids = {r[0] for r in selected}
    packet['beats'] = [dict(zip(BEATS, r)) for r in selected]
    version = visual_spec_version(episode)
    columns = [*JOINS, '另一种走法', '为什么选当前走法'] if version else JOINS
    packet['joins'] = [dict(zip(columns, r)) for r in rows(shotlist, '相邻接点', columns, optional=True)
                       if r[0] in ids or r[1] in ids]
    if stage in ('acting', 'camera'):
        packet['actions'] = [dict(zip(ACTIONS, r)) for r in rows(shotlist, '关键动作落拍', ACTIONS, optional=True)
                             if r[1] in ids]
        columns = list(FRAMING)
        if version >= 2:
            columns.extend(['落幅主读点与机位', '贴物标注'])
        if version:
            columns.append('为什么移看或留看')
        framing = [r for r in rows(shotlist, '构图点', columns, optional=True) if r[1] in ids]
        packet['framing'] = [dict(zip(columns, r)) for r in framing]
        if version >= 3:
            points = {r[0] for r in framing}
            packet['performance'] = [dict(zip(PERFORMANCE, r)) for r in rows(shotlist, '落幅内的演出', PERFORMANCE)
                                     if r[0] in points]
    cue_ids = set()
    for row in selected:
        first, last = cue_span(row[2])
        cue_ids.update(range(first, last + 1))
    srt = episode / approved['alignment']['outputs']['srt']
    packet['srt'] = [s for s in re.split(r'\n\s*\n', srt.read_text('utf-8-sig').strip())
                     if int(s.splitlines()[0]) in cue_ids]
    sets = {r[1] for r in selected}
    if 'scope' in approved:
        scope = episode / approved['scope']['outputs']['scope']
        from scene_plan import table_rows
        packet['sets'] = [r for r in table_rows(scope, '独立布景', 'SET', 'Blender 集合', 5) if r[0] in sets]
    if 'acting' in approved:
        from check_camera_handoff import TAKES
        packet['takes'] = [dict(zip(TAKES, take)) for take in rows(episode / 'PRODUCTION.md', '场内实演交摄影', TAKES)
                           if take[0] in sets and any(frames(take[1])[0] < frames(b[4])[1]
                                                      and frames(take[1])[1] > frames(b[4])[0] for b in selected)]
    for name in spec.dependencies:
        inventory = approved[name]['outputs'].get('inventory')
        if inventory:
            relevant = [i for i in read_json(episode / inventory)['items'] if i['id'] in sets]
            if relevant:
                packet.setdefault('assets', {})[name] = relevant
    # Whole documents remain available through signed input paths on demand.
    packet['references'] = packet.pop('read')
    return packet
