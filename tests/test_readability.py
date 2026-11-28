"""Fixes from the WhatsApp voice-message test (2026-11-14): speaker count, split numbers,
highlighting choice, header details."""

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from docx import Document

from transcriber.config import DIARIZATION_MODEL, Settings
from transcriber.export_docx import SHADE, export
from transcriber.lexicon import Glossary
from transcriber.modelstore import missing_models
from transcriber.pipeline import build_transcript
from transcriber.util import call_time_from_filename

from helpers import pass_result, seg

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def two_turn_diar():
    # the separation model wrongly splits one voice in two (what happened on the WhatsApp files)
    return {"turns": [[0, 2, "SPEAKER_00"], [2, 5, "SPEAKER_01"]],
            "exclusive": [[0, 2, "SPEAKER_00"], [2, 5, "SPEAKER_01"]]}


def build(segments, settings, diar=None, meta_extra=None):
    meta = {"source_file": "WhatsApp Ptt 2026-01-01 at 12.00.00.ogg", "sha256": "ab" * 32,
            "num_speakers": settings.num_speakers, **(meta_extra or {})}
    return build_transcript(meta, [pass_result(segments)], diar, [], settings, Glossary())


class SpeakerCountTests(unittest.TestCase):
    def test_one_speaker_uses_the_typed_name(self):
        s = Settings(mode="hebrew", num_speakers=1, speaker_names=["John Doe"])
        tr = build([seg(0, [("לגבי", .5, .95), ("אחד", .5, .95)]), seg(3, [("אין", .5, .95), ("לי", .5, .95)])],
                   s, diar=two_turn_diar())
        self.assertEqual({t.speaker for t in tr.turns}, {"SPEAKER_00"})
        self.assertEqual({tr.display_name(t.speaker) for t in tr.turns}, {"John Doe"})
        self.assertFalse([f for f in tr.flags if f.kind == "speaker"])
        self.assertEqual(tr.meta["speaker_names_source"], "settings")

    def test_one_speaker_without_name_stays_neutral(self):
        tr = build([seg(0, [("שלום", .5, .95)])], Settings(mode="hebrew", num_speakers=1))
        self.assertEqual(tr.display_name(tr.turns[0].speaker), "דובר 1")
        self.assertEqual(tr.speaker_names, {})

    def test_several_names_are_not_assigned_automatically(self):
        s = Settings(mode="hebrew", num_speakers=2, speaker_names=["Jane Doe", "John Doe"])
        tr = build([seg(0, [("שלום", .5, .95)])], s, diar=two_turn_diar())
        self.assertEqual(tr.speaker_names, {})            # chosen by the user after listening

    def test_one_speaker_needs_no_speaker_model(self):
        self.assertFalse(Settings(num_speakers=1).runs_diarization)
        self.assertTrue(Settings(num_speakers=None).runs_diarization)
        s = Settings(num_speakers=1, general_model="nobody/a", hebrew_model="nobody/b")
        self.assertNotIn(DIARIZATION_MODEL, missing_models(s))


class SplitWordTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        # the engine writes "3,000" as " 3" + ",000" (no space before the second piece)
        words = [{"text": " הרזולוציה", "start": 0, "end": .5, "prob": .95},
                 {"text": " 3", "start": .5, "end": .7, "prob": .2},
                 {"text": ",000,", "start": .7, "end": 1, "prob": .95},
                 {"text": " על", "start": 1, "end": 1.3, "prob": .95}]
        self.tr = build([{"start": 0, "end": 1.3, "text": "".join(w["text"] for w in words), "words": words,
                          "avg_logprob": -.2, "compression_ratio": 1.2, "no_speech_prob": .01}],
                        Settings(mode="hebrew"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_one_number_flag_for_split_number(self):
        nums = [f for f in self.tr.flags if f.kind == "number"]
        self.assertEqual([(f.text, f.words) for f in nums], [("3,000,", [1, 2])])

    def test_flag_numbers_never_inside_the_number(self):
        doc = Document(export(self.tr, Path(self.tmp.name) / "x.docx"))
        para = next(p for p in doc.paragraphs if "הרזולוציה" in p.text)
        self.assertIn("3,000,[", para.text)               # the whole number first, then its flag numbers


class HighlightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tr = build([seg(0, [("לקחתי", .5, .95), ("שתי", .5, .95), ("קטעים", .5, .2)])], Settings(mode="hebrew"))

    def tearDown(self):
        self.tmp.cleanup()

    def shades(self, mode):
        doc = Document(export(self.tr, Path(self.tmp.name) / f"{mode}.docx", highlight=mode))
        para = next(p for p in doc.paragraphs if "לקחתי" in p.text)
        out = {}
        for r in para.runs:
            shd = r._r.rPr.find(W + "shd") if r._r.rPr is not None else None
            out[r.text.strip()] = shd.get(W + "fill") if shd is not None else None
        return doc, out

    def test_legal_review_colours_numbers(self):
        _, s = self.shades("legal")
        self.assertEqual(s["שתי"], SHADE["high"])

    def test_clean_reading_colours_only_uncertainty_but_reports_everything(self):
        doc, s = self.shades("clean")
        self.assertIsNone(s["שתי"])                        # a correct number is not coloured
        self.assertEqual(s["קטעים"], SHADE["medium"])     # the engine was unsure here
        report = doc.tables[-1]
        self.assertEqual(len(report.rows) - 1, len(self.tr.flags))   # the report still lists all flags
        info = {r.cells[0].text: r.cells[1].text for r in doc.tables[0].rows}
        self.assertIn("קריאה נקייה", info["סימון בטקסט"])

    def test_unknown_mode_rejected(self):
        with self.assertRaises(ValueError):
            export(self.tr, Path(self.tmp.name) / "x.docx", highlight="pretty")


class HeaderTests(unittest.TestCase):
    def test_whatsapp_file_name_date(self):
        self.assertEqual(call_time_from_filename("WhatsApp Ptt 2026-01-01 at 12.00.00.ogg"),
                         datetime(2026, 1, 1, 12, 0, 0))
        self.assertEqual(call_time_from_filename("WhatsApp Audio 2026-01-02 at 09.05.07.opus"),
                         datetime(2026, 1, 2, 9, 5, 7))

    def test_no_russian_line_when_there_is_no_russian(self):
        with tempfile.TemporaryDirectory() as d:
            tr = build([seg(0, [("שלום", .5, .95)])], Settings(num_speakers=1, speaker_names=["John Doe"]),
                       meta_extra={"foreign_from_general_s": 0.0,
                                   "passes": [{"pass": "hebrew", "model": "m", "options": {"language": "he"}},
                                              {"pass": "general", "model": "m", "options": {"language": None}}]})
            info = {r.cells[0].text: r.cells[1].text
                    for r in Document(export(tr, Path(d) / "x.docx")).tables[0].rows}
        self.assertEqual(info["מקור הטקסט"], "המודל העברי (לא זוהו קטעים ברוסית או באנגלית)")
        self.assertEqual(info["הפרדת דוברים"], "לא בוצעה: לפי ההגדרות יש דובר אחד בהקלטה")
        self.assertEqual(info["שמות הדוברים"], "נקבע בהגדרות: John Doe")


if __name__ == "__main__":
    unittest.main()
