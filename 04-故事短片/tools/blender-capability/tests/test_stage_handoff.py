"""Dispatch through the public CLI. All approvals in these fixtures are simulated."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
from selectors import DefaultSelector, EVENT_READ
import subprocess
import sys
import tempfile
import unittest
from uuid import NAMESPACE_OID, uuid5


TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from story_host import NATIVE

GATE = TOOLS / "stage_handoff.py"
BRIEF = {"brief": "writing/v1/brief.md", "evidence": "writing/v1/evidence.md"}


def fixture_environment(**overrides):
    """Keep tools and paths from the runner but use only the simulated job's identity."""
    keys = set(NATIVE.values()) | {"ANTIGRAVITY_SOURCE_METADATA"}
    env = {key: value for key, value in os.environ.items() if key not in keys}
    env.update(overrides)
    return env


def fixture_host(actor):
    """Stand in for the stable host UUID a real Codex session supplies."""
    return str(uuid5(NAMESPACE_OID, "xvideo-test:" + actor))


class StageHandoffTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.episode = Path(temp.name) / "test-episode"
        self.episode.mkdir()
        self.marker = Path(temp.name) / "worker-started.txt"
        for role, path in BRIEF.items():
            target = self.episode / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("<!-- story-brief-v2 -->\n测试简报" if role == "brief" else "测试事实依据", encoding="utf-8")

    def invoke(self, *args, episode=None, host=None, antigravity=False):
        if host is None:
            actor = args[args.index("--actor") + 1] if args[0] in ("run", "submit", "decide") else "/root"
            host = fixture_host(actor)
        env = fixture_environment()
        if host:
            if antigravity:
                env["ANTIGRAVITY_SOURCE_METADATA"] = json.dumps({"tool": {"conversationId": host}})
            else:
                env["CODEX_THREAD_ID"] = host
        return subprocess.run(
            [sys.executable, "-B", str(GATE), str(episode or self.episode), *args],
            capture_output=True, text=True, timeout=60, env=env,
        )

    def accepted(self, *args):
        response = self.invoke(*args)
        self.assertEqual(response.returncode, 0, response.stderr)
        return json.loads(response.stdout)

    def refused(self, *args, episode=None, host=None, antigravity=False):
        response = self.invoke(*args, episode=episode, host=host, antigravity=antigravity)
        self.assertNotEqual(response.returncode, 0, response.stdout)
        self.assertNotIn("Traceback", response.stderr)
        return response

    def start(self, stage, actor):
        return self.accepted("start", stage, "--actor", actor)["attempt"]

    def contributor_args(self, assignments):
        plan = self.episode / "contributor-plan.json"
        plan.write_text(json.dumps({actor: {"scope": f"SET {index}", "outputs": [output]}
                                    for index, (actor, output) in enumerate(assignments.items(), 1)}))
        return ["--contributor-plan", plan.name,
                *(flag for actor in assignments for flag in ("--contributor", actor))]

    def contributor_command(self, actor, attempt, output):
        return ["run", "brief", "--actor", actor, "--attempt", attempt, "--complete", "--",
                sys.executable, "-c", "from pathlib import Path; import sys; Path(sys.argv[1]).write_text('done')", output]

    def submit(self, stage, actor, attempt, files):
        args = ["submit", stage, "--actor", actor, "--attempt", attempt]
        for role, path in files.items():
            args.extend(["--output", f"{role}={path}"])
        return self.accepted(*args)

    def worker_cmd(self, stage, actor, attempt):
        return ["run", stage, "--actor", actor, "--attempt", attempt, "--",
                sys.executable, "-c",
                "from pathlib import Path; import sys; Path(sys.argv[1]).touch()",
                str(self.marker)]

    def review(self, stage, reviewer, attempt):
        return self.accepted("review", stage, "--actor", reviewer, "--attempt", attempt)

    def decide_args(self, stage, reviewer, attempt, decision, report):
        return ["decide", stage, "--actor", reviewer, "--attempt", attempt,
                "--result", decision, "--report", str(report)]

    def write_report(self, job, decision="pass"):
        # Deterministic exercise of the gate protocol, never a human or visual sign-off.
        report = Path("reviews") / (job["attempt"] + ".json")
        data = {"stage": job["stage"], "attempt": job["attempt"], "reviewer": job["actor"],
                "decision": decision, "submission_sha256": job["submission_sha256"],
                "worker_host": job["worker_host"], "reviewer_host": fixture_host(job["actor"]),
                "observations": [
                    {"file": name, "at": "测试材料第1项", "observed": "临时夹具的独立审查观察记录"}
                    for name in job["outputs"].values()]}
        (self.episode / report).parent.mkdir(exist_ok=True)
        (self.episode / report).write_text(json.dumps(data, ensure_ascii=False))
        return report

    def review_job(self, stage, outputs):
        author = "/root/" + stage.replace("-", "_") + "_author"
        reviewer = author.replace("_author", "_reviewer")
        attempt = self.start(stage, author)
        self.submit(stage, author, attempt, outputs)
        return self.review(stage, reviewer, attempt)

    def approve(self, stage, files):
        job = self.review_job(stage, files)
        report = self.write_report(job)
        self.accepted(*self.decide_args(stage, job["actor"], job["attempt"], "pass", report))
        return report

    def test_presentation_and_material_can_be_selected_independently(self):
        from stage_handoff import Ledger, contracts
        record = self.episode / "PRODUCTION.md"
        original = "视觉规范：现场关系与辨认 v4\n人物画法：stickman\n选择依据：原版火柴人\n消息出处：本集委托\n"
        row = {"worker": "/root/shot_author", "contributors": []}
        ledger = Ledger(self.episode)
        scope_context = {"视觉规范": "现场关系与辨认 v4", "人物画法": "stickman",
                         "选择依据": "原版火柴人", "消息出处": "本集委托"}
        for mode, surface in ((None, None), ("", ""), ("立体纸艺长镜头", ""),
                              ("", "MAT-PAPER-STOCK@v01"), ("立体纸艺长镜头", "金属拉丝")):
            with self.subTest(mode=mode, surface=surface):
                fields = {"展示方式": mode, "场景材质": surface}
                record.write_text(original + "".join(f"{k}：{v}\n" for k, v in fields.items() if v is not None))
                selected = {k: v for k, v in fields.items() if v}
                directing = {"展示方式": mode} if mode else {}
                self.assertEqual(contracts.current_inputs(self.episode, "scope", {}), scope_context | directing)
                self.assertEqual(contracts.current_inputs(self.episode, "set-art", {}), selected)
                for stage, expected in (("direction", directing), ("acting", directing), ("set-art", selected),
                                        ("camera", selected), ("character-assets", {}), ("voice", {})):
                    ledger.approved = {parent: {"attempt": "demo", "receipt": "test", "outputs": {},
                                                "reviewer": "review", "report": "test"}
                                       for parent in contracts.STAGES[stage].dependencies}
                    for parent in ledger.approved.values():
                        parent.update(state="passed", worker="/root/previous")
                    packet = ledger.packet(stage, dict(row, stage=stage), row["worker"])
                    self.assertEqual(packet.get("visual_choices", {}), expected)
                    if not expected:
                        self.assertNotIn("visual_choices", packet)

    def test_worker_never_starts_without_an_approved_predecessor(self):
        author = "/root/brief_author"
        attempt = self.start("brief", author)
        self.refused("start", "script", "--actor", "/root/script_operator")
        self.refused(*self.worker_cmd("script", "/root/script_operator", attempt))
        self.refused(*self.worker_cmd("brief", "/root/other", attempt))
        self.refused(*self.worker_cmd("brief", author, "previous-attempt"))
        self.assertFalse(self.marker.exists())
        completed = self.invoke(*self.worker_cmd("brief", author, attempt))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(self.marker.is_file())

    def test_formal_writer_requires_the_live_worker_and_correct_stage(self):
        actor = "/root/brief_author"
        assignment = self.accepted("start", "brief", "--actor", actor)
        # This local test command uses the very same capability check as the production writers.
        proof = self.episode / "writer-ran"
        program = ("import pathlib,sys; sys.path.insert(0, sys.argv[1]); "
                   "from stage_runtime import require_stage_job; p=pathlib.Path(sys.argv[2]); "
                   "require_stage_job('brief', p); p.touch()")
        worker = [sys.executable, "-B", "-c", program, str(TOOLS), str(proof)]
        fake = self.episode / "copied-task.json"
        fake.write_text(json.dumps(assignment))
        env = fixture_environment(CODEX_THREAD_ID=fixture_host(actor), XVIDEO_STAGE="brief", XVIDEO_STAGE_ATTEMPT=assignment["attempt"],
                   XVIDEO_STAGE_ACTOR=actor, XVIDEO_STAGE_PACKET=str(fake), XVIDEO_STAGE_TOKEN="not-a-live-lease")
        attempted = subprocess.run(worker, cwd=self.episode, env=env, capture_output=True, text=True)
        self.assertNotEqual(attempted.returncode, 0, attempted.stdout)
        self.assertFalse(proof.exists())
        permission = ["run", "brief", "--actor", actor, "--attempt", assignment["attempt"], "--"]
        executed = self.invoke(*permission, *worker)
        self.assertEqual(executed.returncode, 0, executed.stderr)
        self.assertTrue(proof.is_file())

        wrong_stage = [sys.executable, "-B", "-c", program.replace("'brief'", "'assembly'"),
                       str(TOOLS), str(self.episode / "not-created")]
        self.assertNotEqual(self.invoke(*permission, *wrong_stage).returncode, 0)
        self.assertFalse((self.episode / "not-created").exists())

    def test_return_to_author_requires_a_fresh_attempt_and_review(self):
        job = self.review_job("brief", BRIEF)
        report = self.write_report(job, "fail")
        args = self.decide_args("brief", job["actor"], job["attempt"], "fail", report)
        self.assertEqual(self.accepted(*args)["state"], "failed")
        self.assertEqual(self.accepted(*args)["state"], "failed")
        self.refused("start", "script", "--actor", "/root/script_author")
        self.refused(*self.worker_cmd("brief", job["actor"], job["attempt"]))
        self.assertFalse(self.marker.exists())
        with (self.episode / BRIEF["evidence"]).open("a") as stream:
            stream.write("\n测试修订补交第二条资料。\n")
        self.refused("start", "brief", "--actor", job["worker"])
        replacement = "/root/brief_repair_author"
        next_job = self.accepted("start", "brief", "--actor", replacement)
        self.assertEqual(next_job["repair"]["attempt"], job["attempt"])
        attempt = next_job["attempt"]
        self.submit("brief", replacement, attempt, BRIEF)
        self.refused("review", "brief", "--actor", job["actor"], "--attempt", attempt)
        reviewer = "/root/brief_second_review"
        current = self.review("brief", reviewer, attempt)
        self.refused(*self.decide_args("brief", reviewer, attempt, "pass", report))
        self.accepted(*self.decide_args("brief", reviewer, attempt, "pass", self.write_report(current)))
        self.start("script", "/root/script_author")

    def test_approval_requires_matching_report_and_evidence_for_each_output(self):
        job = self.review_job("brief", BRIEF)
        path = self.write_report(job)
        file = self.episode / path
        data = json.loads(file.read_bytes())
        args = self.decide_args("brief", job["actor"], job["attempt"], "pass", path)
        pending = [dict(obs, observed="空间比例待复核") for obs in data["observations"]]
        for fields in ({"decision": "fail"}, {"reviewer": job["worker"]}, {"stage": "voice"},
                       {"reviewer_host": fixture_host(job["worker"])}, {"worker_host": fixture_host("/root")},
                       {"attempt": "old-attempt"}, {"submission_sha256": "0" * 64},
                       {"observations": data["observations"][:1]}, {"observations": []}, {"observations": pending}):
            with self.subTest(fields=fields):
                file.write_text(json.dumps(data | fields))
                self.refused(*args)
        file.write_text("待复核")
        self.refused(*args)
        file.write_text(json.dumps(data))
        self.assertEqual(self.accepted(*args)["state"], "passed")

    def test_concurrent_claim_and_compare_and_replace(self):
        actors = ["/root/brief_first", "/root/brief_second"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda actor: self.invoke("start", "brief", "--actor", actor), actors))
        success = [i for i, result in enumerate(results) if result.returncode == 0]
        self.assertEqual(len(success), 1, [(r.stdout, r.stderr) for r in results])
        i = success[0]
        attempt = json.loads(results[i].stdout)["attempt"]
        self.assertEqual(self.start("brief", actors[i]), attempt)
        self.refused("start", "brief", "--actor", actors[1-i], "--replace", "--attempt", "old-attempt")
        replaced = self.accepted("start", "brief", "--actor", actors[1-i], "--replace", "--attempt", attempt)
        self.assertNotEqual(replaced["attempt"], attempt)
        self.refused(*self.worker_cmd("brief", actors[i], attempt))
        self.assertFalse(self.marker.exists())

    def test_review_cannot_precede_submission_or_be_claimed_by_its_author(self):
        author, reviewer = "/root/brief_author", "/root/brief_review"
        contributor = "/root/brief_researcher"
        output = "research.md"
        attempt = self.accepted("start", "brief", "--actor", author, *self.contributor_args({contributor: output}))["attempt"]
        self.refused("review", "brief", "--actor", reviewer, "--attempt", attempt)
        self.refused("submit", "brief", "--actor", author, "--attempt", attempt,
                     "--output", f"brief={BRIEF['brief']}")
        contributor_run = self.invoke(*self.contributor_command(contributor, attempt, output))
        self.assertEqual(contributor_run.returncode, 0, contributor_run.stderr)
        self.submit("brief", author, attempt, BRIEF)
        self.refused("check", "brief")
        self.refused("start", "script", "--actor", "/root/script_author")
        self.refused("review", "brief", "--actor", author, "--attempt", attempt)
        self.refused("review", "brief", "--actor", contributor, "--attempt", attempt)
        self.review("brief", reviewer, attempt)
        self.refused("review", "brief", "--actor", "/root/other", "--attempt", attempt)
        self.refused(*self.worker_cmd("brief", author, attempt))
        self.assertFalse(self.marker.exists())
        completed = self.invoke(*self.worker_cmd("brief", reviewer, attempt))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(self.marker.is_file())

    def test_director_worker_and_reviewer_require_separate_host_sessions(self):
        author, helper, reviewer = "/root/brief_author", "/root/brief_researcher", "/root/brief_review"
        director_host = fixture_host("/root")
        output = "research.md"
        start = ["start", "brief", "--actor", author, *self.contributor_args({helper: output})]
        for invalid_host in ("", "not-a-uuid"):
            self.refused(*start, host=invalid_host)
        self.assertFalse((self.episode / ".stage-handoff/ledger.json").exists())
        dispatch = self.accepted(*start)
        attempt = dispatch["attempt"]
        self.assertEqual(dispatch["director_host"], director_host)
        self.refused(*start, host=fixture_host("/root/another_director"))
        cmd = self.worker_cmd("brief", author, attempt)
        self.refused(*cmd, host=director_host)
        self.refused(*cmd, host="")
        self.assertFalse(self.marker.exists())

        submit = ["submit", "brief", "--actor", author, "--attempt", attempt]
        for role, path in BRIEF.items():
            submit.extend(["--output", f"{role}={path}"])
        self.refused(*submit)  # The named contributor hasn't claimed work from a real session yet.
        helper_cmd = self.contributor_command(helper, attempt, output)
        completed = self.invoke(*helper_cmd)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.refused(*submit, host=fixture_host(helper))
        self.refused(*submit, host=director_host)
        self.accepted(*submit)
        review = ["review", "brief", "--actor", reviewer, "--attempt", attempt]
        self.refused(*review, host=fixture_host(author))
        task = self.accepted(*review)
        self.assertEqual(task["worker_host"], fixture_host(author))
        report = self.write_report(task)
        sign = self.decide_args("brief", reviewer, attempt, "pass", report)
        for early_host in (director_host, fixture_host(author), fixture_host(helper), "", "display-name"):
            self.refused(*self.worker_cmd("brief", reviewer, attempt), host=early_host)
            self.refused(*sign, host=early_host)
        self.assertFalse(self.marker.exists())
        self.refused("start", "script", "--actor", "/root/script_author")
        outcome = self.accepted(*sign)
        self.assertEqual(outcome["reviewer_host"], fixture_host(reviewer))
        self.assertEqual(outcome["worker_host"], fixture_host(author))
        self.assertEqual(outcome["director_host"], director_host)
        self.assertEqual(outcome["state"], "passed")

    def test_running_worker_receives_approved_packet_and_keeps_ancestors_stable(self):
        self.approve("brief", BRIEF)
        author = "/root/script_operator"
        attempt = self.start("script", author)
        show_packet = (
            "import os, pathlib, sys; "
            "print(pathlib.Path(os.environ['XVIDEO_STAGE_PACKET']).read_text(), flush=True); "
            "sys.stdin.readline()"
        )
        command = [sys.executable, "-B", str(GATE), str(self.episode), "run", "script", "--actor",
                   author, "--attempt", attempt, "--", sys.executable, "-c", show_packet]
        env = fixture_environment(CODEX_THREAD_ID=fixture_host(author))
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, env=env) as worker:
            try:
                with DefaultSelector() as ready:
                    ready.register(worker.stdout, EVENT_READ)
                    self.assertTrue(ready.select(timeout=10), "受管子进程未收到交接包")
                    packet = json.loads(worker.stdout.readline())
                parent = packet["inputs"]["brief"]
                self.assertEqual((packet["skill"], packet["attempt"]), ("am-write-narration", attempt))
                self.assertEqual((parent["state"], parent["outputs"]), ("passed", BRIEF))
                self.assertNotEqual(parent["worker"], parent["reviewer"])
                for stage, active in (("script", attempt), ("brief", parent["attempt"])):
                    self.refused("start", stage, "--actor", "/root/replacement", "--replace", "--attempt", active)
            finally:
                worker.communicate(input="done\n", timeout=10)
        self.assertEqual(worker.returncode, 0)
        changed = self.accepted("start", "brief", "--actor", "/root/new_brief", "--replace",
                                "--attempt", parent["attempt"])
        self.submit("brief", changed["actor"], changed["attempt"], BRIEF)
        second = self.review("brief", "/root/new_brief_review", changed["attempt"])
        self.accepted(*self.decide_args("brief", second["actor"], second["attempt"], "pass", self.write_report(second)))
        # An identical file verified by a new upstream attempt still has a different approval receipt.
        self.refused(*self.worker_cmd("script", author, attempt))
        self.assertFalse(self.marker.exists())

    def test_ancestor_output_or_review_edit_blocks_an_already_dispatched_worker(self):
        report = self.approve("brief", BRIEF)
        author = "/root/script_author"
        attempt = self.start("script", author)
        for rel in (report, Path(BRIEF["evidence"])):
            with self.subTest(file=rel):
                path = self.episode / rel
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                self.refused("check", "brief")
                self.refused(*self.worker_cmd("script", author, attempt))
                self.assertFalse(self.marker.exists())
                path.write_bytes(original)
        self.accepted("check", "brief")
        completed = self.invoke(*self.worker_cmd("script", author, attempt))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(self.marker.is_file())

    def test_unmanaged_episode_cannot_open_camera_work_and_is_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            historical = Path(folder)
            (historical / "source.txt").write_text("existing source", encoding="utf-8")
            before = list(historical.iterdir())
            self.refused("check", "camera", episode=historical)
            self.refused(*self.worker_cmd("camera", "/root/camera_author", "historical"), episode=historical)
            self.assertEqual(list(historical.iterdir()), before)
            self.assertFalse(self.marker.exists())

    def test_parallel_contributors_run_concurrently_while_blocking_submit(self):
        lead, sub_a, sub_b = "/root/brief_lead", "/root/brief_sub_a", "/root/brief_sub_b"
        assignments = {sub_a: 'research-a.md', sub_b: 'research-b.md'}
        attempt = self.accepted("start", "brief", "--actor", lead, *self.contributor_args(assignments))["attempt"]
        hold_script = (
            "import pathlib, sys; "
            f"sys.path.insert(0, {str(TOOLS)!r}); "
            "from stage_runtime import require_stage_job; "
            "output = pathlib.Path(sys.argv[1]); require_stage_job('brief', output); "
            "print('READY', flush=True); "
            "sys.stdin.readline(); output.write_text('完成')"
        )
        procs = []
        try:
            for actor, output in assignments.items():
                cmd = [sys.executable, "-B", str(GATE), str(self.episode), "run", "brief",
                       "--actor", actor, "--attempt", attempt, "--complete", "--",
                       sys.executable, "-c", hold_script, output]
                env = fixture_environment(CODEX_THREAD_ID=fixture_host(actor))
                procs.append(subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                              stderr=subprocess.PIPE, text=True, env=env))
            # Both contributors must pass require_stage_job and hold their actor leases concurrently.
            for proc in procs:
                with DefaultSelector() as ready:
                    ready.register(proc.stdout, EVENT_READ)
                    self.assertTrue(ready.select(timeout=10), "并行协作者未能同时启动并拿到受管租约")
                    self.assertEqual(proc.stdout.readline().strip(), "READY")
            # While parallel contributors are running, submit and replace must still be refused.
            self.refused("start", "brief", "--actor", "/root/replacement", "--replace", "--attempt", attempt)
            submit_args = ["submit", "brief", "--actor", lead, "--attempt", attempt]
            for role, path in BRIEF.items():
                submit_args.extend(["--output", f"{role}={path}"])
            self.refused(*submit_args)
        finally:
            for proc in procs:
                out, err = proc.communicate(input="done\n", timeout=10)
                self.assertEqual(proc.returncode, 0, err or out)
        # Once all parallel contributors exit, lead can cleanly submit.
        self.submit("brief", lead, attempt, BRIEF)

    def test_antigravity_failed_share_cannot_submit_and_can_replace_only_that_share(self):
        lead, a, b, replacement = ("/agy/lead", "/agy/set_a", "/agy/set_b", "/agy/retry_b")
        stage = "brief"
        self.refused("start", stage, "--actor", lead,
                     *self.contributor_args({a: "same.md", b: "same.md"}), antigravity=True)
        start = ("start", stage, "--actor", lead,
                 *self.contributor_args({a: "part-a.md", b: "part-b.md"}))
        dispatch = json.loads(self.invoke(*start, antigravity=True).stdout)
        attempt = dispatch["attempt"]
        command_a = self.contributor_command(a, attempt, "part-a.md")
        self.assertEqual(self.invoke(*command_a, antigravity=True).returncode, 0)
        command_b = self.contributor_command(b, attempt, "part-b.md")
        command_b[-2] += "; sys.exit(23)"
        self.assertEqual(self.invoke(*command_b, antigravity=True).returncode, 23)
        self.assertTrue((self.episode / "part-b.md").is_file())
        submit = ["submit", stage, "--actor", lead, "--attempt", attempt,
                  *(flag for role, path in BRIEF.items() for flag in ("--output", f"{role}={path}"))]
        failure = self.refused(*submit, antigravity=True)
        self.assertIn(b, failure.stderr)
        failed = self.accepted("status", stage)["contributor_results"]
        self.assertEqual(failed[b], {"state": "failed", "returncode": 23})
        retry = self.contributor_command(b, attempt, "part-b.md")
        retry.remove("--complete")
        self.assertEqual(self.invoke(*retry, antigravity=True).returncode, 0)
        self.refused(*submit, antigravity=True)
        replaced = self.invoke("replace-contributor", stage, "--actor", b, "--replacement", replacement,
                               "--attempt", attempt, antigravity=True)
        self.assertEqual(replaced.returncode, 0, replaced.stderr)
        packet = json.loads(replaced.stdout)
        self.assertEqual(packet["assignment"], dispatch["contributor_plan"][b])
        self.assertNotIn("contributor_results", packet)
        self.refused(*retry, antigravity=True)
        (self.episode / "part-b.md").unlink()
        missing = self.contributor_command(replacement, attempt, "wrong-name.md")
        self.assertIn("part-b.md", self.refused(*missing, antigravity=True).stderr)
        self.refused(*submit, antigravity=True)
        self.assertEqual(self.invoke(*self.contributor_command(replacement, attempt, "part-b.md"),
                                    antigravity=True).returncode, 0)
        (self.episode / "part-b.md").write_text("changed after completion")
        self.assertIn("part-b.md", self.refused(*submit, antigravity=True).stderr)
        self.assertEqual(self.invoke(*self.contributor_command(replacement, attempt, "part-b.md"),
                                    antigravity=True).returncode, 0)
        submitted = self.invoke(*submit, antigravity=True)
        self.assertEqual(submitted.returncode, 0, submitted.stderr)
        self.assertEqual(json.loads(submitted.stdout)["state"], "submitted")
