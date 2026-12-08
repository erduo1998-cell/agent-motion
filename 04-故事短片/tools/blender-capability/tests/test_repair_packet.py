import json
from pathlib import Path
import sys
import tempfile
import unittest

import test_stage_handoff as fixture
from test_stage_handoff import BRIEF, fixture_host

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(TOOLS))
from stage_packet import handoff_packet, locate_return
from stage_contracts import STAGES


class RepairPackets(unittest.TestCase):
    def downstream_review(self):
        harness = fixture.StageHandoffTests()
        harness.setUp()
        self.addCleanup(harness.doCleanups)
        upstream = harness.review_job('brief', BRIEF)
        harness.accepted(*harness.decide_args('brief', upstream['actor'], upstream['attempt'], 'pass',
                                              harness.write_report(upstream)))
        outputs = {key: f'writing/v1/{key}.md' for key in ('script', 'sources', 'handoff')}
        for path in outputs.values():
            (harness.episode / path).write_text('纸轮转动一格。', encoding='utf-8')
        downstream = harness.review_job('script', outputs)
        report = harness.write_report(downstream, 'fail')
        return harness, upstream, downstream, report

    def test_downstream_return_verifies_report_and_routed_evidence(self):
        harness, upstream, downstream, report = self.downstream_review()
        path = harness.episode / report
        data = json.loads(path.read_bytes())
        finding = data['observations'][0]
        decision = harness.decide_args('script', downstream['actor'], downstream['attempt'], 'fail', report)
        for field, value in [('return_to', 'camera'), ('sets', []), ('frames', [True, 4]), ('frames', [4, 4])]:
            with self.subTest(field=field, value=value):
                finding[field] = value
                path.write_text(json.dumps(data), encoding='utf-8')
                harness.refused(*decision)
                del finding[field]
        finding.update(return_to='brief', at='S2 第 6 帧', observed='纸轮形状与简报不符',
                       sets=['S2'], frames=[5, 7])
        data['observations'][1].update(return_to='script', observed='另一句需要修改')
        path.write_text(json.dumps(data), encoding='utf-8')
        harness.accepted(*decision)
        start = ['start', 'brief', '--actor', upstream['worker'], '--replace', '--attempt', upstream['attempt']]
        harness.refused(*start, '--resume-repair', upstream['attempt'])
        for file in (report, finding['file']):
            with self.subTest(file=str(file)):
                material = harness.episode / file
                old_bytes = material.read_bytes()
                material.write_bytes(old_bytes + b' ')
                harness.refused(*start, '--resume-repair', downstream['attempt'])
                material.write_bytes(old_bytes)
        repaired = harness.accepted(*start, '--resume-repair', downstream['attempt'])
        self.assertEqual(repaired['repair']['stage'], 'script')
        self.assertNotEqual(repaired['attempt'], upstream['attempt'])
        locations = repaired['repair']['locations']
        self.assertEqual([entry['file'] for entry in locations],
                         [finding['file'], data['observations'][2]['file']])
        self.assertEqual(locations[0]['frames'], [5, 7])
        self.assertNotIn('script', repaired['inputs'])
        harness.refused(*harness.worker_cmd('brief', upstream['worker'], repaired['attempt']),
                        host=fixture_host(downstream['worker']))
        harness.submit('brief', upstream['worker'], repaired['attempt'], BRIEF)
        reviewer = '/claude/new-review'
        job = harness.review('brief', reviewer, repaired['attempt'])
        harness.accepted(*harness.decide_args('brief', reviewer, job['attempt'], 'pass', harness.write_report(job)))
        harness.refused('start', 'brief', '--actor', upstream['worker'], '--replace', '--attempt', job['attempt'],
                        '--resume-repair', downstream['attempt'])

    def test_return_from_with_new_author_and_legacy_report(self):
        harness, upstream, downstream, report = self.downstream_review()
        harness.accepted(*harness.decide_args('script', downstream['actor'], downstream['attempt'], 'fail', report))
        start = ['start', 'brief', '--replace', '--attempt', upstream['attempt'],
                 '--return-from', downstream['attempt']]
        harness.refused(*start, '--actor', upstream['worker'])
        author = '/workbuddy/new-author'
        job = harness.accepted(*start, '--actor', author)
        self.assertEqual(len(job['repair']['locations']), 3)
        harness.refused(*harness.worker_cmd('brief', author, job['attempt']), host=fixture_host(upstream['worker']))
        harness.submit('brief', author, job['attempt'], BRIEF)

    def test_return_to_only_the_stage_named_by_the_reviewer(self):
        harness, upstream, downstream, report = self.downstream_review()
        path = harness.episode / report
        data = json.loads(path.read_bytes())
        for item in data['observations']:
            item['return_to'] = 'script'
        path.write_text(json.dumps(data), encoding='utf-8')
        harness.accepted(*harness.decide_args('script', downstream['actor'], downstream['attempt'], 'fail', report))
        result = harness.refused('start', 'brief', '--actor', upstream['worker'], '--replace', '--attempt',
                                 upstream['attempt'], '--resume-repair', downstream['attempt'])
        self.assertIn('没有对应的签审退件意见', result.stderr)

    def test_reuse_only_after_independent_return(self):
        harness = fixture.StageHandoffTests()
        with tempfile.TemporaryDirectory() as tmp:
            harness.episode = Path(tmp)
            harness.marker = Path(tmp)/'worker-started'
            for path in BRIEF.values():
                target = harness.episode/path
                target.parent.mkdir(exist_ok=True,parents=True)
                target.write_text('<!-- story-brief-v2 -->\n测试简报与证据')
            first = harness.review_job('brief', BRIEF)
            harness.accepted(*harness.decide_args('brief',first['actor'],first['attempt'],'fail',
                                                 harness.write_report(first,'fail')))
            start = ['start','brief','--actor',first['worker']]
            harness.refused(*start)
            harness.refused(*start,'--resume-repair','wrong')
            second = harness.accepted(*start,'--resume-repair',first['attempt'])
            self.assertNotEqual(first['attempt'],second['attempt'])
            cmd = harness.worker_cmd('brief',first['worker'],second['attempt'])
            harness.refused(*cmd,host=fixture_host('/root/impostor'))
            harness.refused(*cmd,host=fixture_host(first['actor']))
            harness.submit('brief',first['worker'],second['attempt'],BRIEF)
            harness.refused('review','brief','--actor',first['actor'],'--attempt',second['attempt'])
            review = harness.review('brief','/root/independent2',second['attempt'])
            harness.accepted(*harness.decide_args('brief',review['actor'],second['attempt'],'pass',harness.write_report(review)))
            harness.refused('start','script','--actor',first['worker'])
            third = harness.start('script','/root/new_work')
            harness.refused(*harness.worker_cmd('script','/root/new_work',third),host=fixture_host(first['worker']))

    def test_only_same_contributor_assignment_can_resume(self):
        harness = fixture.StageHandoffTests()
        with tempfile.TemporaryDirectory() as tmp:
            harness.episode = Path(tmp)
            for path in BRIEF.values():
                target = harness.episode / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("<!-- story-brief-v2 -->\n测试材料", encoding="utf-8")
            author, member, reviewer = "/demo/writer", "/demo/research", "/demo/review"
            args = harness.contributor_args({member: "source.md"})
            first = harness.accepted("start", "brief", "--actor", author, *args)["attempt"]
            run = harness.invoke(*harness.contributor_command(member, first, "source.md"))
            self.assertEqual(run.returncode, 0, run.stderr)
            harness.submit("brief", author, first, BRIEF)
            job = harness.review("brief", reviewer, first)
            harness.accepted(*harness.decide_args("brief", reviewer, first, "fail", harness.write_report(job, "fail")))
            start = ["start", "brief", "--actor", "/demo/new-author", *args, "--resume-repair", first]
            plan_file = harness.episode / "contributor-plan.json"
            original = plan_file.read_bytes()
            changed = json.loads(original)
            changed[member]["scope"] = "different task"
            plan_file.write_text(json.dumps(changed), encoding="utf-8")
            harness.refused(*start)
            plan_file.write_bytes(original)
            second = harness.accepted(*start)["attempt"]
            command = harness.contributor_command(member, second, "source.md")
            harness.refused(*command, host=fixture_host("/demo/new-member"))
            run = harness.invoke(*command)
            self.assertEqual(run.returncode, 0, run.stderr)

    def test_host_task_paths_work_in_shotlist_and_packet_commands(self):
        from check_shotlist import owner
        harness = fixture.StageHandoffTests()
        with tempfile.TemporaryDirectory() as tmp:
            harness.episode = Path(tmp)
            author, reviewer = "/workbuddy/task-12", "/claude/agent-A"
            for role in (author, reviewer):
                self.assertEqual(owner(role), role)
            for path in BRIEF.values():
                target = harness.episode / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("<!-- story-brief-v2 -->\n公开测试材料", encoding="utf-8")
            attempt = harness.start("brief", author)
            packet = ["packet", "brief", "--actor", author, "--attempt", attempt]
            director = harness.accepted(*packet)
            self.assertEqual(director["actor"], author)
            self.assertEqual(director["skill"], "am-write-narration")
            harness.refused(*packet, host=fixture_host(reviewer))
            harness.submit("brief", author, attempt, BRIEF)
            self.assertEqual(harness.invoke(*packet, host=fixture_host(author)).returncode, 0)
            review = harness.review("brief", reviewer, attempt)
            self.assertEqual(set(review["evidence"]), set(BRIEF.values()))
            self.assertNotIn("contributor_plan", review)
            self.assertNotIn("upstream", review)

    def test_per_scene_packet_selects_only_its_cues_and_joins(self):
        from check_shotlist import BEATS, JOINS
        from stage_packet import select_beats
        def table(name, columns, rows):
            return '\n'.join([f'## {name}', '| '+' | '.join(columns)+' |',
                              '| '+' | '.join(['---']*len(columns))+' |',
                              *['| '+' | '.join(r)+' |' for r in rows]])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p/'PRODUCTION.md').write_text('# test')
            (p/'shotlist.md').write_text(table('逐拍分镜',BEATS,[
                [f'B{i}',f'S{i}',str(i),'原句',f'[{i-1},{i})','作者','起','变','终','取景'] for i in (1,2,3)
            ])+'\n'+table('相邻接点',JOINS,[['B1','B2','甲','[0,2)','前','中','后'],['B2','B3','乙','[1,3)','前','中','后']]))
            (p/'t.srt').write_text('\n\n'.join(f'{i}\n00:00:00,000 --> 00:00:00,020\n句{i}' for i in (1,2,3)))
            approved = {k: dict(attempt='a',receipt='r',state='passed',worker='w',reviewer='q',outputs=outputs)
                        for k,outputs in [('direction',{'shotlist':'shotlist.md'}),('alignment',{'srt':'t.srt'})]}
            row = dict(stage='set-art',worker='w',contributors=['a'],contributor_plan={'a':dict(scope='S2',outputs=['s2.blend'])})
            row['repair'] = dict(attempt='failed', report='review.json', findings=locate_return([
                dict(file='v1/full.mp4', at='B2 手部', observed='镜头裁了手', sets=['S2']),
                dict(file='v1/full.mp4', at='字幕下缘', observed='字幕撞亮斑'),
                dict(file='v1/frame.blend', at='第一帧', observed='纸面有重影', frames=[0, 1]),
                dict(file='v1/full.mp4', at='S2 后一帧', observed='异场帧窗', sets=['S2'], frames=[2, 3]),
                dict(file='v1/S1-old.blend', at='左边缘', observed='折缝发白'),
                dict(file='v1/S2-old.blend', at='前景', observed='扶手挡住手腕')], {
                    'old1': dict(scope='S1', outputs=['v1/S1-old.blend']),
                    'old2': dict(scope='S2', outputs=['v1/S2-old.blend'])}))
            packet = handoff_packet(p,approved,STAGES['set-art'],row,'a',True)
            self.assertEqual([item['excerpt'] for item in packet['repair']['locations']],
                             ['镜头裁了手', '字幕撞亮斑', '扶手挡住手腕'])
            beats = [[f'B{i}', f'S{i}', str(i), '词', f'[{i-1},{i})'] for i in (1, 2, 3)]
            self.assertEqual(select_beats({'scope': 'S1', 'sets': [], 'frames': [1, 2]}, beats), [beats[1]])
            for invalid_sets in ('S2', [None], [['S2']]):
                with self.assertRaises(ValueError):
                    select_beats({'scope': 'S2', 'sets': invalid_sets}, beats)
            self.assertEqual([b['SET'] for b in packet['beats']],['S2'])
            self.assertEqual(len(packet['joins']),2)
            self.assertEqual(len(packet['srt']),1)
            self.assertTrue(packet['srt'][0].endswith('句2'))
            self.assertNotIn('upstream',packet)
            self.assertNotIn('contributor_plan',packet)
