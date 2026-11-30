"""Phone-call mode (variant B): large Hebrew model, turbo recovers skipped speech, general for foreign."""

import tempfile
import unittest
from pathlib import Path

from docx import Document

from transcriber.config import Settings
from transcriber.export_docx import export
from transcriber.lexicon import Glossary
from transcriber.merge import fill_from_backup
from transcriber.modelstore import missing_models
from transcriber.pipeline import build_transcript

from helpers import pass_result, seg

SKIPPED = [("השמש", .4, .9), ("זורחת", .4, .9), ("מעל", .4, .9), ("ההרים", .4, .9), ("הגבוהים", .4, .9)]  # invented


def passes():
    main = pass_result([seg(0, [("שלום", .4, .95)]), seg(20, [("תודה", .4, .95)])])
    backup = pass_result([seg(0, [("שלום", .4, .95)]), seg(10, SKIPPED), seg(20, [("תודה", .4, .95)])], "backup")
    general = pass_result([seg(0, [("שלום", .4, .95)]), seg(20, [("תודה", .4, .95)])], "general", None)
    return main, backup, general


class CallModeTests(unittest.TestCase):
    def test_passes_and_models(self):
        s = Settings(mode="call")
        self.assertEqual([(p.name, p.model) for p in s.passes()],
                         [("hebrew", "ivrit-large"), ("backup", "ivrit-turbo"), ("general", "large-v3")])
        s = Settings(mode="call", call_model="nobody/big", hebrew_model="nobody/fast", general_model="nobody/gen",
                     diarize=False)
        self.assertEqual(missing_models(s), ["nobody/big", "nobody/fast", "nobody/gen"])

    def test_backup_fills_only_skipped_speech(self):
        main, backup, _ = passes()
        filled = fill_from_backup(main, backup)
        self.assertEqual([s["text"].strip() for s in filled["segments"]], ["שלום", "השמש זורחת מעל ההרים הגבוהים", "תודה"])
        self.assertEqual([s.get("source") for s in filled["segments"]], [None, "backup", None])

    def test_short_gaps_are_not_filled(self):
        main = pass_result([seg(0, [("א", .4, .9)])])
        backup = pass_result([seg(5, [("ב", .4, .9)] * 3)], "backup")
        self.assertEqual(len(fill_from_backup(main, backup)["segments"]), 1)

    def test_transcript_shows_recovered_text_marked(self):
        meta = {"source_file": "c.m4a", "sha256": "ab" * 32}
        tr = build_transcript(meta, list(passes()), None, [(0, 21)], Settings(mode="call", num_speakers=1), Glossary())
        text = " ".join(t.text for t in tr.turns)
        self.assertIn("השמש זורחת", text)
        flagged = [f for f in tr.flags if f.kind == "difficult" and "הושלם" in f.reason]
        self.assertEqual(len(flagged), 1)
        self.assertEqual(tr.meta["backup_filled_s"], 2.0)
        with tempfile.TemporaryDirectory() as d:
            doc = Document(export(tr, Path(d) / "c.docx"))
        self.assertTrue(any("קטע קשה: להאזין בקפידה" in p.text and "השמש" in p.text for p in doc.paragraphs))
        info = {r.cells[0].text: r.cells[1].text for r in doc.tables[0].rows}
        self.assertIn("שיחת טלפון", info["מקור הטקסט"])


if __name__ == "__main__":
    unittest.main()
