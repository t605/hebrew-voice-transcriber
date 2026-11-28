import tempfile
import unittest
import zipfile
from pathlib import Path

from docx import Document

from transcriber.export_docx import _PPR_ORDER, _RPR_ORDER, export

from test_pipeline import sample


def _order_ok(parent_xml_children, order):
    names = [c.tag.split("}")[-1] for c in parent_xml_children]
    ranks = [order.index(n) for n in names if n in order]
    return ranks == sorted(ranks)


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tr = sample()
        self.tr.speaker_names = {"SPEAKER_00": "John Doe", "SPEAKER_01": "Jane Doe"}
        self.path = export(self.tr, Path(self.tmp.name) / "out.docx")
        self.doc = Document(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def paragraphs(self):
        return [p for p in self.doc.paragraphs if "[00:00:0" in p.text]

    def test_turns_with_bold_names_and_exact_text(self):
        paras = self.paragraphs()
        self.assertEqual(len(paras), 4)
        first = paras[0]
        self.assertIn("אני לא", first.text)
        self.assertIn("העברתי", first.text)
        bold = [r.text for r in first.runs if r.bold]
        self.assertEqual(bold, ["John Doe:"])
        self.assertIn("Jane Doe:", paras[1].text)

    def test_hebrew_paragraph_is_rtl_russian_is_ltr(self):
        paras = self.paragraphs()
        bidi = lambda p: p._p.pPr is not None and p._p.pPr.find(
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}bidi") is not None
        val = lambda p: p._p.pPr.find(
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}bidi").get(
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val")
        self.assertTrue(bidi(paras[0]))
        self.assertIsNone(val(paras[0]))
        self.assertEqual(val(paras[1]), "0")  # Russian: explicitly left-to-right

    def test_inaudible_marker(self):
        text = self.paragraphs()[2].text
        self.assertIn("‪00:00:04–00:00:06‬", text)   # LTR embedding keeps the range in order
        self.assertIn("[לא נשמע ", text)

    def test_flag_numbers_and_report_tables(self):
        body = "\n".join(p.text for p in self.doc.paragraphs)
        self.assertIn("סימוני בדיקה:", body)
        info = {r.cells[0].text: r.cells[1].text for r in self.doc.tables[0].rows}
        self.assertEqual(info["שמות הדוברים"], "הוקצו ידנית על ידי המשתמש")
        self.assertEqual(info["מועד ההקלטה (משם הקובץ, לא מאומת)"], "-")  # sample meta has none
        self.assertEqual(info["SHA-256 של קובץ המקור"], "ab" * 32)
        headers = [[c.text for c in t.rows[0].cells] for t in self.doc.tables]
        self.assertIn("נבדק ✓ / תיקון", headers[-1])
        report = self.doc.tables[-1]
        self.assertEqual(len(report.rows) - 1, len(self.tr.flags))
        self.assertEqual(report.rows[1].cells[1].text, "גבוהה")  # highest priority first

    def test_tables_are_right_to_left(self):
        for t in self.doc.tables:
            self.assertIsNotNone(t._tbl.tblPr.find(
                "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}bidiVisual"))

    def test_xml_element_order_is_schema_valid(self):
        for p in self.doc.paragraphs:
            if p._p.pPr is not None:
                self.assertTrue(_order_ok(list(p._p.pPr), _PPR_ORDER), p.text)
            for r in p.runs:
                if r._r.rPr is not None:
                    self.assertTrue(_order_ok(list(r._r.rPr), _RPR_ORDER), r.text)

    def test_is_valid_zip(self):
        with zipfile.ZipFile(self.path) as z:
            self.assertIsNone(z.testzip())


if __name__ == "__main__":
    unittest.main()
