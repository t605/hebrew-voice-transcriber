"""Defects found by the release test of 2026-11-30 (Word and Excel files)."""

import tempfile
import unittest
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from openpyxl import load_workbook

from transcriber import export_docx
from transcriber.export_docx import export
from transcriber.hostility import analyse, load_lexicon
from transcriber.hostility_xlsx import C_TEXT, SHEET_HELP, SHEET_REVIEW, write
from transcriber.model import Flag, Transcript, Turn, Word
from transcriber.util import is_hebrew_line


def turn(i, text, speaker="SPEAKER_00", inaudible=False):
    words = [] if inaudible else [Word(text=" " + w, start=i + n * .1, end=i + n * .1 + .05, prob=.9, speaker=speaker)
                                  for n, w in enumerate(text.split())]
    return Turn(speaker=speaker, start=float(i), end=i + 1.0, words=words, inaudible=inaudible,
                status="inaudible" if inaudible else "requires_review")


def transcript(flags=(), names=None, **meta):
    base = {"source_file": "call.ogg", "sha256": "ab" * 32, "duration_s": 4.0, "num_speakers": 1,
            "passes": [{"pass": "hebrew", "model": "m", "options": {"language": "he"}}]}
    base.update(meta)
    return Transcript(meta=base, turns=[turn(0, "שלום מה שלומך"), turn(1, "", inaudible=True),
                                        turn(2, "זה PowerShell Administrator Configuration"),
                                        turn(3, "Привет как дела")],
                      flags=list(flags), speaker_names=dict(names or {}))


def rtl(paragraph) -> bool:
    bidi = paragraph._p.pPr.find(qn("w:bidi"))
    return bidi is not None and bidi.get(qn("w:val")) != "0"


class Temp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def word(self, tr, highlight="legal"):
        return Document(str(export(tr, self.dir / "a.docx", highlight=highlight)))

    @staticmethod
    def text(doc):
        cells = [c.text for t in doc.tables for r in t.rows for c in r.cells]
        return "\n".join([p.text for p in doc.paragraphs] + cells)


class SpeakerNameSourceTests(Temp):
    """H10: a name typed at export on a one-speaker recording was written "set in the settings"."""

    def test_a_manual_name_is_called_manual(self):
        text = self.text(self.word(transcript(names={"SPEAKER_00": "Jane Doe"}, speaker_names_source="manual")))
        self.assertIn("הוקצו ידנית", text)
        self.assertNotIn("נקבע בהגדרות", text)

    def test_a_name_without_a_recorded_source_is_not_claimed_to_come_from_the_settings(self):
        text = self.text(self.word(transcript(names={"SPEAKER_00": "Jane Doe"})))
        self.assertNotIn("נקבע בהגדרות", text)

    def test_a_name_from_the_settings_is_still_called_so(self):
        text = self.text(self.word(transcript(names={"SPEAKER_00": "Jane Doe"}, speaker_names_source="settings")))
        self.assertIn("נקבע בהגדרות: Jane Doe", text)


class HonestWordingTests(Temp):
    def test_no_claim_that_every_risky_word_is_marked(self):
        note = export_docx.HIGHLIGHT_NOTE["legal"]
        self.assertNotIn("כל מילה", note)
        self.assertIn("גם מילים שאינן מסומנות", note)

    def test_the_first_section_is_not_called_faithful(self):
        headings = [p.text for p in self.word(transcript()).paragraphs if p.style.name.startswith("Heading")]
        self.assertFalse([h for h in headings if "נאמן" in h], headings)

    def test_a_single_pass_report_does_not_mention_a_second_pass(self):
        self.assertNotIn("שני המעברים", self.text(self.word(transcript())))

    def test_a_two_pass_report_still_does(self):
        passes = [{"pass": n, "model": "m", "options": {"language": None}} for n in ("hebrew", "general")]
        self.assertIn("שני המעברים", self.text(self.word(transcript(passes=passes))))


class ReadabilityTests(Temp):
    def flags(self):
        return [Flag("homophone", "high", 0.0, 0.1, "לא", "סיבה", 0, [0], speaker="SPEAKER_00", id=1),
                Flag("low_confidence", "medium", 0.1, 0.2, "מה", "ביטחון נמוך", 0, [1], speaker="SPEAKER_00", id=2),
                Flag("disagreement", "high", 3.0, 3.1, "שלום", "המעבר השני שמע רוסית", 3, [0],
                     alternative="Привет как дела у тебя сегодня вечером", speaker="SPEAKER_00", id=3)]

    def test_high_priority_is_marked_without_colour_too(self):
        text = self.text(self.word(transcript(self.flags())))
        self.assertIn("[1*]", text)
        self.assertIn("[2]", text)
        self.assertIn("(*)", text)

    def test_the_unclear_table_has_a_priority_column(self):
        doc = self.word(transcript(self.flags()))
        self.assertTrue(any("עדיפות" in [c.text for c in t.rows[0].cells] and "חלופה אפשרית" in
                            [c.text for c in t.rows[0].cells] for t in doc.tables))

    def test_flag_numbers_and_statuses_are_large_enough(self):
        for p in self.word(transcript(self.flags())).paragraphs:
            for run in p.runs:
                if run.font.superscript:
                    self.assertGreaterEqual(run.font.size.pt, 10)
                if run.text.startswith("  ("):
                    self.assertGreaterEqual(run.font.size.pt, 9)

    def test_hebrew_lines_stay_right_to_left(self):
        doc = self.word(transcript())
        body = [p for p in doc.paragraphs if p.text.startswith("[00:00:0")]
        self.assertEqual([rtl(p) for p in body], [True, True, True, False])

    def test_the_line_direction_rule(self):
        self.assertTrue(is_hebrew_line(""))
        self.assertTrue(is_hebrew_line("1,500"))
        self.assertTrue(is_hebrew_line("זה PowerShell Administrator Configuration של"))
        self.assertFalse(is_hebrew_line("Привет как дела"))
        self.assertFalse(is_hebrew_line("call me tomorrow"))

    def test_reason_cells_stay_right_to_left_with_long_foreign_text(self):
        doc = self.word(transcript(self.flags()))
        cells = [c for t in doc.tables for r in t.rows for c in r.cells if "המעבר השני שמע רוסית" in c.text]
        self.assertTrue(cells)
        self.assertTrue(all(rtl(c.paragraphs[0]) for c in cells))


class WarningTests(Temp):
    def test_damage_is_said_at_the_top_of_the_word_file(self):
        tr = transcript(audio_warnings=[{"code": "short", "text": "x"}])
        first = [p.text for p in self.word(tr).paragraphs[:6]]
        self.assertTrue(any(export_docx.WARNING_HE["short"] in t for t in first), first)

    def test_a_healthy_file_has_no_warning(self):
        text = self.text(self.word(transcript(audio_warnings=[], source_changed=False)))
        for warning in export_docx.WARNING_HE.values():
            self.assertNotIn(warning, text)

    def test_every_warning_code_has_hebrew_wording(self):
        self.assertEqual(set(export_docx.WARNING_HE),
                         {"damaged", "short", "longer", "ogg", "streams", "source_changed"})


class ModeNoteTests(Temp):
    """N-H7, N-M7: the report promised a comparison that this recording type never makes."""

    CLAIM = "כאשר שני המעברים אינם מסכימים"

    def passes(self, *names):
        return [{"pass": n, "model": "m", "options": {"language": None}} for n in names]

    def test_only_the_voice_message_type_compares_with_the_general_model(self):
        self.assertIn(self.CLAIM, self.text(self.word(transcript(passes=self.passes("hebrew", "general")))))
        call = self.text(self.word(transcript(passes=self.passes("hebrew", "backup", "general"))))
        self.assertNotIn(self.CLAIM, call)
        self.assertIn("שני מודלים לעברית", call)

    def test_a_single_pass_header_does_not_list_disagreements(self):
        self.assertNotIn("אי-התאמה בין המעברים", self.text(self.word(transcript())))


class SortSafetyTests(Temp):
    """N-H5: sorting in Excel moved the notes away from the hidden key of their line."""

    def test_the_filter_covers_the_hidden_key_column(self):
        tr, target = transcript(), self.dir / "h.xlsx"
        write(target, tr, analyse(tr, load_lexicon()), {"lexicon_file": "x", "lexicon_sha256": "0" * 64})
        self.assertTrue(load_workbook(target)[SHEET_REVIEW].auto_filter.ref.startswith("A1:K"))


class ExcelTests(Temp):
    def test_help_speaks_of_all_speakers_and_hebrew_lines_stay_right_to_left(self):
        tr, target = transcript(), self.dir / "h.xlsx"
        write(target, tr, analyse(tr, load_lexicon()), {"lexicon_file": "x", "lexicon_sha256": "0" * 64})
        wb = load_workbook(target)
        helptext = "\n".join(str(r[0].value or "") for r in wb[SHEET_HELP].iter_rows())
        self.assertNotIn("שני הדוברים", helptext)
        self.assertIn("כל הדוברים", helptext)
        order = [wb[SHEET_REVIEW].cell(row=r, column=C_TEXT).alignment.readingOrder for r in range(2, 6)]
        self.assertEqual(order, [2, 2, 2, 1])


if __name__ == "__main__":
    unittest.main()
