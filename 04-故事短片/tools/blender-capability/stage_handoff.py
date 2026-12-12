"""派发有前置签审的制作任务，交回实物，另派审者，按同版结论放行。"""
import argparse
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
from check_shotlist import TASK_PATH
import stage_contracts as contracts
from stage_runtime import STATE_DIR, host_thread


class GateError(ValueError):
    """本次派工或交接缺少有效授权。"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def fingerprint(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def actor_id(value):
    # A host task path or UUID identifies the assignment. bind() separately checks the live session.
    if TASK_PATH.fullmatch(value):
        return value
    try:
        return str(UUID(value))
    except ValueError:
        raise GateError(f'请使用实际子 Agent 的完整任务路径或 UUID：{value}') from None


@contextmanager
def locked(episode, *, write=False):
    """Lock the existing episode directory itself. Read-only diagnostics create no files."""
    episode = Path(episode).resolve(strict=True)
    fd = os.open(episode, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
        yield Ledger(episode)
    finally:
        os.close(fd)


def stage_ancestors(stage):
    found = set()
    pending = list(contracts.STAGES[stage].dependencies)
    while pending:
        parent = pending.pop()
        if parent not in found:
            found.add(parent)
            pending.extend(contracts.STAGES[parent].dependencies)
    return found


class Ledger:
    def __init__(self, episode):
        self.episode = episode
        self.folder = episode / STATE_DIR
        self.path = self.folder / 'ledger.json'
        if self.folder.is_symlink() or self.path.is_symlink():
            raise GateError('阶段记录须保存在本集实际目录内')
        if self.path.exists():
            data = json.loads(self.path.read_bytes())
            if not isinstance(data, dict) or data.get('version') != 1 or not isinstance(data.get('stages'), dict):
                raise GateError('阶段记录版本或结构无法识别')
            self.stages = data['stages']
        else:
            self.stages = {}
        self.approved = {}
        self.digests = {}

    @contextmanager
    def lease(self, stage, *, write, actor=None):
        """Keep one stage stable while its command (or a dependent command) runs."""
        name = f'{stage}.{hashlib.sha256(actor.encode()).hexdigest()[:16]}.lock' if actor else f'{stage}.lock'
        path = self.folder / name
        fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            try:
                fcntl.flock(fd, (fcntl.LOCK_EX if write else fcntl.LOCK_SH) | fcntl.LOCK_NB)
            except BlockingIOError:
                raise GateError(f'{stage} 仍有受管命令在使用本轮派工，请在其结束后重试') from None
            yield fd
        finally:
            os.close(fd)

    def save(self, stage, *, check_lease=True):
        self.folder.mkdir(exist_ok=True)
        # The outer exclusive ledger lock prevents another run from acquiring
        # a lease between this check and the atomic replacement.
        if check_lease:
            with self.lease(stage, write=True):
                pass
        with NamedTemporaryFile(dir=self.folder, delete=False) as stream:
            temp = Path(stream.name)
            try:
                stream.write(encoded({'version': 1, 'stages': self.stages}) + b'\n')
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()
                os.replace(temp, self.path)
            finally:
                temp.unlink(missing_ok=True)
        directory = os.open(self.folder, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)

    def relative(self, value, *, pending=False):
        rel = Path(value)
        if rel.is_absolute() or '..' in rel.parts or not rel.parts or rel.parts[0] == STATE_DIR:
            raise GateError(f'证据必须是本集内独立的相对文件路径：{value}')
        path = self.episode / rel
        if path.resolve(strict=not pending) != path or (not pending and not path.is_file()):
            raise GateError(f'需要无符号链接的本集实物文件：{value}')
        return rel.as_posix()

    def digest(self, value):
        rel = self.relative(value)
        path = self.episode / rel
        before = path.stat()
        stamp = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
        if not before.st_size:
            raise GateError(f'证据文件为空：{rel}')
        cached = self.digests.get(rel)
        if cached and cached[0] == stamp:
            return cached[1]
        h = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                h.update(block)
        after = path.stat()
        if stamp != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise GateError(f'核验期间文件已变化：{rel}')
        self.digests[rel] = stamp, h.hexdigest()
        return h.hexdigest()

    def files(self, paths):
        return {p: self.digest(p) for p in sorted({self.relative(v) for v in paths})}

    def verify_files(self, expected):
        for path, digest in expected.items():
            if self.digest(path) != digest:
                raise GateError(f'与本轮交件时的内容不同：{path}')

    def latest(self, stage):
        rows = self.stages.get(stage, [])
        if not rows:
            raise GateError(f'{stage} 尚无已派发的工作和独立签审')
        return rows[-1]

    def parents(self, stage, record=None):
        versions = {p: self.check(p)['receipt'] for p in contracts.STAGES[stage].dependencies}
        if record is not None and record['parents'] != versions:
            raise GateError(f'{stage} 所接上一步已换版，需要重新派工')
        return versions

    def ancestor_outputs(self, stage):
        return {p: self.approved[p]['outputs'] for p in sorted(stage_ancestors(stage))}

    def work_files(self, stage, outputs, record):
        evidence = contracts.evidence_paths(self.episode, stage, outputs, self.ancestor_outputs(stage))
        parts = [path for task in record.get('contributor_plan', {}).values() for path in task['outputs']]
        return self.files([*outputs.values(), *evidence, *parts])

    def validate_work(self, stage, record):
        self.verify_files(record['files'])
        outputs = record['outputs']
        if stage == 'assembly' and 'clean' in outputs:
            source = contracts.read_json(contracts.local(self.episode, outputs['clean'] + '.source.json'))
            if source.get('camera_receipt') != record['parents']['camera']:
                raise GateError('正式底片与本轮合装所获摄影签审回执不符')
        contracts.validate_current(self.episode, stage, outputs, self.ancestor_outputs(stage))
        if contracts.current_inputs(self.episode, stage, outputs) != record['work_context']:
            raise GateError(f'{stage} 对应的制作记录已经换版')
        if self.work_files(stage, outputs, record) != record['files']:
            raise GateError(f'{stage} 的交件或所引用证据已换版')

    def review_files(self, stage, record, report):
        paths = contracts.review_evidence_paths(self.episode, stage, record['outputs'], report)
        return self.files([report, *paths])

    def inspect_report(self, record, report, decision, expected_sha=None):
        raw = (self.episode / report).read_bytes()
        if expected_sha and hashlib.sha256(raw).hexdigest() != expected_sha:
            raise GateError('独审退件报告的内容已改变')
        data = json.loads(raw)
        expected = {key: record[key] for key in ('stage', 'attempt', 'reviewer', 'submission_sha256',
                                                 'reviewer_host', 'worker_host')}
        expected['decision'] = decision
        if not isinstance(data, dict) or any(data.get(key) != value for key, value in expected.items()):
            raise GateError('审查报告与本轮阶段、审者、交件摘要或决定不符')
        observations = data.get('observations')
        if not isinstance(observations, list) or not observations:
            raise GateError('审查报告需要 observations 记录实际所见')
        seen = set()
        placeholders = {'-', '—', '同上', '无', '待填', '通过', '已核', '已看', 'pass', 'ok', 'tbd'}
        for item in observations:
            if not isinstance(item, dict) or item.get('file') not in record['files']:
                raise GateError('每条审查意见须对应本轮实际交件或其封存依据')
            for field in ('at', 'observed'):
                value = item.get(field)
                if not isinstance(value, str) or not value.strip() or value.strip().casefold() in placeholders:
                    raise GateError(f'每条审查意见须填写具体的 {field}')
            if decision == 'pass' and re.search(r'待复核|待核实|未通过|待审查|待返工|未审查|未复核|未核实', item['observed']):
                raise GateError('仍有待定或未通过的观察，本轮不能签通过')
            if 'return_to' in item and (decision != 'fail' or not isinstance(item['return_to'], str) or item['return_to'] not in
                                        {record['stage'], *stage_ancestors(record['stage'])}):
                raise GateError('return_to 须指向本轮或实际签审的上游岗位')
            if 'sets' in item and (not isinstance(item['sets'], list) or not item['sets'] or
                                   any(not isinstance(v, str) or not re.fullmatch(r'S[0-9]+', v) for v in item['sets'])):
                raise GateError('退件 sets 须为场号数组，如 ["S2"]')
            if 'frames' in item:
                window = item['frames']
                if (not isinstance(window, list) or len(window) != 2 or any(type(n) is not int for n in window)
                        or not 0 <= window[0] < window[1]):
                    raise GateError('退件 frames 须为零起半开帧窗')
            seen.add(item['file'])
        if decision == 'pass' and not set(record['outputs'].values()) <= seen:
            raise GateError('独立审查尚未覆盖本轮每份交件')
        return observations

    def check(self, stage):
        if stage in self.approved:
            return self.approved[stage]
        record = self.latest(stage)
        if record['state'] != 'passed':
            raise GateError(f'{stage} 尚未独立审查通过，当前为 {record["state"]}')
        if record.get('receipt') != fingerprint({k: v for k, v in record.items() if k != 'receipt'}):
            raise GateError(f'{stage} 的签审记录不完整')
        self.check_identity_record(record)
        self.parents(stage, record)
        self.validate_work(stage, record)
        self.verify_files(record['review_files'])
        self.inspect_report(record, record['report'], 'pass')
        # Expensive reproduction (e.g. opening Blender) already ran at signing.
        # Re-resolve its evidence and compare every input with the signed bytes.
        if self.review_files(stage, record, record['report']) != record['review_files']:
            raise GateError(f'{stage} 的审查依据已经变化')
        self.approved[stage] = record
        return record

    def check_actor(self, actor, resume_host=None, stage=None):
        for name, rows in self.stages.items():
            for row in rows:
                if actor == row.get('reviewer'):
                    raise GateError(f'{actor} 已担任 {name} 的审查者，请另派独立子 Agent')
                if actor in (row['worker'], *row['contributors'], *row.get('retired_contributors', {})):
                    if resume_host and name == stage and self.participants(row).get(actor) == resume_host:
                        continue
                    raise GateError(f'{actor} 已参与 {name} 的制作，请核对派工身份')

    @staticmethod
    def participants(row, *, include_retired=False):
        members = dict(row.get('contributor_hosts', {}))
        if include_retired:
            members.update(row.get('retired_contributors', {}))
        if row.get('worker_host'):
            members[row['worker']] = row['worker_host']
        if row.get('reviewer_host'):
            members[row['reviewer']] = row['reviewer_host']
        return members

    def director(self, row=None):
        host = host_thread()
        if row is not None and row.get('director_host') != host:
            raise GateError('本轮只能由实际派工的导演会话调度，换导演续作请另开轮次')
        if any(host in self.participants(old, include_retired=True).values()
               for rows in self.stages.values() for old in rows):
            raise GateError('已参与制作或签审的宿主会话不能改名担任本集导演')
        return host

    def bind(self, row, actor):
        host = host_thread()
        if not row.get('director_host'):
            raise GateError('此轮没有实际宿主派工记录，请按现行流程重新派工')
        existing = self.participants(row).get(actor)
        if existing and existing != host:
            raise GateError(f'{actor} 已绑定另一实际宿主会话')
        resumed = row.get('resumed_hosts', {}).get(actor)
        if resumed and resumed != host:
            raise GateError('续修须由上一退件轮次的同一实际会话执行')
        for rows in self.stages.values():
            for old in rows:
                if host in (old.get('director_host'), old.get('review_director_host')):
                    raise GateError('导演宿主不能代为执行或签审')
                for member, used in self.participants(old, include_retired=True).items():
                    if host == used and (old is not row or member != actor):
                        if resumed == host and old['stage'] == row['stage'] and member == actor:
                            continue
                        raise GateError(f'该实际宿主已担任 {old["stage"]} 的 {member}，改名不能兼任')
        if existing:
            return False
        if actor == row['worker']:
            row['worker_host'] = host
        elif actor == row.get('reviewer'):
            row['reviewer_host'] = host
        else:
            row['contributor_hosts'][actor] = host
        return True

    def check_identity_record(self, row):
        crew = self.participants(row)
        expected = {row['worker'], row['reviewer'], *row['contributors']}
        hosts = [row.get('director_host'), *crew.values()]
        if (set(crew) != expected or not all(hosts) or len(set(hosts)) != len(hosts)
                or row.get('review_director_host') != row.get('director_host')):
            raise GateError(f'{row["stage"]} 缺实际且相互独立的执行、签审或导演宿主，请重开轮次')

    def packet(self, stage, row, actor):
        spec = contracts.STAGES[stage]
        worker = actor in (row['worker'], *row['contributors'])
        from stage_packet import handoff_packet
        packet = handoff_packet(self.episode, self.approved, spec, row, actor, worker)
        choices = contracts.visual_choices(self.episode, stage)
        if choices:
            packet['visual_choices'] = choices
        return packet

    def read_contributor_plan(self, name, contributors):
        if not name and not contributors:
            return {}
        if not name or not contributors:
            raise GateError('并行派工须同时提供 --contributor 和 --contributor-plan')
        plan = contracts.read_json(self.episode / self.relative(name))
        if set(plan) != set(contributors):
            raise GateError('协作者计划须恰好覆盖本轮登记的全部 --contributor')
        reserved = {path for row in self.approved.values() for path in row['files']}
        for actor, task in plan.items():
            if (not isinstance(task, dict) or not isinstance(task.get('scope'), str)
                    or not task['scope'].strip() or not isinstance(task.get('outputs'), list) or not task['outputs']):
                raise GateError(f'{actor} 须指定负责的场或帧段 scope，以及必交文件 outputs')
            outputs = [self.relative(path, pending=True) for path in task['outputs']]
            if len(outputs) != len(set(outputs)) or reserved.intersection(outputs):
                raise GateError(f'{actor} 的必交文件重复、与其他协作者冲突或覆盖已审上游')
            task['outputs'] = sorted(outputs)
            reserved.update(outputs)
        return plan

    def repair_source(self, stage, old, failed_attempt):
        # A separate verifier keeps downstream records out of the new worker packet.
        verifier = Ledger(self.episode)
        failed = next((rows[-1] for rows in verifier.stages.values() if rows and
                       rows[-1]['attempt'] == failed_attempt and rows[-1]['state'] == 'failed'), None)
        if not failed or not old:
            raise GateError('须指定当前有效的独审退件轮次')
        origin = failed['stage']
        verifier.check_identity_record(failed)
        if origin != stage:
            if stage not in stage_ancestors(origin) or old['state'] != 'passed':
                raise GateError('退件须来自以本轮签审版本为依据的下游')
            verifier.parents(origin, failed)
            if verifier.approved[stage]['attempt'] != old['attempt']:
                raise GateError('下游采用的签审轮次与当前版本不同')
        verifier.verify_files(failed['review_files'])
        findings = verifier.inspect_report(failed, failed['report'], 'fail', failed['review_files'][failed['report']])
        if origin != stage:
            targets = {item['return_to'] for item in findings if 'return_to' in item}
            if targets and stage not in targets:
                raise GateError('所选岗位没有对应的签审退件意见')
            findings = [item for item in findings if item.get('return_to', stage) == stage]
            verifier.verify_files({i['file']: failed['files'][i['file']] for i in findings})
        from stage_packet import locate_return
        findings = locate_return(findings, failed.get('contributor_plan', {}))
        return dict(stage=origin, attempt=failed_attempt, report=failed['report'],
                    reviewer=failed['reviewer'], review_files=failed['review_files'], findings=findings)

    def start(self, args):
        stage = args.stage
        worker = actor_id(args.actor)
        director = self.director()
        contributors = sorted({actor_id(value) for value in args.contributor} - {worker})
        parents = self.parents(stage)
        self.require_render_preflight(stage)
        contracts.validate_assignment(self.episode, stage, worker, approved=self.approved)
        plan = self.read_contributor_plan(args.contributor_plan, contributors)
        versions = self.stages.setdefault(stage, [])
        old = versions[-1] if versions else None
        if args.replace:
            if not old or args.attempt != old['attempt']:
                raise GateError('换版前须用 --attempt 指定当前轮次，防止覆盖新的派工')
        elif args.attempt:
            raise GateError('只有 --replace 换版时才指定被替换的 --attempt')
        elif old and old['state'] != 'failed':
            requested_source = args.resume_repair or args.return_from
            if requested_source and requested_source != old.get('repair', {}).get('attempt'):
                raise GateError('续修须指定本轮实际退件来源')
            if (old['state'] == 'working' and old['worker'] == worker and old['parents'] == parents
                    and old['contributors'] == contributors and old.get('director_host') == director
                    and old.get('contributor_plan', {}) == plan):
                return self.packet(stage, old, worker)
            raise GateError(f'{stage} 已有轮次 {old["attempt"]}，需要换版请显式 --replace --attempt 当前ID')
        if plan and 'direction' in self.approved:
            from stage_packet import BEATS, rows, select_beats
            path = self.episode / self.approved['direction']['outputs']['shotlist']
            beats = rows(path, '逐拍分镜', BEATS)
            for task in plan.values():
                select_beats(task, beats)
        failed_attempt = args.resume_repair or args.return_from
        if not failed_attempt and old and old['state'] == 'failed':
            failed_attempt = old['attempt']
        repair = self.repair_source(stage, old, failed_attempt) if failed_attempt else None
        resumed = {}
        if args.resume_repair:
            if old['parents'] != parents:
                raise GateError('前置签审已换版，请派新会话')
            previous = self.participants(old)
            if worker == old['worker']:
                if worker not in previous:
                    raise GateError('退件轮次缺少原作者的宿主绑定，请派新会话')
                resumed[worker] = previous[worker]
            for member in contributors:
                past = old.get('contributor_plan', {}).get(member)
                if past and member in previous and all(plan[member].get(k) == past.get(k)
                                                       for k in ('scope', 'sets', 'frames')):
                    resumed[member] = previous[member]
            if not resumed:
                raise GateError('没有与退件轮次同职责同范围的制作会话')
        for participant in [worker, *contributors]:
            self.check_actor(participant, resumed.get(participant), stage)
        record = {'stage': stage, 'attempt': str(uuid4()), 'worker': worker, 'contributors': contributors,
                  'director_host': director, 'contributor_hosts': {}, 'parents': parents, 'state': 'working',
                  'started_at': now()}
        if resumed:
            record['resumed_hosts'] = resumed
        if plan:
            record.update(contributor_plan=plan, contributor_results={})
        if repair:
            record['repair'] = repair
        packet = self.packet(stage, record, worker)
        versions.append(record)
        self.save(stage)
        return packet

    def authorized(self, args):
        row = self.latest(args.stage)
        if args.attempt != row['attempt']:
            raise GateError(f'{args.stage} 派工已过期，当前轮次为 {row["attempt"]}')
        self.parents(args.stage, row)
        self.require_render_preflight(args.stage)
        contracts.validate_assignment(self.episode, args.stage, row['worker'], approved=self.approved)
        return row

    def require_render_preflight(self, stage):
        if stage != 'assembly':
            return
        camera = self.approved['camera']['outputs']
        if 'caption_preview' not in camera:
            raise GateError('旧摄影签审可核验原片。新合装开工前须重新交摄影预演与字幕并获独立签审')
        source = contracts.read_json(self.episode / (camera['preview'] + '.source.json'))
        if 'reused_preview_sha256' in source:
            raise GateError('旧版补渲回执无法证明复用帧同源，请重出预演并独立签审后再开合装')

    def contributor_plan(self, row):
        plan = row.get('contributor_plan', {})
        if set(plan) != set(row['contributors']):
            raise GateError('旧协作者工作单缺逐项交件计划，请换轮次后按现行方式派工')
        return plan

    def replace_contributor(self, args):
        row = self.authorized(args)
        self.director(row)
        old, new = actor_id(args.actor), actor_id(args.replacement)
        plan = self.contributor_plan(row)
        if row['state'] != 'working' or old not in plan:
            raise GateError('只能更换仍在制作中的当轮协作者')
        results = row['contributor_results']
        if results.get(old, {}).get('state') == 'complete':
            raise GateError('该协作者已完成，直接沿用已验收交件')
        self.check_actor(new)
        plan[new] = plan.pop(old)
        row['contributors'] = sorted(plan)
        row.setdefault('retired_contributors', {})[old] = row['contributor_hosts'].pop(old, None)
        results.pop(old, None)
        self.save(args.stage)
        return self.packet(args.stage, row, new)

    def submit(self, args):
        row = self.authorized(args)
        if actor_id(args.actor) != row['worker']:
            raise GateError('交件须由本轮派工的执行者提交')
        self.bind(row, row['worker'])
        outputs = {}
        for pair in args.output:
            role, sep, value = pair.partition('=')
            if not sep or role in outputs:
                raise GateError(f'交件用唯一的 ROLE=PATH：{pair}')
            outputs[role] = self.relative(value)
        expected = set(contracts.STAGES[args.stage].outputs)
        if set(outputs) != expected:
            raise GateError(f'{args.stage} 需要的交件：{", ".join(sorted(expected))}')
        if len(set(outputs.values())) != len(outputs):
            raise GateError('不同交件项须各自交实际文件')
        if row['state'] != 'working':
            if row.get('outputs') == outputs and row['state'] in ('submitted', 'reviewing', 'passed'):
                self.validate_work(args.stage, row)
                return self.summary(row, args.actor)
            raise GateError(f'本轮已 {row["state"]}，更换交件需重开轮次')
        with self.lease(args.stage, write=True):
            pass
        for actor, task in self.contributor_plan(row).items():
            result = row['contributor_results'].get(actor, {})
            if (actor not in row['contributor_hosts'] or result.get('state') != 'complete'
                    or set(result.get('files', {})) != set(task['outputs'])):
                raise GateError(f'{actor} 的 {task["scope"]} 尚无成功交件，请从实际协作者会话运行 run --complete')
            self.verify_files(result['files'])
        files = self.work_files(args.stage, outputs, row)
        context = contracts.current_inputs(self.episode, args.stage, outputs)
        candidate = dict(row, outputs=outputs, files=files, work_context=context)
        contracts.validate_submission(self.episode, args.stage, outputs, self.ancestor_outputs(args.stage))
        self.validate_work(args.stage, candidate)
        row.update(outputs=outputs, files=files, work_context=context,
                   submission_sha256=fingerprint({'outputs': outputs, 'files': files, 'work_context': context}),
                   submitted_at=now(), state='submitted')
        self.save(args.stage)
        return self.summary(row, args.actor)

    def review(self, args):
        row = self.authorized(args)
        director = self.director(row)
        if not row.get('worker_host'):
            raise GateError('本轮尚无实际执行者宿主的交件')
        actor = actor_id(args.actor)
        if row['state'] == 'reviewing' and actor == row['reviewer']:
            self.validate_work(args.stage, row)
            return self.packet(args.stage, row, actor)
        if row['state'] != 'submitted':
            raise GateError(f'{args.stage} 尚无可以新派独立审查的交件，当前为 {row["state"]}')
        self.check_actor(actor)
        self.validate_work(args.stage, row)
        row.update(state='reviewing', reviewer=actor, review_director_host=director, review_started_at=now())
        packet = self.packet(args.stage, row, actor)
        self.save(args.stage)
        return packet

    def decide(self, args):
        row = self.authorized(args)
        actor = actor_id(args.actor)
        if actor != row.get('reviewer'):
            raise GateError('结论须由本轮独立审查者签发')
        self.bind(row, actor)
        self.check_identity_record(row)
        report = self.relative(args.report)
        state = {'pass': 'passed', 'fail': 'failed'}[args.result]
        if state == row['state'] and report == row.get('report'):
            if state == 'passed':
                self.check(args.stage)
            else:
                self.verify_files(row['review_files'])
            return self.summary(row, actor)
        if row['state'] != 'reviewing':
            raise GateError('该轮次没有待签发的审查')
        if report in row['files']:
            raise GateError('请另交本轮独立审查记录')
        digest = self.digest(report)
        findings = self.inspect_report(row, report, args.result, digest)
        if state == 'passed':
            self.validate_work(args.stage, row)
            files = self.review_files(args.stage, row, report)
            contracts.validate_review(self.episode, args.stage, row['outputs'], report)
            self.validate_work(args.stage, row)
            if files != self.review_files(args.stage, row, report):
                raise GateError('独立审查的依据在签审期间已变化')
        else:
            files = {report: digest}
            row['findings'] = findings
        if self.digest(report) != digest:
            raise GateError('独立审查报告在签审期间已变化')
        row.update(report=report, review_files=files, state=state, decided_at=now())
        if state == 'passed':
            row['receipt'] = fingerprint(row)
        self.save(args.stage)
        return self.summary(row, actor)

    @staticmethod
    def summary(row, actor=None):
        return {key: row[key] for key in ('stage', 'attempt', 'state', 'worker', 'reviewer', 'director_host',
                                          'worker_host', 'reviewer_host', 'report', 'receipt')
                if key in row} | ({'actor': actor} if actor else {})

    def status(self, stage):
        if stage not in self.stages:
            return {'stage': stage, 'state': 'unstarted'}
        row = self.latest(stage)
        result = self.summary(row)
        if row['contributors']:
            recorded = row.get('contributor_results', {})
            result['contributor_results'] = {actor: recorded.get(actor, {'state': 'pending'})
                                             for actor in row['contributors']}
        try:
            if row['state'] == 'passed':
                self.check(stage)
            elif row['state'] != 'failed':
                self.parents(stage, row)
                if 'outputs' in row:
                    self.validate_work(stage, row)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            result.update(state='stale', recorded_state=row['state'], reason=str(exc))
        return result

    def launch(self, args, command, leases, temp):
        row = self.authorized(args)
        actor = actor_id(args.actor)
        if row['state'] == 'working' and actor in (row['worker'], *row['contributors']):
            pass
        elif row['state'] == 'reviewing' and actor == row['reviewer']:
            self.validate_work(args.stage, row)
        else:
            raise GateError('只可凭本轮有效的执行或独立审查派工启动命令')
        contributor = actor in row['contributors']
        if contributor:
            self.contributor_plan(row)
        elif args.complete:
            raise GateError('run --complete 只用于协作者交件')
        descriptors = [leases.enter_context(self.lease(name, write=False)) for name in self.approved]
        # Shared stage lease lets registered --contributor subagents run concurrently
        # while still blocking state transitions (submit/replace/decide) until all exit.
        descriptors.append(leases.enter_context(self.lease(args.stage, write=False)))
        active = leases.enter_context(self.lease(args.stage, write=True, actor=actor))
        descriptors.append(active)
        newly_bound = self.bind(row, actor)
        if contributor:
            row['contributor_results'][actor] = {'state': 'running'}
        if newly_bound or contributor:
            self.save(args.stage, check_lease=False)
        path = Path(temp) / 'task.json'
        path.write_bytes(encoded(self.packet(args.stage, row, actor)))
        token = secrets.token_hex(32)
        os.ftruncate(active, 0)
        os.write(active, hashlib.sha256(token.encode()).hexdigest().encode())
        environment = dict(os.environ, XVIDEO_STAGE=args.stage, XVIDEO_STAGE_ATTEMPT=row['attempt'],
                           XVIDEO_STAGE_ACTOR=actor, XVIDEO_STAGE_PACKET=str(path), XVIDEO_STAGE_TOKEN=token)
        try:
            process = subprocess.Popen(command, cwd=self.episode, env=environment, pass_fds=descriptors)
        except OSError:
            if contributor:
                self.finish_run(args, 1)
            raise
        return process, contributor

    def finish_run(self, args, returncode):
        # Reload under the episode lock while the same worker and stage leases
        # are still held. Another contributor may have finished in the meantime.
        row = self.latest(args.stage)
        actor = actor_id(args.actor)
        result = {'state': 'failed' if returncode else 'pending', 'returncode': returncode}
        row['contributor_results'][actor] = result
        try:
            if not returncode and args.complete:
                result.update(state='complete', files=self.files(row['contributor_plan'][actor]['outputs']))
        except (OSError, ValueError):
            result['state'] = 'failed'
            raise
        finally:
            self.save(args.stage, check_lease=False)


@contextmanager
def release_guard(episode, candidate):
    """Recheck the whole decision chain and retain its shared lock through delivery."""
    try:
        with locked(episode) as ledger:
            stage = contracts.RELEASE_STAGE
            record = ledger.check(stage)
            video = Path(candidate)
            if not video.is_absolute() and not video.exists():
                video = ledger.episode / video
            video = video.resolve(strict=True)
            if not video.is_relative_to(ledger.episode) or video.suffix.lower() != '.mp4':
                raise GateError('交片须使用本集已审 MP4')
            source = record['outputs'][contracts.RELEASE_ROLE]
            if ledger.digest(video.relative_to(ledger.episode)) != record['files'][source]:
                raise GateError('拟交影片与独立审查通过的影片不同')
            yield record
            # The lock excludes managed replacements. Detect independent file edits
            # during copying as well, before a caller can receive the output path.
            ledger.approved.clear()
            ledger.check(stage)
            if ledger.digest(video.relative_to(ledger.episode)) != record['files'][source]:
                raise GateError('交付期间拟交影片已变化')
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
        if isinstance(exc, GateError):
            raise
        raise GateError(str(exc)) from exc


def require_release(episode, candidate):
    with release_guard(episode, candidate) as record:
        return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('episode', type=Path)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('start', 'submit', 'review', 'decide', 'run', 'replace-contributor', 'packet', 'check', 'status'):
        sub = commands.add_parser(name)
        sub.add_argument('stage', choices=contracts.STAGES, nargs='?' if name == 'status' else None)
        if name in ('start', 'submit', 'review', 'decide', 'run', 'replace-contributor', 'packet'):
            sub.add_argument('--actor', required=True)
            sub.add_argument('--attempt', required=name != 'start')
        if name == 'start':
            sub.add_argument('--contributor', action='append', default=[])
            sub.add_argument('--contributor-plan')
            sub.add_argument('--replace', action='store_true')
            repair_group = sub.add_mutually_exclusive_group()
            repair_group.add_argument('--resume-repair', metavar='FAILED_ATTEMPT')
            repair_group.add_argument('--return-from', metavar='FAILED_ATTEMPT')
        if name == 'run':
            sub.add_argument('--complete', action='store_true')
        if name == 'replace-contributor':
            sub.add_argument('--replacement', required=True)
        if name == 'submit':
            sub.add_argument('--output', action='append', default=[], metavar='ROLE=PATH')
        if name == 'decide':
            sub.add_argument('--report', required=True)
            sub.add_argument('--result', required=True, choices=('pass', 'fail'))
    argv = list(sys.argv[1:] if argv is None else argv)
    divider = argv.index('--') if '--' in argv else len(argv)
    command = argv[divider + 1:]
    args = parser.parse_args(argv[:divider])
    if args.command == 'start' and args.stage == 'brief':
        print('整集开工前请告知创作者：作者在 macOS 上用 AGY 实测一轮约 10–12 小时，约用 Gemini Ultra 5x 周额度的 50%。实际用量随作品和返修变化。', file=sys.stderr)
    if (args.command == 'run') != bool(command):
        parser.error('run 命令需要 -- COMMAND [ARGS...]')
    try:
        if args.command == 'run':
            with ExitStack() as leases, TemporaryDirectory() as temp:
                with locked(args.episode, write=True) as ledger:
                    process, contributor = ledger.launch(args, command, leases, temp)
                returncode = process.wait()
                if contributor:
                    with locked(args.episode, write=True) as ledger:
                        ledger.finish_run(args, returncode)
                return returncode
        with locked(args.episode, write=args.command not in ('check', 'status', 'packet')) as ledger:
            if args.command == 'check':
                result = ledger.check(args.stage)
            elif args.command == 'packet':
                row = ledger.authorized(args)
                if args.actor not in (row['worker'], *row['contributors'], row.get('reviewer')):
                    raise GateError('须指定本轮已派岗位')
                host = host_thread()
                if host != row.get('director_host') and host != ledger.participants(row).get(args.actor):
                    raise GateError('精简工作单只能由本轮导演或已绑定的本人领取')
                result = ledger.packet(args.stage, row, args.actor)
            elif args.command == 'status':
                result = ledger.status(args.stage) if args.stage else {s: ledger.status(s) for s in contracts.STAGES}
            else:
                result = getattr(ledger, args.command.replace('-', '_'))(args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(1, f'阶段交接被拦截：{exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
