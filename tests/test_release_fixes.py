"""Defects found by the release test batch (2026-11-28): nothing the user typed is ever overwritten,
no name is filled in by itself, and a failure never looks like success."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))

from openpyxl import load_workbook  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLabel, QPushButton  # noqa: E402

from transcriber import pipeline, util  # noqa: E402
from transcriber.export_docx import export  # noqa: E402
from transcriber.hostility import LexiconError, analyse, load_lexicon  # noqa: E402
from transcriber.hostility_xlsx import write  # noqa: E402
from transcriber.ui import dialogs, jobs, theme, window  # noqa: E402
from transcriber.ui.logic import State  # noqa: E402

from test_ui_window import WindowBase, sample_transcript  # noqa: E402

app = QApplication.instance() or QApplication([])
theme.apply(app)
LEX = {"lexicon_file": "x.txt", "lexicon_sha256": "0" * 64}


class Temp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def file(self, name, text, encoding="utf-8"):
        p = self.dir / name
        p.write_bytes(text.encode(encoding))
        return p


class NeverOverwriteTests(Temp):
    def test_existing_word_file_is_never_replaced(self):
        tr, target = sample_transcript(), self.dir / "call.docx"
        target.write_bytes(b"corrections typed by the lawyer")
        second = export(tr, target)
        third = export(tr, target)
        self.assertEqual(target.read_bytes(), b"corrections typed by the lawyer")
        self.assertEqual(len({target, second, third}), 3)
        self.assertTrue(second.is_file() and third.is_file())
        self.assertTrue(second.name.startswith("call_") and second.suffix == ".docx")
        self.assertEqual(list(self.dir.glob("*.tmp")), [])

    def test_earlier_transcript_with_names_is_kept(self):
        p = self.file("transcript.json", json.dumps({"speaker_names": {"SPEAKER_00": "Jane Doe"}}))
        kept = pipeline.keep_named_transcript(p)
        self.assertIn("Jane Doe", kept.read_text(encoding="utf-8"))
        self.assertNotEqual(kept, p)
        self.assertIsNone(pipeline.keep_named_transcript(self.file("a.json", '{"speaker_names": {}}')))
        self.assertIsNone(pipeline.keep_named_transcript(self.dir / "missing.json"))

    def test_failed_excel_save_leaves_the_old_file_whole(self):
        tr, target = sample_transcript(), self.dir / "h.xlsx"
        lexicon = load_lexicon()
        write(target, tr, analyse(tr, lexicon), LEX)
        before = target.read_bytes()
        with mock.patch("openpyxl.workbook.workbook.Workbook.save", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                write(target, tr, analyse(tr, lexicon), LEX)
        self.assertEqual(target.read_bytes(), before)
        self.assertEqual(list(self.dir.glob("*.tmp")), [])

    def test_damaged_excel_does_not_replace_the_previous_version(self):
        tr, target = sample_transcript(), self.dir / "h.xlsx"
        previous = self.dir / "h - previous version.xlsx"
        previous.write_bytes(b"good notes")
        target.write_bytes(b"damaged")
        write(target, tr, analyse(tr, load_lexicon()), LEX)
        self.assertEqual(previous.read_bytes(), b"good notes")
        self.assertTrue(any(p.read_bytes() == b"damaged" for p in self.dir.glob("h - unreadable*.xlsx")))

    def test_speaker_name_is_never_an_excel_formula(self):
        tr, target = sample_transcript(), self.dir / "h.xlsx"
        tr.speaker_names = {"SPEAKER_00": "=1+1"}
        write(target, tr, analyse(tr, load_lexicon()), LEX)
        cell = load_workbook(target).worksheets[0].cell(row=2, column=3)
        self.assertEqual((cell.value, cell.data_type), ("=1+1", "s"))


class WordListTests(Temp):
    def test_list_not_saved_as_utf8(self):
        with self.assertRaises(LexiconError):
            load_lexicon(self.file("w.txt", "[threat | 3 | איום]\nמשטרה\n", "cp1255"))

    def test_empty_or_match_everything_expression(self):
        for line in ("re:", "re:   ", "re: x*"):
            with self.assertRaises(LexiconError, msg=line):
                load_lexicon(self.file("w.txt", f"[threat | 3 | a]\n{line}\n"))

    def test_playlist_is_not_a_recording(self):
        for text in ("ffconcat version 1.0\nfile x", "#EXTM3U\nx", "\ufeff  [playlist]\n"):
            self.assertTrue(util.looks_like_playlist(self.file("a.m4a", text)), text)
        self.assertFalse(util.looks_like_playlist(self.file("b.ogg", "OggS....")))


class JobTests(Temp):
    def run_job(self, run_log, hostility=True):
        messages = []
        from transcriber.control import RunControl
        control = RunControl(on_log=lambda m: messages.append(("log", m)))
        self.file("run_log.json", json.dumps(run_log))
        settings = mock.Mock(hostility=hostility)
        with mock.patch.object(jobs, "keep_awake"):
            jobs.transcribe([Path("a.ogg")], settings, control, messages.append,
                            process=lambda f, s, c: self.dir)
        return messages[-1][1]

    def test_missing_excel_or_changed_source_is_not_success(self):
        ok = {"status": "done", "sha256": "a", "sha256_after": "a", "hostility": {"file": "x"}}
        self.assertEqual(self.run_job(ok), State.FINISHED)
        self.assertEqual(self.run_job({**ok, "hostility": None}), State.FINISHED_ERRORS)
        self.assertEqual(self.run_job({**ok, "hostility": None}, hostility=False), State.FINISHED)
        self.assertEqual(self.run_job({**ok, "sha256_after": "b"}), State.FINISHED_ERRORS)

    def test_downloads_keep_the_pc_awake_and_never_show_the_token(self):
        messages = []

        def fetch(repo, token=None, log=print):
            raise OSError(f"bad header {token}")
        with mock.patch.object(jobs, "keep_awake") as awake:
            jobs.download_models(["a/x"], "hf_SECRET", lambda m: messages.append(m), lambda m: None,
                                 fetch=fetch)
        self.assertNotIn("hf_SECRET", "".join(messages))
        self.assertEqual([c.args[0] for c in awake.call_args_list], [True, False])


class DialogTests(unittest.TestCase):
    def test_typed_name_is_not_completed_to_another(self):
        d = dialogs.SpeakerDialog(None, sample_transcript(), ["Daniela Roe", "John Doe"])
        d.show()
        box = d.boxes["SPEAKER_00"]
        box.setFocus()
        box.lineEdit().selectAll()
        QTest.keyClicks(box.lineEdit(), "Dan")
        QTest.keyClick(box.lineEdit(), Qt.Key_Tab)
        self.assertEqual(d.mapping()["SPEAKER_00"], "Dan")
        d.close()

    def test_dialog_names_the_recording_and_offers_another(self):
        d = dialogs.SpeakerDialog(None, sample_transcript("call_0900.m4a"), [], Path("D:/out/call_0900_ab"))
        text = " ".join(l.text() for l in d.findChildren(QLabel))
        self.assertIn("call_0900.m4a", text)
        self.assertIn("call_0900_ab", text)
        other = [b for b in d.findChildren(QPushButton) if "another" in b.text()]
        self.assertEqual(len(other), 1)
        other[0].click()
        self.assertTrue(d.wants_another)

    def test_enter_does_not_export_by_itself(self):
        d = dialogs.SpeakerDialog(None, sample_transcript(), [])
        box = d.findChild(QDialogButtonBox)
        self.assertFalse(any(b.isDefault() or b.autoDefault() for b in box.buttons()))

    def test_token_loses_pasted_line_breaks(self):
        d = dialogs.TokenDialog(None)
        d.entry.setText(" hf_ab\r\n cd ")
        self.assertEqual(d.value(), "hf_abcd")


class WindowTests(WindowBase):
    def transcript(self, folder):
        folder.mkdir()
        p = folder / "transcript.json"
        p.write_text(json.dumps(sample_transcript().to_dict(), ensure_ascii=False), encoding="utf-8")
        return p

    def test_start_forgets_the_earlier_result(self):
        rec = self.dir / "rec" / "a.ogg"
        rec.parent.mkdir()
        rec.write_bytes(b"x")
        self.win.last_output = self.dir
        self.win.src_edit.setText(str(rec))
        self.win.out_edit.setText(str(self.dir / "out"))
        self.win.host_check.setChecked(False)

        def fake(files, settings, control, post):
            post(("end", State.STOPPED))
        with mock.patch("transcriber.modelstore.missing_models", return_value=[]), \
                mock.patch.object(window.jobs, "transcribe", fake):
            self.win.start()
            self.win.worker.join(3)
        self.assertIsNone(self.win.last_output)

    def test_choose_another_transcript(self):
        first, second = self.transcript(self.dir / "one"), self.transcript(self.dir / "two")
        self.win.last_output = first.parent
        self.win.choose_transcript = lambda: second
        answers = [window.ANOTHER, {"SPEAKER_00": "Jane Doe"}]
        self.win.ask_speakers = lambda tr, names, folder: answers.pop(0)
        self.win.host_check.setChecked(False)
        self.export()
        self.assertTrue(list(second.parent.glob("*_names.docx")))
        self.assertFalse(list(first.parent.glob("*.docx")))

    def test_bad_word_or_names_list_stops_before_the_long_run(self):
        rec = self.dir / "rec" / "a.ogg"
        rec.parent.mkdir()
        rec.write_bytes(b"x")
        self.win.src_edit.setText(str(rec))
        self.win.out_edit.setText(str(self.dir / "out"))
        self.win.gloss_edit.setText(str(self.dir / "missing.txt"))
        self.win.start()
        bad = self.dir / "names.txt"
        bad.write_bytes("שם".encode("cp1255"))
        self.win.gloss_edit.setText(str(bad))
        self.win.start()
        self.win.gloss_edit.setText("")
        with mock.patch("transcriber.hostility.load_lexicon", side_effect=LexiconError("line 3")):
            self.win.start()
        self.assertEqual([t for t, _ in self.told], ["Names / terms list"] * 2 + ["Hostility word list"])
        self.assertIsNone(self.win.worker)

    def test_saved_login_does_not_block_typing_a_new_token(self):
        seen = []

        def fake(repos, token, log, post):
            seen.append((repos, token))
        for typed, expected in (("hf_new", "hf_new"), ("", None)):
            self.win.ask_token = lambda saved=False, t=typed: t
            with mock.patch("transcriber.modelstore.missing_models", return_value=[window.DIARIZATION_MODEL]), \
                    mock.patch("transcriber.modelstore.hf_token", return_value="hf_old"), \
                    mock.patch.object(window.jobs, "download_models", fake):
                self.win.download_models()
                self.win.worker.join(3)
            self.assertEqual(seen[-1], ([window.DIARIZATION_MODEL], expected))
            self.win.set_state(State.READY)


if __name__ == "__main__":
    unittest.main()
