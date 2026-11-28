"""0.5.0: "difficult passage" where the two models differ greatly, and neutral wording for repetition."""

import tempfile
import unittest
from pathlib import Path

from docx import Document

from transcriber.config import Settings
from transcriber.export_docx import export
from transcriber.flags import difficult_spans
from transcriber.hostility import UNVERIFIED, analyse, load_lexicon
from transcriber.lexicon import Glossary
from transcriber.merge import words_from_pass
from transcriber.pipeline import build_transcript

from helpers import pass_result, seg


def speech(start, n, word="אכפת"):
    """n words, 0.4 s each, starting at `start`."""
    return seg(start, [(word, .4, .95)] * n)


def words(*segments):
    return words_from_pass(pass_result(list(segments)))


class SpanTests(unittest.TestCase):
    def test_one_model_skips_speech(self):
        main = words(speech(0, 20), speech(10, 20), speech(30, 20))
        check = words(speech(0, 20), speech(10, 2), speech(30, 20))       # skipped 10-18 s
        [(a, b, m, c)] = difficult_spans(main, check, [(0, 40)], Settings())
        self.assertTrue(a <= 10 and b >= 18, (a, b))
        self.assertGreater(m, c * 2 - 1)

    def test_works_in_both_directions(self):
        self.assertTrue(difficult_spans(words(speech(0, 3)), words(speech(0, 20)), [(0, 10)], Settings()))

    def test_quiet_without_difference_or_speech(self):
        a = words(speech(0, 20))
        self.assertEqual(difficult_spans(a, words(speech(0, 18)), [(0, 10)], Settings()), [])
        self.assertEqual(difficult_spans(a, words(speech(0, 2)), [], Settings()), [])      # no speech detected
        self.assertEqual(difficult_spans(words(speech(0, 8)), words(speech(0, 1)), [(0, 10)], Settings()), [])


class DifficultTranscriptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        hebrew = pass_result([speech(0, 20, "דפוק")])
        general = pass_result([speech(0, 3, "דפוק")], "general", None)
        meta = {"source_file": "x.m4a", "sha256": "ab" * 32}
        self.tr = build_transcript(meta, [hebrew, general], None, [(0, 9)], Settings(num_speakers=1), Glossary())

    def tearDown(self):
        self.tmp.cleanup()

    def test_flag_tag_and_report(self):
        [f] = [f for f in self.tr.flags if f.kind == "difficult"]
        self.assertEqual(f.priority, "high")
        self.assertIn("להאזין בקפידה", f.reason)
        self.assertTrue(f.alternative)                                   # what the other model heard
        for mode in ("legal", "clean"):
            doc = Document(export(self.tr, Path(self.tmp.name) / f"{mode}.docx", highlight=mode))
            line = next(p for p in doc.paragraphs if "קטע קשה: להאזין בקפידה" in p.text)
            self.assertIn("דפוק", line.text)                             # the text is still shown

    def test_hostility_hit_there_is_unverified(self):
        lex = Path(self.tmp.name) / "k.txt"
        lex.write_text("[insult | 2 | insult]\nדפוק\n", encoding="utf-8")
        self.assertEqual(analyse(self.tr, load_lexicon(lex))[0].reliability, UNVERIFIED)

    def test_single_pass_has_no_difficult_flag(self):
        tr = build_transcript({"source_file": "x", "sha256": "0"}, [pass_result([speech(0, 20)])], None,
                              [(0, 9)], Settings(mode="hebrew", num_speakers=1), Glossary())
        self.assertFalse([f for f in tr.flags if f.kind == "difficult"])

    def test_repetition_is_neutral(self):
        tr = build_transcript({"source_file": "x", "sha256": "0"}, [pass_result([seg(0, [("כן", .2, .9)] * 6)])],
                              None, [(0, 2)], Settings(mode="hebrew", num_speakers=1), Glossary())
        kinds = {f.kind for f in tr.flags}
        self.assertIn("repetition", kinds)
        self.assertNotIn("hallucination", kinds)


if __name__ == "__main__":
    unittest.main()
