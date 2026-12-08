import json
from pathlib import Path
import sys
import tempfile
import unittest

import test_stage_handoff as fixture
from test_stage_handoff import BRIEF, fixture_host

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(TOOLS))
from stage_packet import handoff_packet
from stage_contracts import STAGES


class RepairPackets(unittest.TestCase):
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
            packet = handoff_packet(p,approved,STAGES['set-art'],row,'a',True)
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
