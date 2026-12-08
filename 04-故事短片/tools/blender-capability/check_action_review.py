"""逐项核对关键动作的独立审片记录，封存结论；漏演的导出不能交付。"""
import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import groupby
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from check_shotlist import check as check_shotlist, frames, owner, rows, source_text
from narration_clock import digest
from scene_plan import production_field, specified, visual_spec_version

COLUMNS = ['要求号', '拍号', '审片者', '判定', '过程帧', '实际所见过程', '结果帧', '实际所见结果', '退回环节']
EXTRAS = ['SRT', '原句片段', '拍号', '审片者', '观察帧', '当时画面']
ROUTES = {'分镜', '动画', '取景', '资产', '接点'}
RETURNS = {'漏演', '看不清', '需重拍'}
LABELS = {'video': '全片', 'srt': 'SRT', 'scope': 'SCOPE', 'plan': '分镜'}
TEMPLATE = Path(__file__).resolve().parents[2] / 'templates/action-review.md'


class ActionIndex(dict):
    def __init__(self, fps, cues, production_version=0):
        super().__init__()
        self.fps = fps
        self.production_version = production_version
        self.cues = {cue['id']: cue for cue in cues}
        self.beats = {}
        self.joins = []


def decoded_pictures(video, fps, count):
    """Hash the displayed frames at their real presentation times, without an audio stream."""
    command = ['ffmpeg', '-v', 'error', '-nostdin', '-xerror', '-copyts', '-i', str(video),
               '-map', '0:v:0', '-an', '-sn', '-dn', '-fps_mode', 'passthrough',
               '-enc_time_base', 'demux', '-pix_fmt', 'rgb24', '-f', 'framehash', '-hash', 'sha256', '-']
    output = subprocess.check_output(command, text=True)
    time_base = re.search(r'^#tb 0: (.+)$', output, re.M)
    if not time_base:
        raise ValueError('无法取得实际画面的时钟')
    tick = Fraction(time_base[1])
    layout = '\n'.join(re.findall(r'^#(?:dimensions|sar) 0:.+$', output, re.M))
    hashes = []
    for line in output.splitlines():
        if not line or line.startswith('#'):
            continue
        _, _, pts, duration, _, fingerprint = [s.strip() for s in line.split(',')]
        expected = Fraction(len(hashes), fps)
        if abs(int(pts) * tick - expected) > tick / 2:
            raise ValueError(f'全片 f{len(hashes)} 的实际显示时刻与分镜 {fps} fps 不符')
        hashes.append(bytes.fromhex(fingerprint))
    if len(hashes) != count:
        raise ValueError(f'实际画面 {len(hashes)} 帧，当前分镜 {count} 帧')
    if abs((int(pts) + int(duration)) * tick - Fraction(count, fps)) > tick:
        raise ValueError('全片末帧的实际显示时长与分镜不符')
    return layout, hashes


def snapshot(episode, video):
    production = (episode / 'PRODUCTION.md').read_text(encoding='utf-8-sig')
    visual = visual_spec_version(episode)
    staged = visual or re.search(r'^(?:运镜导演[：:]|## 场内实演交摄影\s*$)', production, re.M) is not None
    director, beats, joins = check_shotlist(episode, require_framing=staged)
    camera_authors = {director}
    if staged:
        camera_authors.add(owner(production_field(production, '运镜导演')))
    plan = episode / 'shotlist.md'
    content = plan.read_text(encoding='utf-8-sig')
    srt = episode / production_field(content, '完整 SRT', filename=plan.name)
    fps = int(production_field(content, '帧率', filename=plan.name))
    start_stat = video.stat()
    versions = {key: digest(path) for key, path in (
        ('video', video), ('srt', srt), ('scope', episode / 'SCOPE.md'), ('plan', plan))}
    layout, pictures = decoded_pictures(video, fps, beats[-1]['end'])
    end_stat = video.stat()
    if (start_stat.st_mtime_ns, start_stat.st_size, start_stat.st_ino) != (
            end_stat.st_mtime_ns, end_stat.st_size, end_stat.st_ino):
        raise ValueError('审片期间导出被改写，请以稳定的版本重跑')

    def window_hash(start, end):
        value = sha256(f'{layout}\n{fps}:{start}:{end}\n'.encode())
        value.update(b''.join(pictures[start:end]))
        return value.hexdigest()

    alignment = episode / production_field(content, '对齐记录', filename=plan.name)
    tasks = ActionIndex(fps, json.loads(alignment.read_bytes())['cues'], visual)
    tasks.joins = [(join_owner, *frames(join_window)) for join_owner, join_window in joins.values()]
    for cue in tasks.cues.values():
        first = cue['start_ms'] * fps // 1000
        stop = min(len(pictures), (cue['end_ms'] * fps + 999) // 1000)
        cue['picture_hash'] = window_hash(first, stop)
    for i, beat in enumerate(beats):
        neighbors = beats[max(0, i-1):i+2]
        context = window_hash(neighbors[0]['start'], neighbors[-1]['end'])
        beat_authors = camera_authors | {beat['author']}
        tasks.beats[beat['group']] = (beat['start'], beat['end'], beat_authors)
        for action in beat['actions']:
            lo, hi = action['start'], action['end']
            creators = beat_authors.copy()
            for join_owner, a, b in tasks.joins:
                if a < hi and lo < b:
                    creators.add(join_owner)
            key = (action['id'], beat['group'])
            tasks[key] = dict(lo=lo, hi=hi, cue=action['cue'], quote=action['quote'], creators=creators,
                              action_hash=window_hash(lo, hi), context_hash=context,
                              neighbors={b['group'] for b in neighbors})
    if visual:
        # Reuse the same export fingerprint, blind observations, return routes
        # and sealing rules that apply to action rows. Each uninterrupted visit
        # gets one view of the set, including returns to an earlier location.
        def visual_check(label, group, start, end, affected, seam=None):
            creators = set().union(*(tasks.beats[b][2] for b in affected))
            creators.update(author for author, a, b in tasks.joins if start < b and a < end)
            fingerprint = window_hash(start, end)
            tasks[label, group] = dict(lo=start, hi=end, cue=None, creators=creators, seam=seam,
                                       action_hash=fingerprint, context_hash=fingerprint, neighbors=affected)

        for scene, run in groupby(beats, key=lambda b: b['scene']):
            visit = list(run)
            visual_check('布景与摄影·' + scene, visit[0]['group'], visit[0]['start'], visit[-1]['end'],
                         {b['group'] for b in visit})
        for beat in beats:
            for item in beat.get('recognition', []):
                key = '现场辨认·' + item['id'], beat['group']
                visual_check(*key, item['start'], item['end'], set(item['groups']))
                tasks[key]['recognition'] = item
        if visual >= 2:
            ordered = sorted((p for b in beats for p in b['framing']), key=lambda p: p['frame'])
            routes = {p['point']: (min(p['start'], ordered[i-1]['frame']) if i else 0,
                                   max(p['end'], ordered[i+1]['frame']+1) if i+1 < len(ordered) else len(pictures))
                      for i, p in enumerate(ordered)}
            for beat in beats:
                group = beat['group']
                for point in beat['framing']:
                    kinds = ['落幅', '贴物标注'] if point['labels'] else ['落幅']
                    for kind in kinds:
                        visual_check(kind + '·' + point['point'], group, point['start'], point['end'], {group})
                    if visual >= 3:
                        task = tasks['落幅·'+point['point'], group]
                        task['mode'] = point['mode']
                        if point['mode'] in {'实演', '材料演示'}:
                            task['pictures'] = pictures[point['start']:point['end']]
                        if point['surface'] == '纸片人脸':
                            lo, hi = routes[point['point']]
                            task['face_route'] = (lo, hi)
                            task['context_hash'] = task['action_hash'] = window_hash(lo, hi)
                            task['neighbors'] = {b['group'] for b in beats if lo < b['end'] and b['start'] < hi}
                            task['creators'].update(set().union(*(tasks.beats[b][2] for b in task['neighbors'])))
                            task['creators'].update(o for o, a, z in tasks.joins if lo < z and a < hi)
        for left, right in zip(beats, beats[1:]):
            if left['scene'] != right['scene']:
                a, b = left['group'], right['group']
                start, end = frames(joins[a, b][1])
                visual_check('换场·' + a + '→' + b, b, start, end, {a, b}, right['start'])
    return versions, tasks


def review_files(folder):
    matches = [p for p in folder.glob('r*.md') if re.fullmatch(r'r\d+\.md', p.name)]
    return sorted(matches, key=lambda p: int(p.stem[1:]))


def receipts(files):
    for record in files:
        path = record.with_suffix('.json')
        if path.exists():
            yield json.loads(path.read_bytes())


def create_once(path, content):
    """A reader sees either the complete revision or no revision, including on retries."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temp = Path(out.name)
    try:
        temp.write_text(content, encoding='utf-8')
        os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def inherited(previous, versions, tasks):
    if not previous or any(previous['versions'][k] != versions[k] for k in ('scope', 'plan', 'srt')):
        return {}
    bad_beats = {row[1] for row in previous['rows'] if row[3] != '成立'}
    bad_beats.update(extra['beat'] for extra in previous.get('omissions', []))
    result = {}
    for row in previous['rows']:
        key = tuple(row[:2])
        current = tasks.get(key)
        if (current and row[3] == '成立' and not bad_beats & current['neighbors']
                and row[-1] == current['context_hash']):
            result[key] = row[:len(COLUMNS)]
    return result


def prepare(folder, files, versions, tasks):
    folder.mkdir(parents=True, exist_ok=True)
    next_rev = int(files[-1].stem[1:]) + 1 if files else 1
    path = folder / f'r{next_rev:03d}.md'
    previous = list(receipts(files))
    reuse = inherited(previous[-1] if previous else None, versions, tasks)
    template = TEMPLATE.read_text(encoding='utf-8')
    if any(t['cue'] is None for t in tasks.values()):
        template = template.replace('## 逐动作观察', '''## 逐动作观察

「布景与摄影」每次进入一场记一次。静音遮字幕先辨认用途、关键设备及人物，写下实帧看见的结构、身份轮廓和明暗，再记另一实帧的移动揭示了什么，或稳住给哪一项阅读留了时间。没有设备或无人时写当场可见的其他辨识依据。

「换场」分别给旧景收尾和新场首读的真实帧，记录视线怎样跨过机关、新环境靠哪处特征成立。与相邻场混淆、泛白平光、服饰难辨、只平移换台、无信息空摇或空等，按实况填「看不清」或「需重拍」，退回对应环节。''')
    if any(key.startswith('落幅·') for key, group in tasks):
        template = template.replace('## 逐动作观察', '''## 逐动作观察

「落幅」在手机竖幅看抵达和留看两帧，写第一眼认出的脸、手或物，落在画幅哪里，头顶与桌面各占多少注意力。上下寻找主角、只见头顶、字幕压住操作点或主体停在边缘，退取景；有叙事用意的俯拍按它是否拍清目标判定。两组材料能看见却无法对应名称时，即使分镜填了「无需标注」，也在这项写「看不清」，退分镜补指认依据。

「贴物标注」保留物上的短名，收起同步字幕，原速看首次指认及动作结果。分别写实际读到的字、它贴着谁、分合后指向谁；写清过程或结果的时间。恢复字幕再核遮挡。漂字、指错、字先于动作变成结果、仅文字合并而实物没演，按时间退件。''')
    questions = []
    for key, task in tasks.items():
        item = task.get('recognition')
        if item:
            questions.append(f"- {key[0]} / {key[1]}，SRT {item['cue']}，{item['question']}。"
                             f"可从本次入场 f{item['start']} 取建立画面，"
                             f"在 [{item['result_start']},{item['end']}) 判断原句能否成立。")
    if questions:
        template = template.replace('## 逐动作观察', '## 逐动作观察\n\n'
            '现场辨认先隐藏同步字幕，原速看建立、细节和承接，记过程帧实际所见，再对句核时间。'
            '成立时，结果填「从画面能判断的现场关系／能排除其他解释的具体可见线索」。'
            '动作做完但操作者、安装位置、材料或特定身份仍有歧义，照实记观察和时间，填「看不清」或「需重拍」并退对应环节。'
            '每个问题是观看任务，独立记下判断后再翻制作方案与依据。\n\n' + '\n'.join(questions))
    for key, label in LABELS.items():
        template = template.replace(f'{label} SHA256：待绑定', f'{label} SHA256：{versions[key]}')
    items = []
    for key in tasks:
        cells = reuse.get(key, [*key, '', '待复看', '', '', '', '', ''])
        items.append('| ' + ' | '.join(x.replace('|', r'\|') for x in cells) + ' |')
    source = ', '.join('/'.join(key) for key in reuse) or '无'
    template = template.replace('<!-- 动作记录 -->', '\n'.join(items))
    template = template.replace('可继承观察：待核', '可继承观察：' + source)
    create_once(path, template)
    return path


def require_independent(person, creators):
    reviewer = owner(person).lstrip('@').casefold()
    if (reviewer in {name.lstrip('@').casefold() for name in creators}
            or reviewer in {'审片者', '审核者', '独立审片者', '待复看', '仅全片沿用时填写'}):
        raise ValueError('须由未制作所审段的具名审片者复核')


def observe(record, versions, tasks):
    content = record.read_text(encoding='utf-8-sig')
    for key, label in LABELS.items():
        if production_field(content, label + ' SHA256', filename=record.name) != versions[key]:
            raise ValueError(f'{label}已换版，须用 --prepare 为当前导出另开复看记录')
    observations = {}
    for row in rows(record, '逐动作观察', COLUMNS, optional=not tasks):
        key = tuple(row[:2])
        if key not in tasks or key in observations:
            raise ValueError(f'未知或重复的要求号/拍号 {key}')
        task = tasks[key]
        _, _, person, status, change_frame, change, result_frame, result, route = row
        if status not in RETURNS | {'待复看', '成立'}:
            raise ValueError(f'{key} 需填成立、漏演、看不清、需重拍或待复看')
        if status != '待复看':
            require_independent(person, task['creators'])
            if status == '成立' and task.get('mode') in {'实演', '材料演示'}:
                # In an ordinary landing the first and last frames can document a
                # held read. In a performance the reviewer also sees a change
                # inside the shot, independent of camera motion.
                onset, arrow, middle = change_frame.partition('→')
                if task['hi'] - task['lo'] > 2:
                    if not (arrow and onset.isdecimal() and middle.isdecimal() and result_frame.isdecimal()
                            and task['lo'] <= int(onset) < int(middle) < int(result_frame) < task['hi']):
                        raise ValueError(f'{key} 过程帧填「起态帧→演变帧」，随后另记看清结果的全片帧')
                    change_frame = middle
                elif not (onset.isdecimal() and not arrow and result_frame.isdecimal()
                          and task['lo'] <= int(onset) < int(result_frame) < task['hi']):
                    raise ValueError(f'{key} 两帧动作须分别记起态和结果')
                states = [s.strip() for s in change.split('→')]
                if len(states) != 2 or not all(map(specified, states)) or states[0] == states[1]:
                    raise ValueError(f'{key} 请写下「实际起态→场内怎样变化」，以及独立可辨的结果')
                selected = {task['pictures'][int(f)-task['lo']] for f in (onset, change_frame, result_frame)}
                if len(selected) == 1:
                    raise ValueError(f'{key} 所指实演帧的解码画面完全相同，请登记漏演或重新定位实际动作')
                if task['mode'] == '材料演示':
                    evidence = [s.strip() for s in result.split('／', maxsplit=1)]
                    if len(evidence) != 2 or not all(map(specified, evidence)):
                        raise ValueError(f'{key} 材料演示结果填「看到的材料／从中实际读出的内容」')
            if task.get('face_route') and status == '成立':
                risk = re.search(r'途经\s*f([0-9]+)\s+(.+?)\s*$', result)
                lo, hi = task['face_route']
                if not risk or not lo <= int(risk[1]) < hi or not specified(risk[2]):
                    raise ValueError(f'{key} 结果末尾须补「途经 f帧号 最险处脸面与前景实际所见」，原速核 [{lo},{hi})')
            observed_lo, observed_hi = task['lo'], task['hi']
            if status in RETURNS and 'face_route' in task:
                observed_lo, observed_hi = task['face_route']
            if not (change_frame.isdecimal() and result_frame.isdecimal()
                    and observed_lo <= int(change_frame) <= int(result_frame) < observed_hi):
                raise ValueError(f"{key} 两个观察帧须按先后落在全片 [{observed_lo},{observed_hi})")
            recognition = task.get('recognition')
            if recognition:
                if int(result_frame) < recognition['result_start']:
                    raise ValueError(f"{key} 结果帧须落在本次入场与 SRT {recognition['cue']} 相交的帧窗")
                if status == '成立':
                    conclusion, separator, evidence = result.partition('／')
                    if not separator or not specified(conclusion) or not specified(evidence) or conclusion.strip() == evidence.strip():
                        raise ValueError(f"{key} 须填「从画面能判断的现场关系／能排除其他解释的具体可见线索」")
            if task.get('seam') is not None and not int(change_frame) < task['seam'] <= int(result_frame):
                raise ValueError(f"{key} 换场盲审须覆盖分界帧 {task['seam']} 的两侧")
            if any(v in ('', '—', '无', '待填', '待复看', '成立') for v in (change, result)) or change == result:
                raise ValueError(f'{key} 需写明画面实际发生的过程与结果，漏演时写该帧实际呈现什么')
            if ((status == '成立' and route not in ('', '—'))
                    or (status != '成立' and route not in ROUTES)):
                raise ValueError(f'{key} 缺失的动作需指明退回分镜、动画、取景、资产或接点')
        observations[key] = [*row, task['action_hash'], task['context_hash']]
    missing = tasks.keys() - observations.keys()
    if missing:
        raise ValueError('缺少逐动作复看行：' + '、'.join('/'.join(k) for k in sorted(missing)))
    by_requirement = {}
    for key, observation in observations.items():
        by_requirement.setdefault(key[0], []).append((tasks[key], observation))
    # A single action may begin before the line or finish in the following beat.
    for requirement, parts in by_requirement.items():
        if parts[0][0]['cue'] is None or any(row[3] != '成立' for _, row in parts):
            continue
        cue = tasks.cues[parts[0][0]['cue']]
        if not any(int(row[4]) * 1000 < cue['end_ms'] * tasks.fps
                   and (int(row[6]) + 1) * 1000 > cue['start_ms'] * tasks.fps for _, row in parts):
            raise ValueError(f'{requirement} 各拍观察都在原句时窗以外，须按口播再核实或退回')
    return list(observations.values())


def blind_omissions(record, tasks):
    omissions = []
    for source, quote, beat, person, frame, visible in rows(record, '盲审新增的分镜漏项', EXTRAS, optional=True):
        cue = tasks.cues.get(int(source)) if source.isdecimal() else None
        if not cue or not source_text(quote) or source_text(quote) not in source_text(cue['text']):
            raise ValueError('盲审新增漏项须引用同号 SRT 中确切的漏演短语')
        if beat not in tasks.beats:
            raise ValueError(f'新增漏项的观察拍 {beat} 不在当前分镜中')
        lo, hi, beat_authors = tasks.beats[beat]
        if not frame.isdecimal() or not (lo <= int(frame) < hi and
                int(frame) * 1000 < cue['end_ms'] * tasks.fps and (int(frame)+1) * 1000 > cue['start_ms'] * tasks.fps):
            raise ValueError(f'{beat} 新增漏项须给出原句窗口内的实际观察帧')
        creators = beat_authors | {name for name, a, b in tasks.joins if a <= int(frame) < b}
        require_independent(person, creators)
        if visible in ('', '无', '—', '漏演', '待填'):
            raise ValueError(f'{beat} 新增漏项须写该帧实际看到的画面')
        existing = sorted({source_text(task['quote']) for task in tasks.values() if task['cue'] == cue['id']})
        omissions.append(dict(cue=cue['id'], quote=quote, beat=beat, reviewer=person, frame=int(frame),
                              visible=visible, prior_action_clauses=existing, picture_hash=cue['picture_hash']))
    return omissions


def check_playback(record, tasks):
    """Check that named, independent viewers covered the entire cut at normal speed."""
    end = max(stop for _, stop, _ in tasks.beats.values())
    covered = []
    for viewer, window, method in rows(record, '原速连续观看', ['审片者', '全片帧窗', '观看方式']):
        lo, hi = frames(window)
        if hi > end or method != '1×连续静音':
            raise ValueError(f'{window} 须登记本版实际原速连续静音观看，抽帧仅作定位')
        creators = {person for a, b, people in tasks.beats.values() if lo < b and a < hi for person in people}
        creators.update(person for person, a, b in tasks.joins if lo < b and a < hi)
        require_independent(viewer, creators)
        covered.append((lo, hi))
    seen = 0
    for lo, hi in sorted(covered):
        if lo > seen:
            raise ValueError(f'全片 [{seen},{lo}) 缺原速连续观看')
        seen = max(seen, hi)
    if seen < end:
        raise ValueError(f'全片 [{seen},{end}) 缺原速连续观看')


def verify(record, files, versions, tasks, *, require_sealed=False):
    record_hash = digest(record)
    history = list(receipts(files))
    sealed = record.with_suffix('.json')
    if require_sealed and not sealed.is_file():
        raise ValueError(f'{record.name} 尚无封存的独立审片结论')
    if sealed.exists() and json.loads(sealed.read_bytes())['record_sha256'] != record_hash:
        raise ValueError('本轮审片结论已封存；请恢复该记录，补拍后另开一轮复看')
    observations = observe(record, versions, tasks)
    omissions = blind_omissions(record, tasks)
    if not any(task['cue'] is not None for task in tasks.values()) and not omissions:
        person = production_field(record.read_text(encoding='utf-8'), '静态全文核对人', filename=record.name)
        creators = {person for _, _, beat_authors in tasks.beats.values() for person in beat_authors}
        require_independent(person, creators | {name for name, _, _ in tasks.joins})
    open_recognition = {}
    for receipt in history:
        if receipt['versions']['srt'] == versions['srt']:
            for label in list(open_recognition):
                if {r[3] for r in receipt['rows'] if r[0] == label} == {'成立'}:
                    del open_recognition[label]
            open_recognition.update((issue['label'], issue['cue']) for issue in receipt.get('recognition_returns', []))
        for issue in receipt.get('omissions', []):
            if versions['srt'] != receipt['versions']['srt']:
                continue
            source, phrase = issue['cue'], source_text(issue['quote'])
            if any(v['cue'] == source and source_text(v['quote']) == phrase for v in omissions):
                continue
            cue = tasks.cues[source]
            new_clauses = {source_text(task['quote']) for task in tasks.values() if task['cue'] == source}
            if 'prior_action_clauses' in issue:
                new_clauses.difference_update(issue['prior_action_clauses'])
            elif source_text(cue['text']) != phrase:
                new_clauses.discard(source_text(cue['text']))
            if versions['scope'] == receipt['versions']['scope'] or not any(phrase in clause for clause in new_clauses):
                raise ValueError(f"SRT {source}「{issue['quote']}」已退回分镜，须在 SCOPE 独立列为要求并落拍复看")
            if cue['picture_hash'] == issue['picture_hash']:
                raise ValueError(f"SRT {source}「{issue['quote']}」已退回，原句画面逐帧未变，须补拍复看")
        for old in receipt['rows']:
            if old[3] not in RETURNS:
                continue
            key = tuple(old[:2])
            task = tasks.get(key)
            if receipt['versions']['video'] == versions['video'] and not sealed.exists():
                raise ValueError(f'{key} 已退回；当前仍是原导出，请补拍后复看')
            if task and old[-2] == task['action_hash'] and any(r[:2] == old[:2] and r[3] == '成立' for r in observations):
                raise ValueError(f'{key} 已退回；实际动作窗口逐帧未变，请核对补拍和机位')
    for label, cue in open_recognition.items():
        if not any(k[0] == label and task.get('recognition', {}).get('cue') == cue for k, task in tasks.items()):
            raise ValueError(f"{label} 已退回，换拍或换场后仍须在 SRT {cue} 复看这项现场关系")
    issues = [r for r in observations if r[3] != '成立']
    # Preserve read-only diagnostics of previously sealed worksheets. A new
    # current-spec pass and every formal handoff need continuous-view coverage.
    if not issues and not omissions and (require_sealed or (tasks.production_version >= 4 and not sealed.exists())):
        check_playback(record, tasks)
    if require_sealed:
        saved = json.loads(sealed.read_bytes())
        if saved['versions'] != versions or saved['rows'] != observations or saved['omissions'] != omissions:
            raise ValueError('封存回执与本版画面或逐项观察不一致')
    # Blank worksheets remain editable. A real failure or a full pass becomes a dated-by-revision receipt.
    if not sealed.exists() and (omissions or not issues or any(r[3] in RETURNS for r in issues)):
        receipt = {'versions': versions, 'record_sha256': record_hash, 'rows': observations, 'omissions': omissions}
        recognition_returns = [{'label': r[0], 'cue': tasks[tuple(r[:2])]['recognition']['cue']}
                               for r in issues if r[3] in RETURNS and 'recognition' in tasks[tuple(r[:2])]]
        if recognition_returns:
            receipt['recognition_returns'] = recognition_returns
        create_once(sealed, json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
    reasons = [f'{r[0]}/{r[1]} {r[3]}' + (f' → {r[8]}' if r[8] else '') for r in issues]
    reasons.extend(f"SRT {v['cue']}「{v['quote']}」漏列 → 分镜" for v in omissions)
    if reasons:
        raise ValueError('；'.join(reasons))
    return len(observations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('episode', type=Path)
    parser.add_argument('--video', type=Path, required=True, help='当前实际全片导出；可视检查不播放声音')
    parser.add_argument('--records', type=Path, help='本轮及历次审片目录，默认本集 review/action-checks')
    parser.add_argument('--prepare', action='store_true', help='给当前导出另起一张表，填写后去掉本开关检查')
    args = parser.parse_args()
    try:
        folder = args.records or args.episode / 'review/action-checks'
        files = review_files(folder)
        if not args.prepare and not files:
            raise ValueError('尚无逐动作审片记录，先加 --prepare 生成当版观察表')
        versions, tasks = snapshot(args.episode, args.video)
        if args.prepare:
            print(prepare(folder, files, versions, tasks))
        else:
            count = verify(files[-1], files, versions, tasks)
            print(f'当前导出的 {count} 项原速画面观察已核对、封存。{files[-1]}')
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'动作审片未放行：{error}\n')


if __name__ == '__main__':
    main()
