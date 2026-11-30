"""The Qt window with the "offscreen" platform: no real window appears."""

import atexit
import gc
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# without real fonts the offscreen platform measures text about twice as wide as on screen
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))

from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from transcriber.model import Transcript, Turn, Word  # noqa: E402
from transcriber.ui import dialogs, theme, window  # noqa: E402
from transcriber.ui.logic import State, availability  # noqa: E402

app = QApplication.instance() or QApplication([])
theme.apply(app)


def _close_qt():
    """Windows left over from tests must be destroyed before Python ends: in a random order at exit they
    crash the process after all tests have reported, which would stop build_installer.ps1."""
    for widget in app.topLevelWidgets():
        widget.close()
        widget.deleteLater()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()
    gc.collect()
    app.shutdown()


atexit.register(_close_qt)

INPUTS = ("src_edit", "out_edit", "gloss_edit", "names_edit", "mode_box", "speakers_box", "highlight_box",
          "host_check", "btn_file", "btn_folder", "btn_out", "btn_gloss")


def sample_transcript(source="call.m4a"):
    def turn(i, spk, text):
        words = [Word(text=" " + w, start=i + n * .1, end=i + n * .1 + .05, prob=.9, speaker=spk)
                 for n, w in enumerate(text.split())]
        return Turn(speaker=spk, start=float(i), end=i + 1.0, words=words)
    return Transcript(meta={"source_file": source, "sha256": "ab" * 32, "duration_s": 3.0},
                      turns=[turn(0, "SPEAKER_00", "שלום מה שלומך היום"), turn(1, "SPEAKER_01", "<b>טוב</b> מאוד תודה")],
                      flags=[], speaker_names={})


class ThemeTests(unittest.TestCase):
    def test_palette_contrast(self):
        for fg, bg, minimum in theme.CONTRAST_PAIRS:
            self.assertGreaterEqual(theme.contrast(fg, bg), minimum, f"{fg} on {bg}")

    def test_contrast_formula(self):
        self.assertAlmostEqual(theme.contrast("#FFFFFF", "#000000"), 21.0, places=1)

    def test_icons_render(self):
        for name in theme.ICONS:
            self.assertFalse(theme.icon(name, "#FFFFFF").isNull(), name)


class WindowBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.win = self.make()

    def make(self):
        win = window.MainWindow(prefs_path=self.dir / "prefs" / "s.json", old_prefs=self.dir / "none.json")
        self.told, self.opened, self.asked = [], [], []
        win.tell = lambda title, text: self.told.append((title, text))
        win.open_path = lambda p: self.opened.append(Path(p))
        win.ask = lambda title, text: self.asked.append((title, text)) or False
        return win

    def tearDown(self):
        self.doCleanups()  # a test's own clean-up needs the window to exist
        self.win.timer.stop()
        self.win.deleteLater()
        app.sendPostedEvents(None, QEvent.DeferredDelete)  # nothing is left to be destroyed at exit
        app.processEvents()
        self.tmp.cleanup()

    def export(self):
        """Press Export and wait for the files, which are written in the background."""
        self.win.export_named()
        if self.win.export_worker:
            self.win.export_worker.join(20)
        self.win.poll()

    def log_text(self):
        return self.win.log_view.toPlainText()


class StateTests(WindowBase):
    def test_every_state_sets_the_controls(self):
        for state in State:
            self.win.set_state(state)
            a = availability(state)
            w = self.win
            self.assertEqual((w.btn_start.isEnabled(), w.btn_pause.isEnabled(), w.btn_stop.isEnabled(),
                              w.btn_download.isEnabled()), (a.start, a.pause, a.stop, a.download), state)
            for name in INPUTS:
                self.assertEqual(getattr(w, name).isEnabled(), a.inputs, f"{name} in {state}")
            self.assertTrue(w.btn_export.isEnabled())
            self.assertTrue(w.btn_help.isEnabled())

    def test_open_folder_follows_availability(self):
        self.win.out_edit.setText(str(self.dir / "missing"))
        self.assertFalse(self.win.btn_open.isEnabled())
        self.win.out_edit.setText(str(self.dir))
        self.assertTrue(self.win.btn_open.isEnabled())

    def test_defaults(self):
        w = self.win
        self.assertEqual(w.mode_box.currentText(), "Voice message (faster)")
        self.assertEqual(w.speakers_box.currentText(), "1")
        self.assertEqual(w.highlight_box.currentText(), "Legal review (all risks)")
        self.assertEqual(w.names_edit.text(), "")
        self.assertEqual(w.names_edit.placeholderText(), "Comma-separated names")
        self.assertTrue(w.host_check.isChecked())
        self.assertEqual(w.badge.text(), "Ready")

    def test_saved_preferences_are_shown(self):
        self.win.mode_box.setCurrentText("Phone call (two Hebrew models, slow)")
        self.win.host_check.setChecked(False)
        self.win.save_prefs()
        other = self.make()
        self.assertEqual(other.mode_box.currentText(), "Phone call (two Hebrew models, slow)")
        self.assertFalse(other.host_check.isChecked())
        other.timer.stop()


class MessageTests(WindowBase):
    def test_progress_and_file(self):
        self.win.set_state(State.TRANSCRIBING)
        self.win.handle(("file", 2, 3, "b.ogg"))
        self.win.handle(("progress", .14, "hebrew: 31/74s"))
        self.assertEqual(self.win.progress.value(), 14)
        self.assertEqual(self.win.progress_label.text(), "File 2 of 3  ·  hebrew: 31/74s  ·  14%")

    def test_log_is_plain_text(self):
        self.win.handle(("log", "<b>x</b> שלום"))
        self.assertIn("<b>x</b> שלום", self.log_text())

    def test_output_lists_the_files(self):
        (self.dir / "a.docx").write_bytes(b"x")
        self.win.handle(("output", self.dir))
        self.assertEqual(self.win.files_view.topLevelItemCount(), 1)
        item = self.win.files_view.topLevelItem(0)
        self.assertEqual(item.text(0), "a.docx")
        self.win.files_view.itemActivated.emit(item, 0)
        self.assertEqual(self.opened, [self.dir / "a.docx"])
        self.win.open_output()
        self.assertEqual(self.opened[-1], self.dir)

    def test_empty_output_list_explains_itself(self):
        self.assertEqual(self.win.files_view.topLevelItemCount(), 1)
        self.win.files_view.itemActivated.emit(self.win.files_view.topLevelItem(0), 0)
        self.assertEqual(self.opened, [])

    def test_end_leaves_the_busy_state(self):
        self.win.set_state(State.TRANSCRIBING)
        self.win.handle(("end", State.FINISHED_ERRORS))
        self.assertEqual(self.win.badge.text(), "Finished with errors")
        self.assertTrue(self.win.btn_start.isEnabled())

    def test_progress_line_after_the_job(self):
        for state, expected, value in ((State.FINISHED, "Done: 3 of 3 recordings", 100),
                                       (State.FINISHED_ERRORS, "Ended with errors: see the Activity Log", 14),
                                       (State.STOPPED, "Stopped at recording 3 of 3", 14)):
            self.win.set_state(State.TRANSCRIBING)
            self.win.handle(("file", 3, 3, "c.ogg"))
            self.win.handle(("progress", .14, "hebrew"))
            self.win.handle(("end", state))
            self.assertEqual((self.win.progress_label.text(), self.win.progress.value()), (expected, value))

    def test_dead_worker_without_end_message(self):
        class Dead:
            def is_alive(self):
                return False
        self.win.worker = Dead()
        self.win.set_state(State.TRANSCRIBING)
        self.win.poll()
        self.assertEqual(self.win.badge.text(), "Finished with errors")


class ActionTests(WindowBase):
    def test_start_without_recordings(self):
        for text in ("", "   ", str(self.dir / "missing.ogg"), str(self.dir)):
            self.win.src_edit.setText(text)
            self.win.start()
        self.assertEqual([t for t, _ in self.told], ["No recordings"] * 4)
        self.assertIsNone(self.win.worker)

    def audio(self):
        rec = self.dir / "rec"
        rec.mkdir()
        (rec / "a.ogg").write_bytes(b"x")
        self.win.out_edit.setText(str(self.dir / "out"))
        return rec / "a.ogg"

    def test_start_with_missing_models(self):
        self.win.src_edit.setText(f'"{self.audio()}"')   # as pasted by "Copy as path"
        with mock.patch("transcriber.modelstore.missing_models", return_value=["a/model"]):
            self.win.start()
        self.assertEqual(self.told[0][0], "Models missing")
        self.assertIn("a/model", self.told[0][1])
        self.assertIsNone(self.win.worker)

    def test_output_inside_recordings_asks_first(self):
        f = self.audio()
        self.win.src_edit.setText(str(f))
        self.win.out_edit.setText(str(f.parent))
        self.win.start()
        self.assertEqual(self.asked[0][0], "Output folder")
        self.assertIsNone(self.win.worker)

    def test_start_runs_the_job_and_finishes(self):
        self.win.src_edit.setText(str(self.audio()))
        seen = []

        def fake(files, settings, control, post):
            seen.append((files, settings.mode))
            post(("end", State.FINISHED))

        with mock.patch("transcriber.modelstore.missing_models", return_value=[]), \
                mock.patch.object(window.jobs, "transcribe", fake):
            self.win.start()
            self.assertEqual(self.win.badge.text(), "Transcribing")
            self.win.worker.join(3)
            self.win.poll()
        self.assertEqual(seen[0][1], "two-pass")
        self.assertEqual(self.win.badge.text(), "Finished")
        self.assertTrue((self.dir / "prefs" / "s.json").is_file())

    def test_pause_resume_stop(self):
        class Alive:
            def is_alive(self):
                return True
        self.win.worker, self.win.control = Alive(), window.RunControl()
        self.win.set_state(State.TRANSCRIBING)
        self.win.toggle_pause()
        self.assertTrue(self.win.control.paused)
        self.assertEqual(self.win.badge.text(), "Paused")
        self.win.toggle_pause()
        self.assertFalse(self.win.control.paused)
        self.assertEqual(self.win.badge.text(), "Transcribing")
        self.win.ask = lambda title, text: True  # "Stop the transcription?"
        self.win.stop()
        self.assertTrue(self.win.control.stopped)
        self.assertEqual(self.win.badge.text(), "Stopping")

    def test_buttons_are_wired(self):
        calls = []
        with mock.patch.multiple(window.MainWindow, start=lambda s: calls.append("start"),
                                 stop=lambda s: calls.append("stop"),
                                 toggle_pause=lambda s: calls.append("pause"),
                                 download_models=lambda s: calls.append("download"),
                                 export_named=lambda s: calls.append("export"),
                                 open_output=lambda s: calls.append("open"),
                                 open_help=lambda s: calls.append("help")):
            w = self.make()
            w.set_state(State.TRANSCRIBING)
            w.btn_pause.click(); w.btn_stop.click()
            w.set_state(State.READY)
            w.out_edit.setText(str(self.dir))
            for b in (w.btn_start, w.btn_download, w.btn_export, w.btn_open, w.btn_help):
                b.click()
            w.timer.stop()
        self.assertEqual(calls, ["pause", "stop", "start", "download", "export", "open", "help"])

    def test_download_when_all_installed(self):
        with mock.patch("transcriber.modelstore.missing_models", return_value=[]):
            self.win.download_models()
        self.assertEqual(self.told, [("Models", "All required models are already installed.")])

    def test_download_without_token_skips_speaker_model(self):
        self.win.ask_token = lambda saved=False: dialogs.SKIP
        with mock.patch("transcriber.modelstore.missing_models",
                        return_value=[window.DIARIZATION_MODEL]), \
                mock.patch("transcriber.modelstore.hf_token", return_value=None):
            self.win.download_models()
        self.assertIn("skipped (no token)", self.log_text())
        self.assertEqual(self.win.badge.text(), "Ready")

    def test_help_opens_the_readme(self):
        self.win.open_help()
        self.assertEqual(self.opened[0].name, "README.txt")

    def test_close_while_busy_asks(self):
        class Alive:
            def is_alive(self):
                return True
        self.win.worker, self.win.control = Alive(), window.RunControl()
        self.assertFalse(self.win.close())          # the answer is "no"
        self.assertFalse(self.win.control.stopped)
        self.win.worker = None


class ExportTests(WindowBase):
    def write(self, text):
        p = self.dir / "transcript.json"
        p.write_text(text, encoding="utf-8")
        self.win.choose_transcript = lambda: p

    def test_unreadable_transcript(self):
        for text in ("not json", "{}", "[1]"):
            self.write(text)
            self.export()
        self.assertEqual([t for t, _ in self.told], ["Cannot read the transcript"] * 3)

    def test_export_with_names(self):
        self.write(json.dumps(sample_transcript().to_dict(), ensure_ascii=False))
        self.win.ask_speakers = lambda tr, names, folder: {"SPEAKER_00": names[0]}
        self.win.names_edit.setText("Jane Doe")
        self.win.host_check.setChecked(False)
        self.export()
        out = self.dir / "call_names.docx"
        self.assertTrue(out.is_file(), self.told)
        self.assertEqual(self.opened, [out])
        saved = json.loads((self.dir / "transcript.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["speaker_names"], {"SPEAKER_00": "Jane Doe"})
        self.assertIn("call_names.docx", [self.win.files_view.topLevelItem(i).text(0)
                                          for i in range(self.win.files_view.topLevelItemCount())])

    def test_cancelled_naming_changes_nothing(self):
        self.write(json.dumps(sample_transcript().to_dict(), ensure_ascii=False))
        before = (self.dir / "transcript.json").read_bytes()
        self.win.ask_speakers = lambda tr, names, folder: None
        self.export()
        self.assertEqual((self.dir / "transcript.json").read_bytes(), before)

    def test_export_failure_is_told(self):
        self.write(json.dumps(sample_transcript().to_dict(), ensure_ascii=False))
        self.win.ask_speakers = lambda tr, names, folder: {}
        with mock.patch("transcriber.export_docx.export", side_effect=PermissionError("locked")):
            self.export()
        self.assertEqual(self.told[0][0], "Export failed")


class DialogTests(unittest.TestCase):
    def test_speaker_dialog_mapping_and_plain_text(self):
        d = dialogs.SpeakerDialog(None, sample_transcript(), ["Jane Doe", "John Doe"])
        d.boxes["SPEAKER_00"].setCurrentText("John Doe")
        self.assertEqual(d.mapping(), {"SPEAKER_00": "John Doe"})   # untouched speaker keeps neutral label
        labels = d.findChildren(QLabel)
        self.assertTrue(all(l.textFormat() == Qt.PlainText for l in labels))
        self.assertTrue(any("<b>טוב</b>" in l.text() for l in labels))

    def test_token_dialog_hides_the_token(self):
        d = dialogs.TokenDialog(None)
        self.assertEqual(d.entry.echoMode(), d.entry.EchoMode.Password)
        d.entry.setText("  hf_x  ")
        self.assertEqual(d.value(), "hf_x")
        d.entry.setText("   ")
        self.assertIsNone(d.value())


class LayoutTests(WindowBase):
    def test_default_size_needs_no_scrolling(self):
        self.win.show()
        self.win.resize(1280, 778); app.processEvents()
        self.assertEqual(self.win.centralWidget().verticalScrollBar().maximum(), 0)
        bottom = self.win.btn_export.mapTo(self.win, self.win.btn_export.rect().bottomLeft()).y()
        self.assertLess(bottom, 778)
        self.win.hide()

    def test_long_path_does_not_widen_the_window(self):
        before = self.win.page.minimumSizeHint().width()
        self.win.src_edit.setText("D:\\" + "תיקייה ארוכה מאוד\\" * 30)
        app.processEvents()
        self.assertEqual(self.win.page.minimumSizeHint().width(), before)
        self.assertEqual(self.win.src_edit.toolTip(), self.win.src_edit.text())

    def test_cards_stack_when_narrow(self):
        self.win.show()
        self.win.resize(1280, 780); app.processEvents()
        self.assertFalse(self.win.page.stacked)
        self.win.resize(980, 780); app.processEvents()
        self.assertTrue(self.win.page.stacked)
        self.win.hide()

    def test_nothing_is_wider_than_the_minimum_window(self):
        self.win.show()
        self.win.resize(960, 560); app.processEvents()
        self.assertLessEqual(self.win.page.minimumSizeHint().width(), 960)
        self.win.hide()

    def test_tab_order_follows_the_screen(self):
        self.win.out_edit.setText(str(self.dir))
        self.win.show(); app.processEvents()
        order, w = [], self.win.btn_help
        for _ in range(200):
            if w.isEnabled() and w.focusPolicy() & Qt.TabFocus:
                order.append(w)
            w = w.nextInFocusChain()
            if w is self.win.btn_help:
                break
        expected = [getattr(self.win, n) for n in (
            "btn_help", "src_edit", "btn_file", "btn_folder", "out_edit", "btn_out", "gloss_edit", "btn_gloss",
            "mode_box", "speakers_box", "names_edit", "highlight_box", "host_check", "btn_start",
            "btn_download", "log_view", "btn_export", "btn_open")]
        self.assertEqual([x for x in order if x in expected], expected)
        self.win.hide()


if __name__ == "__main__":
    unittest.main()
