"""Defects found by the second wave of the release test (2026-11-28): Enter must press only what has
the focus, nothing the user typed is lost, and the window never says more than what happened."""

import json
import os
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))

from docx import Document  # noqa: E402
from openpyxl import load_workbook  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QLabel  # noqa: E402

from transcriber.export_docx import export  # noqa: E402
from transcriber.hostility import analyse, load_lexicon  # noqa: E402
from transcriber.hostility_xlsx import C_NOTES, SHEET_REVIEW, write  # noqa: E402
from transcriber.ui import dialogs, jobs, logic, theme, window  # noqa: E402
from transcriber.ui.logic import State  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_release_fixes import LEX, Temp  # noqa: E402
from test_ui_window import WindowBase, sample_transcript  # noqa: E402

app = QApplication.instance() or QApplication([])
theme.apply(app)


def shown(widget):
    widget.show()
    widget.activateWindow()
    app.processEvents()
    return widget


def press_enter(dialog, focus=None):
    if focus is not None:
        focus.setFocus()
        app.processEvents()
    QTest.keyClick(dialog.focusWidget() or dialog, Qt.Key_Return)
    app.processEvents()


class EnterKeyTests(unittest.TestCase):
    def naming(self):
        d = shown(dialogs.SpeakerDialog(None, sample_transcript(), ["Jane Doe"]))
        self.addCleanup(d.close)
        box = d.findChild(QDialogButtonBox)
        return d, box.button(QDialogButtonBox.Ok), box.button(QDialogButtonBox.Cancel)

    def test_enter_alone_never_exports(self):
        d, _, _ = self.naming()
        for focus in (None, d.boxes["SPEAKER_00"]):
            press_enter(d, focus)
            self.assertTrue(d.isVisible())
            self.assertNotEqual(d.result(), QDialog.Accepted)

    def test_enter_on_a_button_presses_that_button(self):
        d, _, cancel = self.naming()
        press_enter(d, cancel)
        self.assertEqual((d.isVisible(), d.result()), (False, QDialog.Rejected))
        d, ok, _ = self.naming()
        press_enter(d, ok)
        self.assertEqual(d.result(), QDialog.Accepted)

    def test_token_dialog(self):
        d = shown(dialogs.TokenDialog(None, saved_login=True))
        press_enter(d, d.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))
        self.assertEqual(d.result(), QDialog.Rejected)
        d = shown(dialogs.TokenDialog(None))
        press_enter(d, d.entry)
        self.assertNotEqual(d.result(), QDialog.Accepted)  # an empty box starts no download
        d.entry.setText("hf_x")
        press_enter(d, d.entry)
        self.assertEqual(d.result(), QDialog.Accepted)


class NotesTests(Temp):
    def notes_of(self, path):
        ws = load_workbook(path)[SHEET_REVIEW]
        return [ws.cell(row=r, column=C_NOTES).value for r in range(2, ws.max_row + 1)]

    def test_a_note_is_never_lost_and_unmatched_ones_are_counted(self):
        tr, target = sample_transcript(), self.dir / "h.xlsx"
        lexicon = load_lexicon()
        write(target, tr, analyse(tr, lexicon), LEX)
        wb = load_workbook(target)
        wb[SHEET_REVIEW].cell(row=2, column=C_NOTES, value="heard at the office")
        wb.save(target)
        tr.turns[0].words[0].text = " אחר"  # the line changed, so the note cannot be matched
        counts = write(target, tr, analyse(tr, lexicon), LEX)
        self.assertEqual((counts["carried"], counts["not_carried"]), (0, 1))
        write(target, tr, analyse(tr, lexicon), LEX)
        write(target, tr, analyse(tr, lexicon), LEX)
        kept = [p for p in self.dir.glob("h - previous version*.xlsx")
                if "heard at the office" in self.notes_of(p)]
        self.assertEqual(len(kept), 1)


class DialogLayoutTests(unittest.TestCase):
    FOLDER = Path("C:/Users/someone/Documents") / ("a_very_long_recording_name_" * 6)

    def test_long_folder_does_not_widen_the_dialog(self):
        d = shown(dialogs.SpeakerDialog(None, sample_transcript(), [], self.FOLDER))
        self.addCleanup(d.close)
        self.assertLess(d.minimumSizeHint().width(), 900)

    def test_focus_starts_in_the_first_name_box(self):
        d = shown(dialogs.SpeakerDialog(None, sample_transcript(), []))
        self.addCleanup(d.close)
        first = d.boxes["SPEAKER_00"]
        self.assertTrue(d.focusWidget() in (first, first.lineEdit()), d.focusWidget())

    def test_with_no_names_typed_the_dialog_says_to_type_one(self):
        d = dialogs.SpeakerDialog(None, sample_transcript(), [])
        self.assertEqual(d.boxes["SPEAKER_00"].count(), 1)  # only the neutral label to choose
        self.assertTrue(any("type a name for each speaker" in l.text() for l in d.findChildren(QLabel)))

    def test_hebrew_samples_are_laid_out_right_to_left_even_when_they_start_in_english(self):
        tr = sample_transcript()
        tr.turns[0].words[0].text = " Windows"
        d = dialogs.SpeakerDialog(None, tr, [])
        texts = [l.text() for l in d.findChildren(QLabel)]
        self.assertTrue(any(t.startswith("\u200fWindows") for t in texts), texts)
        self.assertTrue(any("typed corrections" in t.lower() for t in texts))

    def test_token_steps_can_be_selected_and_name_every_step(self):
        d = dialogs.TokenDialog(None)
        text = [l for l in d.findChildren(QLabel) if "starts with 'Agree'" in l.text()]
        self.assertEqual(len(text), 1)
        self.assertIn("account", text[0].text())
        self.assertTrue(text[0].textInteractionFlags() & Qt.TextSelectableByMouse)


    def test_token_dialog_says_that_name_and_email_are_shared(self):
        for saved in (False, True):
            d = dialogs.TokenDialog(None, saved_login=saved)
            notes = [l for l in d.findChildren(QLabel) if "e-mail address are shared" in l.text()]
            self.assertEqual(len(notes), 1)
            self.assertIn("user name", notes[0].text())
            self.assertIn("authors", notes[0].text())
            self.assertIn("do not click", notes[0].text())
            # read before the box where the token goes
            self.assertLess(d.body.indexOf(notes[0]), d.body.indexOf(d.entry))
            self.assertGreaterEqual(d.body.indexOf(notes[0]), 0)

    def test_no_text_is_cut_off_in_the_token_dialog(self):
        d = shown(dialogs.TokenDialog(None, saved_login=True))
        self.addCleanup(d.close)
        for item in d.findChildren(QLabel):
            self.assertTrue(item.wordWrap() or item.sizeHint().width() <= item.width(), item.text())


class TermsWindowTests(WindowBase):
    def test_the_terms_window_says_that_name_and_email_are_shared(self):
        asked = []
        self.win.ask = lambda title, text: asked.append(text) or False
        self.win._offer_terms_page("pyannote/x")
        self.assertEqual(len(asked), 1)
        self.assertIn("e-mail address are shared", asked[0])
        self.assertIn("do not click", asked[0])


class FocusTests(WindowBase):
    def test_every_main_button_shows_the_focus(self):
        shown(self.win)
        self.addCleanup(self.win.hide)
        self.win.out_edit.setText(str(self.dir))
        for name in ("btn_start", "btn_stop", "btn_pause", "btn_download", "btn_export", "btn_open", "btn_file"):
            self.win.set_state(State.TRANSCRIBING if name in ("btn_stop", "btn_pause") else State.READY)
            button = getattr(self.win, name)
            self.win.src_edit.clearFocus()
            self.win.setFocus()
            app.processEvents()
            plain = button.grab().toImage()
            button.setFocus(Qt.TabFocusReason)
            app.processEvents()
            focused = button.grab().toImage()
            button.clearFocus()
            self.assertNotEqual(plain, focused, name)

    def test_focus_moves_to_pause_when_a_job_starts(self):
        shown(self.win)
        self.addCleanup(self.win.hide)
        self.win.btn_start.setFocus()
        app.processEvents()
        self.win.set_state(State.TRANSCRIBING)
        self.assertIs(self.win.focusWidget(), self.win.btn_pause)


class HonestyTests(WindowBase):
    def download(self, missing):
        self.win.ask_token = lambda saved=False: window.SKIP

        def fake(repos, token, log, post):
            post(("end", State.DOWNLOADED))
        with mock.patch("transcriber.modelstore.missing_models", return_value=list(missing)), \
                mock.patch("transcriber.modelstore.hf_token", return_value=None), \
                mock.patch.object(window.jobs, "download_models", fake):
            self.win.download_models()
            if self.win.worker:
                self.win.worker.join(3)
            self.win.poll()

    def test_skipped_speaker_model_is_said_in_the_footer(self):
        for missing in (["a/model", window.DIARIZATION_MODEL], [window.DIARIZATION_MODEL]):
            self.download(missing)
            self.assertIn("speaker model was NOT downloaded", self.win.footer.text(), missing)
        self.download(["a/model"])
        self.assertNotIn("NOT downloaded", self.win.footer.text())

    def test_finished_footer_says_to_name_speakers_before_correcting(self):
        self.assertIn("before you type corrections", logic.footer_text(State.FINISHED))

    def test_cleared_names_stay_cleared(self):
        self.win.names_edit.setText("")
        self.win.save_prefs()
        other = self.make()
        self.assertEqual(other.names_edit.text(), "")
        other.timer.stop()

    def test_progress_keeps_the_file_count_with_a_long_name(self):
        name = "recording_" * 20 + ".ogg"
        self.win.handle(("file", 1, 2, name))
        text = self.win.progress_label.text()
        self.assertTrue(text.startswith("File 1 of 2"), text)
        self.assertLess(len(text), 90)
        self.assertIn("\u2068", text)

    def test_download_progress_counts_the_models(self):
        self.win.handle(("download", "org/second", 2, 3))
        self.assertEqual(self.win.progress_label.text(), "Downloading model 2 of 3: second")

    def test_refused_token_is_explained(self):
        lines = []

        def fetch(repo, token=None, log=print):
            raise OSError("401 Client Error: Unauthorized")
        with mock.patch.object(jobs, "keep_awake"):
            jobs.download_models(["a/x"], "hf_bad", lines.append, lambda m: None, fetch=fetch)
        self.assertIn("did not accept the token", " ".join(lines))

    def test_permission_error_has_a_next_step(self):
        text = logic.friendly_error(PermissionError(13, "Permission denied", "x.docx"))
        self.assertIn("Close", text)
        self.assertIn("x.docx", text)
        self.assertEqual(logic.friendly_error(ValueError("bad")), "ValueError: bad")

    def test_first_output_file_is_highlighted(self):
        (self.dir / "a.docx").write_bytes(b"x")
        self.win.show_files(self.dir)
        self.assertIsNotNone(self.win.files_view.currentItem())
        self.assertTrue(self.win.files_view.currentItem().isSelected())


class ExportSafetyTests(WindowBase):
    def transcript(self, name="transcript.json", speaker_names=None):
        tr = sample_transcript()
        tr.speaker_names = speaker_names or {}
        p = self.dir / name
        p.write_text(json.dumps(tr.to_dict(), ensure_ascii=False), encoding="utf-8")
        return p

    def test_the_kept_copy_can_be_chosen_and_is_not_changed(self):
        current = self.transcript()
        kept = self.transcript("transcript_with_names.json", {"SPEAKER_00": "Jane Doe"})
        before = current.read_bytes(), kept.read_bytes()
        self.win.last_output = None
        self.win.choose_transcript = lambda: kept
        self.win.host_check.setChecked(False)
        seen = []
        self.win.ask_speakers = lambda tr, names, folder: seen.append(dict(tr.speaker_names)) or tr.speaker_names
        self.export()
        self.assertEqual(seen, [{"SPEAKER_00": "Jane Doe"}])
        self.assertEqual((current.read_bytes(), kept.read_bytes()), before)
        self.assertTrue((self.dir / "call_names.docx").is_file(), self.told)

    def test_a_newer_run_is_not_overwritten_by_an_open_dialog(self):
        p = self.transcript()
        self.win.last_output = self.dir
        newer = p.read_text(encoding="utf-8").replace("call.m4a", "call2.m4a")

        def answer(tr, names, folder):
            p.write_text(newer, encoding="utf-8")  # a run finished while the window was open
            return {"SPEAKER_00": "Jane Doe"}
        self.win.ask_speakers = answer
        self.export()
        self.assertEqual(p.read_text(encoding="utf-8"), newer)
        self.assertEqual(list(self.dir.glob("*.docx")), [])
        self.assertEqual(self.told[0][0], "Nothing was exported")

    def test_an_existing_excel_file_never_keeps_old_names_silently(self):
        self.transcript()
        (self.dir / "call_hostility.xlsx").write_bytes(b"old")
        self.win.last_output = self.dir
        self.win.host_check.setChecked(False)
        self.win.ask_speakers = lambda tr, names, folder: {"SPEAKER_00": "Jane Doe"}
        calls = []
        with mock.patch("transcriber.pipeline.export_hostility",
                        side_effect=lambda *a, **k: calls.append(a) or None), \
                mock.patch("transcriber.pipeline.hostility_path", return_value=self.dir / "call_hostility.xlsx"):
            self.export()
        self.assertEqual(len(calls), 1)
        self.assertIn("Activity Log", self.told[0][1])
        self.assertNotIn("Close it in Excel and export again", self.told[0][1])


class BackgroundExportTests(WindowBase):
    def test_files_are_written_off_the_window_thread_and_export_waits_its_turn(self):
        p = self.dir / "transcript.json"
        p.write_text(json.dumps(sample_transcript().to_dict(), ensure_ascii=False), encoding="utf-8")
        self.win.last_output = self.dir
        self.win.host_check.setChecked(False)
        self.win.ask_speakers = lambda tr, names, folder: {"SPEAKER_00": "Jane Doe"}
        go, threads = threading.Event(), []

        def slow(transcript, path, highlight="legal"):
            threads.append(threading.current_thread())
            go.wait(10)
            return Path(path)
        with mock.patch("transcriber.export_docx.export", slow):
            self.win.export_named()
            self.assertFalse(self.win.btn_export.isEnabled())
            self.assertIn("Writing", self.win.footer.text())
            self.win.export_named()
            self.assertEqual(self.told[-1][0], "Busy")
            go.set()
            self.win.export_worker.join(10)
            self.win.poll()
        self.assertIsNot(threads[0], threading.main_thread())
        self.assertEqual(len(threads), 1)
        self.assertTrue(self.win.btn_export.isEnabled())
        self.assertEqual(self.opened, [self.dir / "call_names.docx"])
        self.assertEqual(self.win.footer.text(), logic.footer_text(State.READY))


class CrashTraceTests(unittest.TestCase):
    def test_a_native_crash_leaves_a_trace(self):
        import faulthandler
        faulthandler.disable()
        import app as program
        self.assertTrue(program)
        self.assertTrue(faulthandler.is_enabled())


class WordDocumentTests(Temp):
    def test_properties_and_repeating_header_rows(self):
        out = export(sample_transcript(), self.dir / "c.docx")
        doc = Document(out)
        self.assertEqual(doc.core_properties.author, "Hebrew Voice Transcriber")
        self.assertIn("call.m4a", doc.core_properties.title)
        self.assertEqual(doc.core_properties.language, "he-IL")
        data_tables = [t for t in doc.tables if t.rows[0].cells[0].text == "#"]
        self.assertTrue(data_tables)
        for table in data_tables:
            self.assertTrue(table.rows[0]._tr.xpath("./w:trPr/w:tblHeader"))


if __name__ == "__main__":
    unittest.main()
