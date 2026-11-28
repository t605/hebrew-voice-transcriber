"""Release 1 is Hebrew only: Russian and English passages are shown but marked "listen carefully"."""

import tempfile
import unittest
from pathlib import Path

from docx import Document

from transcriber.config import Settings
from transcriber.export_docx import SHADE, export
from transcriber.hostility import UNVERIFIED, analyse, load_lexicon
from transcriber.lexicon import Glossary
from transcriber.merge import is_foreign, merge_by_language
from transcriber.pipeline import build_transcript

from helpers import pass_result, seg

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def transcript(hebrew_segments, general_segments, **kw):
    hebrew = pass_result(hebrew_segments)
    general = pass_result(general_segments, "general", None)
    meta = {"source_file": "x.ogg", "sha256": "ab" * 32, "passes": [{"pass": "hebrew", "model": "m",
            "options": {"language": "he"}}, {"pass": "general", "model": "m", "options": {"language": None}}]}
    return build_transcript(meta, [hebrew, general], None, [], Settings(num_speakers=1, **kw), Glossary())


class ForeignSegmentTests(unittest.TestCase):
    def test_is_foreign(self):
        self.assertTrue(is_foreign("Ты вообще соображаешь?"))
        self.assertTrue(is_foreign("I think we should stop it now"))
        self.assertTrue(is_foreign("Да."))                  # a short Russian answer is still Russian
        self.assertFalse(is_foreign("OK"))                  # a lone Latin word: a term inside Hebrew speech
        self.assertFalse(is_foreign("4K"))
        self.assertFalse(is_foreign("הסרטון ברזולוציה"))

    def test_english_sentence_replaces_hebrew_letter_gibberish(self):
        hebrew = pass_result([seg(0, [("לגבי", .5, .9), ("אחד", .5, .9)]),
                              seg(2, [("איי", .4, .5), ("תינק", .4, .5), ("וי", .4, .5)])])
        general = pass_result([seg(0, [("לגבי", .5, .9), ("אחד", .5, .9)]),
                               seg(2, [("I", .4, .9), ("think", .4, .9), ("we", .4, .9)])], "general", None)
        merged = merge_by_language(hebrew, general)
        self.assertEqual([(s["text"].strip(), s["source"]) for s in merged["segments"]],
                         [("לגבי אחד", "hebrew"), ("I think we", "general")])
        self.assertEqual(merged["foreign_seconds"], 1.2)

    def test_lone_english_word_segment_stays_hebrew(self):
        hebrew = pass_result([seg(0, [("סטופ", .5, .9)])])
        general = pass_result([seg(0, [("Stop", .5, .9)])], "general", None)
        self.assertEqual(merge_by_language(hebrew, general)["segments"][0]["source"], "hebrew")


class ForeignFlagTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tr = transcript(
            [seg(0, [("אני", .5, .95), ("הולך", .5, .95)]), seg(5, [("סתם", .5, .5), ("משהו", .5, .5)])],
            [seg(0, [("אני", .5, .95), ("הולך", .5, .95)]), seg(5, [("Ты", .4, .9), ("пожалеешь", .6, .9)])])

    def tearDown(self):
        self.tmp.cleanup()

    def test_russian_turn_gets_a_high_priority_hebrew_flag(self):
        foreign = [f for f in self.tr.flags if f.kind == "foreign"]
        self.assertEqual(len(foreign), 1)
        f = foreign[0]
        self.assertEqual((f.priority, f.turn, f.text), ("high", 1, "Ты пожалеешь"))
        self.assertIn("רוסית", f.reason)
        self.assertIn("יש להאזין בקפידה", f.reason)
        self.assertEqual(self.tr.turns[0].text, "אני הולך")      # the Hebrew turn is untouched
        self.assertFalse([f for f in self.tr.flags if f.kind == "foreign" and f.turn == 0])

    def test_text_is_shown_with_a_tag_and_words_are_not_all_coloured(self):
        for mode in ("legal", "clean"):
            doc = Document(export(self.tr, Path(self.tmp.name) / f"{mode}.docx", highlight=mode))
            para = next(p for p in doc.paragraphs if "пожалеешь" in p.text)
            self.assertIn("רוסית: להאזין בקפידה", para.text)           # tag at the start of the line
            self.assertIn("Ты пожалеешь", para.text)                      # the text itself is shown
            tagged = [r for r in para.runs if r.text in ("Ты", " пожалеешь")]
            for r in tagged:                                              # but its words are not shaded red
                shd = r._r.rPr.find(W + "shd") if r._r.rPr is not None else None
                self.assertIsNone(shd, mode)
        report = doc.tables[-1]
        self.assertTrue(any("שפה זרה" in row.cells[4].text for row in report.rows))   # listed in section 4

    def test_header_says_how_the_text_was_made(self):
        doc = Document(export(self.tr, Path(self.tmp.name) / "h.docx"))
        info = {r.cells[0].text: r.cells[1].text for r in doc.tables[0].rows}
        self.assertIn("להאזין בקפידה", info["מקור הטקסט"])

    def test_hostility_hit_inside_foreign_passage_is_unverified(self):
        lex = Path(self.tmp.name) / "k.txt"
        lex.write_text("[threat | 3 | threat]\nты пожалеешь\n", encoding="utf-8")
        res = analyse(self.tr, load_lexicon(lex))[1]
        self.assertEqual((res.severity, res.reliability), (3, UNVERIFIED))

    def test_hebrew_only_transcript_has_no_foreign_flag(self):
        tr = transcript([seg(0, [("שלום", .5, .95)])], [seg(0, [("שלום", .5, .95)])])
        self.assertFalse([f for f in tr.flags if f.kind == "foreign"])


if __name__ == "__main__":
    unittest.main()
