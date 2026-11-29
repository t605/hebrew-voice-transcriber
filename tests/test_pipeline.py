import json
import tempfile
import unittest
from pathlib import Path

from transcriber.config import Settings
from transcriber.lexicon import Glossary
from transcriber.model import Transcript
from transcriber.pipeline import _load_checkpoint, _write_json, build_transcript, output_dir_for

from helpers import pass_result, seg


def sample():
    main = pass_result([
        seg(0.0, [("אני", .4, .95), ("לא", .3, .97), ("העברתי", .6, .9)]),
        seg(2.0, [("Ты", .3, .95), ("обещал", .5, .95)]),
        seg(8.0, [("בסדר", .5, .95)]),
    ])
    check = pass_result([
        seg(0.0, [("אני", .4, .95), ("לו", .3, .97), ("העברתי", .6, .9)]),
        seg(2.0, [("Ты", .3, .95), ("обещал", .5, .95)]),
        seg(8.0, [("בסדר", .5, .95)]),
    ], "general", None)
    diar = {"turns": [[0, 1.6, "SPEAKER_00"], [2, 3, "SPEAKER_01"], [8, 8.6, "SPEAKER_00"]],
            "exclusive": [[0, 1.6, "SPEAKER_00"], [2, 3, "SPEAKER_01"], [8, 8.6, "SPEAKER_00"]]}
    regions = [(0, 3), (4.0, 6.0), (8, 8.6)]
    meta = {"source_file": "Call X_260101_120000.m4a", "sha256": "ab" * 32, "duration_s": 9}
    return build_transcript(meta, [main, check], diar, regions, Settings(num_speakers=2), Glossary())


class PipelineTests(unittest.TestCase):
    def test_build_transcript_end_to_end(self):
        tr = sample()
        self.assertEqual([t.speaker for t in tr.turns], ["SPEAKER_00", "SPEAKER_01", None, "SPEAKER_00"])
        self.assertEqual(tr.turns[0].text, "אני לא העברתי")  # engine text untouched
        self.assertTrue(tr.turns[2].inaudible)
        kinds = {f.kind for f in tr.flags}
        self.assertTrue({"homophone", "disagreement", "inaudible", "key_term"} <= kinds)
        dis = [f for f in tr.flags if f.kind == "disagreement"]
        self.assertEqual((dis[0].text, dis[0].alternative, dis[0].priority), ("לא", "לו", "high"))
        self.assertEqual(tr.display_name("SPEAKER_01"), "דובר 2")
        self.assertEqual(tr.display_name(None), "דובר לא מזוהה")

    def test_json_round_trip(self):
        tr = sample()
        back = Transcript.from_dict(json.loads(json.dumps(tr.to_dict(), ensure_ascii=False)))
        self.assertEqual(back.to_dict(), tr.to_dict())

    def test_checkpoint_requires_same_file_and_settings(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "pass_x.json"
            _write_json(p, {"sha256": "aa", "key": {"model": "m"}, "segments": []})
            self.assertIsNotNone(_load_checkpoint(p, "aa", {"model": "m"}))
            self.assertIsNone(_load_checkpoint(p, "bb", {"model": "m"}))
            self.assertIsNone(_load_checkpoint(p, "aa", {"model": "other"}))
            p.write_text("{broken", encoding="utf-8")
            self.assertIsNone(_load_checkpoint(p, "aa", {"model": "m"}))

    def test_output_dir(self):
        out = output_dir_for(Path("D:/rec/Call Jane_260101_120000.m4a"), "0123456789abcdef", "E:/out")
        self.assertEqual(out, Path("E:/out/Call Jane_260101_120000_01234567"))


class SettingsTests(unittest.TestCase):
    def test_pass_order(self):
        self.assertEqual([p.name for p in Settings().passes()], ["hebrew", "general"])
        self.assertEqual([p.name for p in Settings(main_language="ru").passes()], ["general", "hebrew"])
        self.assertEqual([(p.name, p.language) for p in Settings(mode="hebrew").passes()], [("hebrew", "he")])
        self.assertEqual([(p.name, p.language) for p in Settings(mode="general").passes()], [("general", None)])
        with self.assertRaises(ValueError):
            Settings(mode="nope").passes()


if __name__ == "__main__":
    unittest.main()
