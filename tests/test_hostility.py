import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from transcriber.config import Settings
from transcriber.hostility import (CHECK_TURN, DEFAULT_LEXICON, RELIABLE, SPEAKER_CHECK, UNVERIFIED, LexiconError,
                                   analyse, load_lexicon)
from transcriber.hostility_xlsx import FILLS, SHEET_LIST, SHEET_REVIEW, write
from transcriber.lexicon import Glossary
from transcriber.model import Flag
from transcriber.pipeline import build_transcript

from helpers import pass_result, seg

LEXICON = """
[threat | 3 | איום]
משטרה
ты пожалеешь
[insult | 2 | עלבון]
דפוק
re:(?<![\\w])[ובלמשה]{0,2}זין(?![\\w])
[pressure | 1 | לחץ]
אתה לא מסוגל
[legal | 0 | משפטי]
בית משפט
"""


def transcript(segments, diar=None):
    main = pass_result(segments)
    return build_transcript({"source_file": "Call X_260101_120000.m4a", "sha256": "ab" * 32},
                            [main], diar, [], Settings(num_speakers=2), Glossary())


class LexiconTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "k.txt"
        self.path.write_text(LEXICON, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_shipped_list_loads_and_has_russian(self):
        cats = load_lexicon(DEFAULT_LEXICON)
        self.assertEqual([c.level for c in cats], [3, 2, 1, 0])
        terms = [t for c in cats for t, _ in c.patterns]
        self.assertGreater(len(terms), 250)
        self.assertTrue(any("Ѐ" <= ch <= "ӿ" for t in terms for ch in t))

    def test_bad_files(self):
        bad = Path(self.tmp.name) / "bad.txt"
        bad.write_text("משטרה\n", encoding="utf-8")
        with self.assertRaises(LexiconError):
            load_lexicon(bad)
        bad.write_text("[x | 7 | y]\nמילה\n", encoding="utf-8")
        with self.assertRaises(LexiconError):
            load_lexicon(bad)

    def analyse_text(self, *words, prob=0.95):
        tr = transcript([seg(0, [(w, .5, prob) for w in words])])
        return tr, analyse(tr, load_lexicon(self.path))[0]

    def test_prefixes_and_endings(self):
        _, r = self.analyse_text("אני", "הולכת", "למשטרה")
        self.assertEqual((r.severity, r.terms), (3, ["משטרה"]))
        _, r = self.analyse_text("משפחה", "דפוקים")
        self.assertEqual(r.severity, 2)

    def test_russian_phrase(self):
        _, r = self.analyse_text("Ну", "ты", "пожалеешь,", "увидишь")
        self.assertEqual((r.severity, r.terms), (3, ["ты пожалеешь"]))

    def test_regex_boundary(self):
        _, r = self.analyse_text("מה", "שבזין", "שלך")
        self.assertEqual((r.severity, r.terms), (2, ["שבזין"]))   # the spoken word, not the pattern
        _, r = self.analyse_text("זינוק", "גדול")          # "leap" must not match
        self.assertEqual(r.severity, 0)

    def test_legal_words_never_colour(self):
        _, r = self.analyse_text("נלך", "לבית", "משפט")
        self.assertEqual((r.severity, r.legal_terms), (0, ["בית משפט"]))

    def test_reliability(self):
        _, r = self.analyse_text("אתה", "לא", "מסוגל")
        self.assertEqual(r.reliability, CHECK_TURN)      # לא/לו inside the phrase can flip its meaning
        _, r = self.analyse_text("משפחה", "דפוקה", prob=0.2)
        self.assertEqual(r.reliability, UNVERIFIED)      # the hostile word itself is uncertain
        _, r = self.analyse_text("אני", "הולכת", "למשטרה")
        self.assertEqual(r.reliability, RELIABLE)        # a money/legal transcript flag is not doubt

    def test_uncertain_speaker(self):
        diar = {"turns": [[0, 0.8, "A"]], "exclusive": [[0, 0.8, "A"]]}
        tr = transcript([seg(0, [("דפוק", .4, .95)])], diar)           # very short turn
        self.assertEqual(analyse(tr, load_lexicon(self.path))[0].reliability, SPEAKER_CHECK)

    def test_hit_on_disputed_word_is_unverified(self):
        tr = transcript([seg(0, [("אני", .5, .95), ("הולכת", .5, .95), ("למשטרה", .5, .95)])])
        tr.flags.append(Flag("disagreement", "medium", 1, 1.5, "למשטרה", "x", 0, [2], alternative="למשרד"))
        self.assertEqual(analyse(tr, load_lexicon(self.path))[0].reliability, UNVERIFIED)

    def test_both_speakers_same_rules(self):
        diar = {"turns": [[0, 1.6, "A"], [2, 3.6, "B"]], "exclusive": [[0, 1.6, "A"], [2, 3.6, "B"]]}
        tr = transcript([seg(0, [("משפחה", .8, .95), ("דפוקה", .8, .95)]),
                         seg(2, [("משפחה", .8, .95), ("דפוקה", .8, .95)])], diar)
        res = analyse(tr, load_lexicon(self.path))
        self.assertEqual([(tr.turns[r.turn].speaker, r.severity) for r in res], [("A", 2), ("B", 2)])


class ExcelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        lex = Path(self.tmp.name) / "k.txt"
        lex.write_text(LEXICON, encoding="utf-8")
        self.lexicon = load_lexicon(lex)
        self.tr = transcript([seg(0, [("אני", .5, .95), ("הולכת", .5, .95), ("למשטרה", .5, .95)]),
                              seg(5, [("Ну", .5, .95), ("ты", .5, .95), ("пожалеешь", .5, .95)]),
                              seg(10, [("סתם", .5, .95), ("שאלה", .5, .95)])])
        self.path = Path(self.tmp.name) / "h.xlsx"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self):
        return write(self.path, self.tr, analyse(self.tr, self.lexicon), {"lexicon_file": "k.txt",
                                                                          "lexicon_sha256": "0" * 64})

    def test_layout_colours_and_list(self):
        counts = self.write()
        self.assertEqual((counts["threat"], counts["insult"], counts["pressure"]), (2, 0, 0))
        wb = load_workbook(self.path)
        ws = wb[SHEET_REVIEW]
        self.assertTrue(ws.sheet_view.rightToLeft)
        self.assertEqual(ws.max_row, 4)                                   # header + every turn
        self.assertEqual(ws.cell(2, 5).value, "אני הולכת למשטרה")          # transcript text unchanged
        self.assertEqual(ws.cell(2, 5).fill.fgColor.rgb[-6:], FILLS[3])
        self.assertTrue(ws.cell(2, 5).font.bold)
        self.assertEqual(ws.cell(3, 5).alignment.horizontal, "left")      # Russian reads left-to-right
        self.assertEqual(ws.cell(4, 6).value, None)                       # nothing found: no colour, no label
        self.assertEqual(wb[SHEET_LIST].max_row, 3)                       # only the two flagged turns

    def test_manual_entries_survive_regeneration(self):
        self.write()
        wb = load_workbook(self.path)
        ws = wb[SHEET_REVIEW]
        ws.cell(4, 9).value = "לחץ / עוינות"
        ws.cell(4, 10).value = "sarcastic tone"
        wb.save(self.path)
        self.tr.speaker_names = {"x": "Jane Doe"}
        counts = self.write()
        ws = load_workbook(self.path)[SHEET_REVIEW]
        self.assertEqual((ws.cell(4, 9).value, ws.cell(4, 10).value), ("לחץ / עוינות", "sarcastic tone"))
        self.assertEqual(ws.cell(4, 5).fill.fgColor.rgb[-6:], FILLS[1])    # manual level colours the row
        self.assertEqual(counts["carried"], 1)
        self.assertTrue(self.path.with_name("h - previous version.xlsx").is_file())


if __name__ == "__main__":
    unittest.main()
