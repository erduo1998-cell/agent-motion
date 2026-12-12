"""Exercise the public template CLI in isolated projects."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "01-拆片建库/tools/template.py"
EXAMPLE = CLI.parents[1] / "examples/pulse-card"
SRT = ROOT / "examples/series/episode.srt"


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


class TemplateMatchTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix="am-template-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.library = self.root / "library"

    def run_cli(self, *arguments):
        return subprocess.run(
            [sys.executable, "-X", "utf8", str(CLI), *map(str, arguments)],
            cwd=ROOT, capture_output=True, encoding="utf-8",
        )

    def result(self, *arguments):
        process = self.run_cli(*arguments)
        self.assertEqual(process.returncode, 0, process.stderr)
        return json.loads(process.stdout)

    def add(self, source):
        process = self.run_cli("add", source, "--library", self.library)
        self.assertEqual(process.returncode, 0, process.stderr)

    def project(self):
        directory = self.root / "project"
        shutil.copytree(EXAMPLE, directory)
        path = directory / "manifest.json"
        return directory, path, json.loads(path.read_bytes())

    def test_match_is_required_for_new_add_and_legacy_templates_still_open(self):
        directory, path, original = self.project()
        previous = {key: value for key, value in original.items() if key != "match"}
        previous["version"] = "1.0.0"
        write(path, previous)
        rejected = self.run_cli("add", directory, "--library", self.library)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertRegex(rejected.stderr, r"缺少 match.*MATCHING\.md")
        self.assertFalse(self.library.exists())

        previous_path = self.library / "pulse-card/1.0.0"
        shutil.copytree(directory, previous_path)
        self.assertRegex(self.run_cli("list", "--library", self.library).stdout, r"pulse-card\s+1\.0\.0")
        process = self.run_cli("instantiate", "pulse-card", "1.0.0", "--library", self.library,
                               "--out", self.root / "instance")
        self.assertEqual(process.returncode, 0, process.stderr)
        args = ("match", "--library", self.library, "--srt", SRT, "--cue", 1, "--aspect", "16:9")
        self.assertEqual(self.result(*args)["rejected"][0]["codes"], ["missing_match"])

        broken = copy.deepcopy(original)
        broken["match"]["profiles"][0]["events"][0]["cue_phrase"] = "Unrelated words"
        write(path, broken)
        invalid = self.run_cli("add", directory, "--library", self.library)
        self.assertNotEqual(invalid.returncode, 0)
        self.assertRegex(invalid.stderr, "invalid match.*cue_phrase")
        self.assertFalse((self.library / "pulse-card/1.1.0").exists())
        write(path, original)
        self.add(directory)
        self.assertEqual(self.result(*args)["matches"][0]["version"], "1.1.0")

    def test_example_routes_by_actual_subtitles_and_does_not_request_generation(self):
        result = self.result("route", "--bundled", "--srt", SRT, "--aspect", "16:9")
        self.assertEqual(result["catalog_errors"], [])
        rows = result["segments"]
        decisions = [(row["cue_ids"][0], row["route"], row.get("template", {}).get("id"),
                      row.get("template", {}).get("version")) for row in rows]
        self.assertEqual(decisions, [
            (1, "template", "pulse-card", "1.1.0"),
            (2, "template", "split-compare", "1.0.0"),
            (3, "template", "number-card", "1.0.0"),
            (4, "generate", None, None),
            (5, "make", None, None),
        ])
        self.assertEqual(rows[2]["template"]["slots"]["unit"], "分钟")
        self.assertEqual(rows[3]["handoff"]["status"], "planning_only")
        self.assertEqual(rows[3]["handoff"]["srt_sha256"], result["srt_sha256"])
        self.assertEqual((rows[3]["start_ms"], rows[3]["end_ms"]), (9200, 15200))
        self.assertIn("页码", rows[4]["reason"])
        self.assertEqual(rows[4]["task"], "citation")

        changed = self.root / "altered.srt"
        speech = SRT.read_text(encoding="utf-8").replace("请记住「下一站」。", "这句话要接着上文理解。")
        changed.write_text(speech, encoding="utf-8")
        decided = self.result("route", "--bundled", "--srt", changed, "--aspect", "16:9")["segments"]
        self.assertEqual(decided[0]["status"], "needs_context")
        self.assertEqual(decided[1]["template"]["id"], "split-compare")

    def test_talk_plan_keeps_lookup_reuse_and_cutaway_permissions_separate(self):
        args = ("plan", "--srt", SRT, "--aspect", "16:9")
        for options, expected in [
            ([], ["make"] * 5),
            (["--bundled"], ["make"] * 5),
            (["--bundled", "--use-templates"], ["template"] * 3 + ["make", "make"]),
            (["--plan-inserts"], ["make"] * 3 + ["generate", "make"]),
            (["--bundled", "--plan-inserts", "--use-templates"],
             ["template"] * 3 + ["generate", "make"]),
        ]:
            with self.subTest(options=options):
                rows = self.result(*args, *options)["segments"]
                self.assertEqual([row["route"] for row in rows], expected)
                for row in rows:
                    self.assertEqual("template" in row, row["route"] == "template")
                    self.assertEqual("handoff" in row, row["route"] == "generate")
                    if "handoff" in row:
                        self.assertEqual(row["handoff"]["status"], "planning_only")
                if options == ["--bundled"]:
                    self.assertEqual(rows[0]["matches"][0]["id"], "pulse-card")
        self.assertNotEqual(self.run_cli(*args, "--use-templates").returncode, 0)

    def test_exact_version_and_scope_are_preserved_even_with_a_newer_match(self):
        directory, path, original = self.project()
        write(path, {**original, "version": "3.0.0"})
        self.add(directory)
        args = ("plan", "--srt", SRT, "--aspect", "16:9", "--bundled", "--library", self.library)
        pin = ("--template", "pulse-card@1.1.0")
        self.assertNotEqual(self.run_cli(*args, *pin).returncode, 0)
        row, = self.result(*args, *pin, "--cue", 1)["segments"]
        self.assertEqual(row["cue_ids"], [1])
        self.assertEqual(row["template"]["version"], "1.1.0")
        self.assertEqual(row["template"]["origin"], "bundled")
        for cue, name in [(1, "unknown@1.0.0"), (2, pin[1]), (4, pin[1])]:
            row, = self.result(*args, "--cue", cue, "--template", name, "--plan-inserts")["segments"]
            self.assertEqual(row["route"], "review")
            self.assertNotIn("template", row)
            self.assertNotIn("handoff", row)

    def test_annotation_cannot_opt_into_another_workflow_or_override_the_handoff(self):
        source = self.root / "annotations.json"
        scene = {"subject": "ticket", "action": "flies", "result": "lands",
                 "status": "approved", "workflow": "story-film"}
        write(source, {"srt_sha256": hashlib.sha256(SRT.read_bytes()).hexdigest(),
                       "segments": [{"cue_ids": [4], "task": "example", "relation": "instance_of",
                                     "object_count": 1, "tone": "neutral", "values": [], "content": {},
                                     "scene": scene, "plan_inserts": True}]})
        args = ("plan", "--srt", SRT, "--aspect", "16:9", "--annotations", source)
        row, = self.result(*args)["segments"]
        self.assertNotIn("handoff", row)
        row, = self.result(*args, "--plan-inserts")["segments"]
        self.assertEqual(row["handoff"]["status"], "planning_only")
        self.assertEqual(row["handoff"]["workflow"], "ai-shots")
        self.assertEqual(row["cue_ids"], [4])

    def test_constraints_and_real_srt_windows(self):
        query = self.root / "query.json"
        label = {"task": "quantity", "relation": "single", "object_count": 2, "tone": "neutral",
                 "values": [{"text": "6", "unit": ""}], "requires": ["editable_text", "literal_number"],
                 "content": {"metric": "计时", "value": "6", "unit": "分钟"}}
        write(query, {**label, "text": "6", "aspect": "9:16", "duration_ms": 900})
        result = self.result("match", "--bundled", "--query", query)
        self.assertFalse(result["matches"])
        wrong = next(row for row in result["rejected"] if row["id"] == "number-card")
        self.assertLessEqual({"object_count_mismatch", "unit_mismatch", "aspect_mismatch", "duration_mismatch"},
                             set(wrong["codes"]))
        annotation = self.root / "labels.json"
        write(annotation, {"srt_sha256": hashlib.sha256(SRT.read_bytes()).hexdigest(), "segments": [
            {**label, "cue_ids": [3], "object_count": 1, "values": [{"text": "6", "unit": "分钟"}], "duration_ms": 1}
        ]})
        args = ("route", "--bundled", "--srt", SRT, "--aspect", "32:18", "--annotations", annotation)
        row, = self.result(*args)["segments"]
        self.assertEqual(row["duration_ms"], 3000)
        self.assertEqual(row["template"]["id"], "number-card")
        folder = self.root / "instance"
        process = self.run_cli("instantiate", "number-card", row["template"]["version"], "--bundled",
                               "--out", folder, "--set", "value=21")
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(json.loads((folder / "instance.json").read_bytes())["value"], "21")
        write(annotation, {"srt_sha256": "invalid", "segments": []})
        stale = self.run_cli(*args)
        self.assertNotEqual(stale.returncode, 0)
        self.assertIn("fingerprint differ", stale.stderr)

    def test_latest_eligible_version_and_conflicting_bytes(self):
        directory, path, original = self.project()
        write(path, {**original, "version": "1.10.0"})
        self.add(directory)
        args = ("match", "--library", self.library, "--bundled", "--srt", SRT, "--cue", 1, "--aspect", "16:9")
        result = self.result(*args)
        self.assertEqual(result["matches"][0]["version"], "1.10.0")
        self.assertEqual(self.result(*args), result)
        original["defaults"]["title"] = "Conflicting project"
        write(path, original)
        self.add(directory)
        conflict = self.result(*args)
        self.assertIn("conflicting project bytes", conflict["catalog_errors"][0]["reason"])
        self.assertEqual(conflict["matches"][0]["version"], "1.10.0")

    def test_author_pdsa_requires_fixed_content_and_opted_in_runtime(self):
        query = self.root / "query.json"
        data = {"text": "计划 执行 研究 处置", "task": "process", "relation": "cycle", "object_count": 4,
                "aspect": "4:3", "duration_ms": 10020, "values": [], "tone": "neutral",
                "requires": ["editable_text"], "content": {"framework": "PDSA", "stage_one": "计划",
                "stage_two": "执行", "stage_three": "研究", "stage_four": "处置"}}
        write(query, data)
        args = ("match", "--bundled", "--query", query)
        gated = next(item for item in self.result(*args)["rejected"] if item["id"] == "pdsa-cycle")
        self.assertIn("runtime_unavailable", gated["codes"])
        unlocked = (*args, "--runtime", "apple-silicon")
        self.assertEqual(self.result(*unlocked)["matches"][0]["version"], "1.0.0")
        data["content"]["framework"] = "Different cycle"
        write(query, data)
        rejected = next(item for item in self.result(*unlocked)["rejected"] if item["id"] == "pdsa-cycle")
        self.assertIn("fixed_content_mismatch", rejected["codes"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
