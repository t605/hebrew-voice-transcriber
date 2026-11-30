"""Defects found by the release test of 2026-11-30 (window and dialogs)."""

import json
import os
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))

from PySide6.QtCore import QEvent, QPoint, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QLabel, QPushButton  # noqa: E402

from transcriber.config import DIARIZATION_MODEL, Settings  # noqa: E402
from transcriber.control import RunControl  # noqa: E402
from transcriber.ui import dialogs, jobs, logic, theme, window  # noqa: E402
from transcriber.ui.logic import State  # noqa: E402

from test_ui_window import WindowBase, sample_transcript  # noqa: E402

app = QApplication.instance() or QApplication([])
theme.apply(app)


def discard(widget):
    """Destroy a test window now, not at some moment while Python is shutting down."""
    widget.close()
    widget.deleteLater()
    app.sendPostedEvents(None, QEvent.DeferredDelete)


class StartWarningTests(unittest.TestCase):
    """H4 and M6: a remembered name or the speaker count labelled text without a question."""

    def warnings(self, **kw):
        return " ".join(logic.start_warnings(Settings(**kw), 3))

    def test_nothing_to_confirm_by_default(self):
        self.assertEqual(logic.start_warnings(Settings(), 1), [])
        self.assertEqual(logic.start_warnings(Settings(mode="call", num_speakers=2, speaker_names=["Jane Doe"]), 1), [])

    def test_a_name_that_will_label_the_text_is_named(self):
        text = self.warnings(speaker_names=["Jane Doe"])
        self.assertIn("Jane Doe", text)
        self.assertIn("every line", text)
        self.assertIn("all 3 recordings", text)

    def test_names_that_will_not_be_used(self):
        self.assertIn("not used", self.warnings(speaker_names=["Jane Doe", "John Doe"]))

    def test_a_phone_call_with_one_speaker(self):
        self.assertIn("Phone call", self.warnings(mode="call"))


class StartAndStopTests(WindowBase):
    def recording(self):
        rec = self.dir / "rec"
        rec.mkdir(exist_ok=True)
        (rec / "a.ogg").write_bytes(b"x")
        self.win.src_edit.setText(str(rec / "a.ogg"))
        self.win.out_edit.setText(str(self.dir / "out"))
        self.win.host_check.setChecked(False)

    def start(self, answer):
        self.win.ask = lambda title, text: self.asked.append((title, text)) or answer

        def fake(files, settings, control, post):
            post(("end", State.FINISHED))
        with mock.patch("transcriber.modelstore.missing_models", return_value=[]), \
                mock.patch.object(window.jobs, "transcribe", fake):
            self.win.start()
            if self.win.worker:
                self.win.worker.join(3)

    def test_no_means_nothing_starts(self):
        self.recording()
        self.win.names_edit.setText("Jane Doe")
        self.start(False)
        self.assertIn("Jane Doe", self.asked[0][1])
        self.assertIsNone(self.win.worker)

    def test_yes_starts(self):
        self.recording()
        self.win.names_edit.setText("Jane Doe")
        self.start(True)
        self.assertIsNotNone(self.win.worker)

    def test_enter_pressed_twice_does_not_pause_the_run(self):
        """M62."""
        self.recording()
        self.win.show()
        self.addCleanup(self.win.hide)
        self.win.btn_start.setFocus()
        app.processEvents()
        self.start(True)
        self.assertIsNot(self.win.focusWidget(), self.win.btn_pause)

    def test_stop_asks_and_no_keeps_the_run(self):
        """M8."""
        class Alive:
            def is_alive(self):
                return True
        self.win.worker, self.win.control = Alive(), RunControl()
        self.win.set_state(State.TRANSCRIBING)
        self.win.stop()
        self.assertEqual(self.asked[-1][0], "Stop")
        self.assertIn("lost", self.asked[-1][1])
        self.assertFalse(self.win.control.stopped)
        self.win.ask = lambda title, text: True
        self.win.stop()
        self.assertTrue(self.win.control.stopped)
        self.win.worker = None

    def test_settings_are_saved_on_close_and_on_download(self):
        """M7."""
        saved = self.dir / "prefs" / "s.json"
        self.win.speakers_box.setCurrentText("3")
        with mock.patch("transcriber.modelstore.missing_models", return_value=[]):
            self.win.download_models()
        self.assertEqual(json.loads(saved.read_text(encoding="utf-8"))["speakers"], "3")
        self.win.speakers_box.setCurrentText("2")
        self.win.close()
        self.assertEqual(json.loads(saved.read_text(encoding="utf-8"))["speakers"], "2")


class TokenDialogTests(unittest.TestCase):
    """M9, M38, M40."""

    def dialog(self, saved=False):
        d = dialogs.TokenDialog(None, saved_login=saved)
        d.show()
        app.processEvents()
        self.addCleanup(discard, d)
        return d

    def button(self, d, text):
        return next(b for b in d.findChildren(QPushButton) if b.text() == text)

    def test_three_buttons_with_clear_names(self):
        d = self.dialog()
        self.assertEqual({b.text() for b in d.findChildren(QPushButton)},
                         {"Download", "Skip speaker model", "Cancel"})

    def test_download_needs_a_token_or_a_saved_login(self):
        d = self.dialog()
        self.button(d, "Download").click()
        self.assertTrue(d.isVisible())
        warning = next(l for l in d.findChildren(QLabel) if "Paste the token first" in l.text())
        self.assertTrue(warning.isVisible() and not warning.visibleRegion().isEmpty())
        d.entry.setText("hf_x")
        self.button(d, "Download").click()
        self.assertEqual((d.result(), d.choice()), (QDialog.Accepted, "hf_x"))
        d = self.dialog(saved=True)
        self.button(d, "Download").click()
        self.assertEqual((d.result(), d.choice()), (QDialog.Accepted, ""))

    def test_skip_and_cancel_differ(self):
        d = self.dialog()
        self.button(d, "Skip speaker model").click()
        self.assertEqual(d.choice(), dialogs.SKIP)
        d = self.dialog()
        self.button(d, "Cancel").click()
        self.assertIsNone(d.choice())

    def test_the_sharing_note_comes_before_the_steps(self):
        d = self.dialog()
        layout = d.body
        labels = [layout.itemAt(i).widget() for i in range(layout.count())]
        texts = [w.text() for w in labels if isinstance(w, QLabel)]
        note = next(i for i, t in enumerate(texts) if "e-mail address are shared" in t)
        steps = next(i for i, t in enumerate(texts) if "Create a free account" in t)
        self.assertLess(note, steps)
        self.assertIn("starts with 'Agree'", texts[steps])

    def test_warnings_can_be_reached_with_the_keyboard(self):
        """M60."""
        d = self.dialog()
        for l in d.findChildren(QLabel):
            if "e-mail address are shared" in l.text():
                self.assertTrue(l.focusPolicy() & Qt.TabFocus)

    def test_fits_a_small_screen(self):
        """M56."""
        d = self.dialog(saved=True)
        d.resize(560, 420)
        app.processEvents()
        buttons = d.findChild(QDialogButtonBox)
        self.assertLessEqual(buttons.geometry().bottom(), d.height())
        self.assertLessEqual(d.minimumSizeHint().height(), 420)


class DownloadChoiceTests(WindowBase):
    def download(self, answer, missing, saved=None, disk=None):
        seen = []
        self.win.ask_token = lambda saved=False: answer

        def fake(repos, token, log, post):
            seen.append((list(repos), token))
            post(("end", State.DOWNLOADED))
        with mock.patch("transcriber.modelstore.missing_models", return_value=list(missing)), \
                mock.patch("transcriber.modelstore.hf_token", return_value=saved), \
                mock.patch.object(window.jobs, "download_models", fake):
            self.win.download_models()
            if self.win.worker:
                self.win.worker.join(3)
        return seen

    def test_cancel_downloads_nothing(self):
        self.assertEqual(self.download(None, [DIARIZATION_MODEL, "a/model"]), [])
        self.assertIn("Nothing was downloaded", self.log_text())

    def test_skip_downloads_the_others(self):
        self.assertEqual(self.download(dialogs.SKIP, [DIARIZATION_MODEL, "a/model"]), [(["a/model"], None)])

    def test_the_log_says_how_large_and_the_bar_moves(self):
        """M37."""
        self.download(None, ["ivrit-ai/whisper-large-v3-turbo-ct2"])
        self.assertIn("GB", self.log_text())
        self.assertIn("does not show how much", self.log_text())
        self.assertEqual(self.win.progress.maximum(), 0)  # a moving bar while the size done is unknown
        self.win.poll()
        self.assertEqual(self.win.progress.maximum(), 100)

    def test_a_full_disk_asks_first(self):
        with mock.patch.object(logic, "free_gb", return_value=0.5):
            seen = self.download(None, ["ivrit-ai/whisper-large-v3-turbo-ct2"])
        self.assertEqual(seen, [])
        self.assertEqual(self.asked[-1][0], "Low disk space")

    def test_the_terms_window_can_be_followed(self):
        """M38, M39, M40."""
        self.win._offer_terms_page("pyannote/x")
        text = self.asked[-1][1]
        self.assertLess(text.index("e-mail address are shared"), text.index("Open the page now"))
        self.assertIn("starts with 'Agree'", text)
        self.assertNotIn("Agree and access repository", text)
        self.assertIn("Wait until", text)


class NamingDialogTests(unittest.TestCase):
    def dialog(self, names=("Jane Doe",)):
        d = dialogs.SpeakerDialog(None, sample_transcript(), list(names))
        d.show()
        app.processEvents()
        self.addCleanup(discard, d)
        return d

    def test_click_and_type_replaces_the_label(self):
        """M49."""
        d = self.dialog(())
        d.activateWindow()
        second = d.boxes["SPEAKER_01"]
        QTest.mouseClick(second.lineEdit(), Qt.LeftButton, pos=QPoint(20, 5))
        app.processEvents()
        QTest.keyClicks(second.lineEdit(), "Jane")
        self.assertEqual(second.currentText(), "Jane")

    def test_the_same_name_twice_is_asked(self):
        """M50."""
        d = self.dialog()
        d.boxes["SPEAKER_00"].setCurrentText("Jane Doe")
        d.boxes["SPEAKER_01"].setCurrentText("Jane Doe")
        asked = []
        d.confirm = lambda text: asked.append(text) or False
        d.accept()
        self.assertNotEqual(d.result(), QDialog.Accepted)
        self.assertIn("Jane Doe", asked[0])
        d.confirm = lambda text: True
        d.accept()
        self.assertEqual(d.result(), QDialog.Accepted)

    def test_page_keys_do_not_change_the_name(self):
        """M58."""
        d = self.dialog()
        box = d.boxes["SPEAKER_00"]
        before = box.currentText()
        for key in (Qt.Key_PageDown, Qt.Key_PageUp):
            app.sendEvent(box, QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier))
            self.assertEqual(box.currentText(), before, key)


class NameSourceTests(WindowBase):
    """H10: what the Word file says about where a name came from."""

    def export_with(self, mapping, source="settings"):
        tr = sample_transcript()
        tr.speaker_names = {"SPEAKER_00": "Jane Doe"}
        tr.meta["speaker_names_source"] = source
        path = self.dir / "transcript.json"
        path.write_text(json.dumps(tr.to_dict(), ensure_ascii=False), encoding="utf-8")
        self.win.choose_transcript = lambda: path
        self.win.ask_speakers = lambda tr, names, folder: mapping
        self.win.host_check.setChecked(False)
        self.export()
        return json.loads(path.read_text(encoding="utf-8"))["meta"].get("speaker_names_source")

    def test_a_changed_name_is_recorded_as_manual(self):
        self.assertEqual(self.export_with({"SPEAKER_00": "John Doe"}), "manual")

    def test_an_unchanged_name_keeps_its_source(self):
        self.assertEqual(self.export_with({"SPEAKER_00": "Jane Doe"}), "settings")


class CloseRecordTests(WindowBase):
    """N-H6: closing during a long step left the record at "running"."""

    def test_closing_marks_the_record_as_stopped(self):
        record = self.dir / "run_log.json"
        record.write_text('{"status": "running", "sha256": "x"}', encoding="utf-8")

        class Alive:
            def is_alive(self):
                return True

            def join(self, timeout=None):
                pass
        self.win.worker, self.win.control = Alive(), RunControl()
        self.win.control.record = record
        self.win.ask = lambda title, text: True
        self.win.close()
        data = json.loads(record.read_text(encoding="utf-8"))
        self.assertEqual((data["status"], data["sha256"]), ("stopped", "x"))
        self.win.worker = None


class OutputListTests(WindowBase):
    def test_the_newest_word_file_is_first_and_selected(self):
        """M51."""
        for i, name in enumerate(("diarization_2.json", "call.docx", "call_20261130_101010.docx",
                                  "call_hostility.xlsx", "run_log.json")):
            p = self.dir / name
            p.write_bytes(b"x")
            os.utime(p, (1_700_000_000 + i, 1_700_000_000 + i))
        self.win.show_files(self.dir)
        names = [self.win.files_view.topLevelItem(i).text(0) for i in range(5)]
        self.assertEqual(names, ["call_20261130_101010.docx", "call.docx", "call_hostility.xlsx",
                                 "diarization_2.json", "run_log.json"])
        self.assertEqual(self.win.files_view.currentItem().text(0), names[0])


class LookTests(WindowBase):
    def test_export_button_looks_disabled(self):
        """M57."""
        self.win.show()
        self.addCleanup(self.win.hide)
        app.processEvents()
        button = self.win.btn_export
        enabled = button.grab().toImage()
        button.setEnabled(False)
        app.processEvents()
        off = button.grab().toImage()
        changed = sum(enabled.pixel(x, y) != off.pixel(x, y)
                      for x in range(0, enabled.width(), 3) for y in range(0, enabled.height(), 3))
        total = len(range(0, enabled.width(), 3)) * len(range(0, enabled.height(), 3))
        self.assertGreater(changed, total / 2)

    def test_nothing_overlaps_at_common_scaled_sizes(self):
        """M55: 1366x768 at 125 % and 1100x700."""
        self.win.show()
        self.addCleanup(self.win.hide)
        for size in ((1100, 700), (1093, 614), (1176, 744), (1280, 640)):
            self.win.resize(*size)
            for _ in range(3):
                app.processEvents()
            w = self.win
            bottom_of_log = w.stack.mapTo(w.page, w.stack.rect().bottomLeft()).y()
            for item in (w.footer, w.btn_export, w.btn_open):
                self.assertGreater(item.mapTo(w.page, item.rect().topLeft()).y(), bottom_of_log, size)

    def test_small_screens_start_maximised(self):
        """M16."""
        self.assertTrue(window.needs_maximise(1280, 680))
        self.assertTrue(window.needs_maximise(960, 500))
        self.assertFalse(window.needs_maximise(1920, 1040))

    def test_names_on_screen_do_not_promise_more_than_was_checked(self):
        """M11, M12."""
        self.assertNotIn("evidence", logic.SUBTITLE.lower())
        self.assertEqual(list(logic.MODES)[:2], ["Voice message (faster)", "Phone call (two Hebrew models, slow)"])

    def test_the_activity_log_is_also_kept_in_a_file(self):
        """M54."""
        self.win.handle(("log", "ERROR in a.ogg: something בעברית"))
        text = (self.dir / "prefs" / "activity.log").read_text(encoding="utf-8")
        self.assertIn("something בעברית", text)

    def test_finished_footer_says_where_the_result_is(self):
        """M52."""
        self.assertIn("Output Files", logic.footer_text(State.FINISHED))


class JobMessageTests(unittest.TestCase):
    def run_job(self, process, files=("a.ogg", "b.ogg")):
        posted, log = [], []
        control = RunControl(on_log=log.append)
        jobs.transcribe([Path(f) for f in files], Settings(hostility=False), control, posted.append, process)
        return posted, "\n".join(log)

    def test_out_of_memory_is_explained(self):
        """M48."""
        def process(f, s, c):
            raise MemoryError()
        _, log = self.run_job(process, ("a.ogg",))
        self.assertIn("Not enough memory", log)

    def test_a_folder_run_ends_with_a_summary(self):
        """M53."""
        def process(f, s, c):
            if f.name == "b.ogg":
                raise ValueError("boom")
            return Path("out/a_1234")
        _, log = self.run_job(process)
        summary = log[log.index("Summary"):]
        self.assertIn("b.ogg", summary)
        self.assertIn("a_1234", summary)


if __name__ == "__main__":
    unittest.main()
