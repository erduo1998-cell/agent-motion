import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "工具" / "字幕"))
from render_alpha import read_input, timeline, write_srt


class Captions(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "cues.json"
        self.layout = {"narration_ranges": [[0, 30], [60, 90]], "ink_ranges": [[15, 90]]}

    def read(self, *pairs):
        self.path.write_text(json.dumps([dict(start=a, end=b, zh="旁白", en="Voice") for a, b in pairs]))
        return read_input(self.path, self.layout, 90)

    def test_blank_track_and_fixed_baseline(self):
        cues, ink = self.read((0, 30), (60, 90))
        states = timeline(cues, ink, 90)
        self.assertEqual(states[2][:3], [30, 60, None])
        self.assertEqual([s[3] for s in states if s[2]], ["white", "ink", "ink"])
        self.assertEqual({s[4] for s in states}, {0})
        output = self.path.with_suffix(".srt")
        write_srt(output, cues, "both", 30)
        self.assertIn("00:00:02,000 --> 00:00:03,000\n旁白\nVoice", output.read_text())

    def test_no_dialogue_caption_or_crossing(self):
        for pairs in [((0, 30), (30, 60), (60, 90)), ((0, 31), (60, 90)), ((0, 30),)]:
            with self.assertRaises(ValueError):
                self.read(*pairs)

    def test_missing_roles_and_moving_captions(self):
        for change in [{"narration_ranges": []}, {"vertical_offsets": [[10, 20, -500]]}, {"ink_offset": -18}]:
            with self.assertRaises(ValueError):
                self.layout = {"narration_ranges": [[0, 90]], **change}
                self.read((0, 30))
