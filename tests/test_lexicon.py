import tempfile
import unittest
from pathlib import Path

from transcriber.lexicon import Glossary, classify_word, hebrew_stems


def kind(word):
    hit = classify_word(word)
    return hit[0] if hit else None


class LexiconTests(unittest.TestCase):
    def test_lo_homophones_always_flagged(self):
        for w in ("לא", "לו", "ולא", "שלא", "שלו", "כשלא", " לֹא,"):
            self.assertEqual(kind(w), "homophone", w)

    def test_homophone_priorities(self):
        self.assertEqual(classify_word("לא")[1], "high")
        self.assertEqual(classify_word("שלו")[1], "high")
        for w in ("עם", "על", "не", "ни"):
            self.assertEqual(classify_word(w)[1], "medium", w)

    def test_full_is_not_no(self):
        self.assertIsNone(kind("מלא"))  # "full" must not match לא via prefix stripping

    def test_im_homophones(self):
        self.assertEqual(kind("אם"), "homophone")
        self.assertEqual(kind("עם"), "homophone")

    def test_negations(self):
        for w in ("אין", "ואין", "בלי", "אף", "нет", "никогда"):
            self.assertEqual(kind(w), "negation", w)
        self.assertIsNone(kind("שאל"))  # "asked" is not a negation

    def test_russian_ne_ni(self):
        self.assertEqual(kind("не"), "homophone")
        self.assertEqual(kind("Ни"), "homophone")

    def test_numbers(self):
        for w in ("2.5", "5,000", "₪", "אלף", "שלושים", "ובאלפיים", "тысяч", "двести", "шекелей"):
            self.assertEqual(kind(w), "number", w)

    def test_dates(self):
        for w in ("מחר", "בשעה", "בשבת", "завтра", "часов", "понедельник"):
            self.assertEqual(kind(w), "datetime", w)

    def test_key_terms(self):
        for w in ("מזונות", "להעביר", "מבטיחה", "адвокат", "алименты"):
            self.assertEqual(kind(w), "key_term", w)

    def test_ordinary_words(self):
        for w in ("אכפת", "בוגר", "ты", "", "..."):
            self.assertIsNone(kind(w), w)

    def test_hebrew_stems(self):
        self.assertEqual(hebrew_stems("ובשעה"), {"ובשעה", "בשעה", "שעה"})
        self.assertEqual(hebrew_stems("לא"), {"לא"})
        self.assertEqual(hebrew_stems("שעה"), {"שעה"})  # no two-letter stems


class GlossaryTests(unittest.TestCase):
    def test_load_and_find(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "g.txt"
            p.write_text("# comment\nג'ון | Джон\nבית משפט\n\n", encoding="utf-8")
            g = Glossary.load(p)
        self.assertEqual(len(g), 2)
        words = [" אמרתי", " לג'ון", " שבית", " משפט", " Джон!"]
        hits = {(i, j) for i, j, _ in g.find(words)}
        self.assertEqual(hits, {(1, 2), (2, 4), (4, 5)})

    def test_missing_file(self):
        self.assertEqual(len(Glossary.load(None)), 0)
        self.assertEqual(len(Glossary.load("no/such/file.txt")), 0)


if __name__ == "__main__":
    unittest.main()
