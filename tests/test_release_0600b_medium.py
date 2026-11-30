"""Second release test of 2026-11-30: the remaining Medium findings."""

import unittest
from unittest import mock

import test_release_0600b_window as base  # sets the offscreen platform and the theme  # noqa: E402
from openpyxl import load_workbook
from PySide6.QtWidgets import QLabel

from transcriber import export_docx
from transcriber.config import DIARIZATION_MODEL, Settings
from transcriber.control import RunControl
from transcriber.hostility import analyse, load_lexicon
from transcriber.hostility_xlsx import SHEET_HELP, write
from transcriber.model import Flag
from transcriber.ui import logic, theme
from transcriber.ui.logic import State
from test_release_0600b_documents import Temp, transcript
from test_ui_window import WindowBase

app = base.app
HEBREW_NAME = "שיחה_250101_093000.m4a"
TURBO = "ivrit-ai/whisper-large-v3-turbo-ct2"


class Alive:
    def is_alive(self):
        return True

    def join(self, timeout=None):
        pass


class SpeakerCountTests(unittest.TestCase):
    def test_a_voice_message_with_several_speakers_is_asked_about(self):
        """N-M4."""
        for number in (2, 4, None):
            text = " ".join(logic.start_warnings(Settings(num_speakers=number), 1))
            self.assertIn("one voice can be split", text, number)
        self.assertEqual(logic.start_warnings(Settings(mode="call", num_speakers=2), 1), [])

    def test_the_skipped_model_text_does_not_push_a_call_to_one_speaker(self):
        """N-M5."""
        self.assertIn("If only ONE person speaks", logic.NO_SPEAKER_MODEL)
        self.assertIn("2 or more", logic.NO_SPEAKER_MODEL)


class WindowTexts(WindowBase):
    def busy(self, state):
        self.win.worker, self.win.control = Alive(), RunControl()
        self.win.set_state(state)
        self.addCleanup(setattr, self.win, "worker", None)

    def test_start_writes_type_and_speakers_in_the_log(self):
        """N-M4."""
        rec = self.dir / "a.ogg"
        rec.write_bytes(b"x")
        self.win.src_edit.setText(str(rec))
        self.win.out_edit.setText(str(self.dir.parent / "elsewhere-out"))
        self.win.host_check.setChecked(False)
        with mock.patch("transcriber.modelstore.missing_models", return_value=[]), \
                mock.patch.object(base.window.jobs, "transcribe", lambda f, s, c, post: post(("end", State.FINISHED))):
            self.win.ask = lambda title, text: True
            self.win.start()
            self.win.worker.join(3)
        self.assertIn("Speakers in recording: 1", self.log_text())
        self.assertIn("Recording type:", self.log_text())

    def test_stop_says_what_is_lost(self):
        """N-M14."""
        self.busy(State.TRANSCRIBING)
        self.win.stop()
        self.assertIn("speaker separation", self.asked[-1][1])
        self.assertIn("hours", self.asked[-1][1])

    def test_quit_during_a_download_speaks_of_the_download(self):
        """N-M14."""
        self.busy(State.DOWNLOADING)
        self.win.close()
        self.assertIn("download", self.asked[-1][1].lower())
        self.assertNotIn("speaker separation", self.asked[-1][1])

    def test_low_disk_is_explained_and_no_is_logged(self):
        """N-M13."""
        self.win.ask_token = lambda saved=False: None
        with mock.patch("transcriber.modelstore.missing_models", return_value=[TURBO]), \
                mock.patch.object(logic, "free_gb", return_value=2.0):
            self.win.download_models()
        self.assertEqual(self.asked[-1][0], "Low disk space")
        self.assertIn("less than 1 GB", self.asked[-1][1])
        self.assertIn("Nothing was downloaded", self.log_text())

    def test_the_status_word_is_never_cut(self):
        """N-M10."""
        self.win.show()
        self.addCleanup(self.win.hide)
        for width in (1093, 1100, 1280):
            self.win.resize(width, 700)
            for state in State:
                self.win.set_state(state)
                app.processEvents()
                badge = self.win.badge
                self.assertGreaterEqual(badge.width(), badge.sizeHint().width(), (width, state))

    def test_after_a_run_the_result_buttons_are_in_view(self):
        """N-M11: 1366x768 at 100 % and 1920x1080 at 150 %."""
        self.win.show()
        self.addCleanup(self.win.hide)
        for size in ((1366, 690), (1280, 640)):
            self.win.resize(*size)
            self.win.centralWidget().verticalScrollBar().setValue(0)
            self.win.q.put(("end", State.FINISHED))
            for _ in range(3):
                self.win.poll()
                base.QTest.qWait(20)
            view = self.win.centralWidget().viewport()
            button = self.win.btn_export
            bottom = button.mapTo(view, button.rect().bottomLeft()).y()
            self.assertLessEqual(bottom, view.height(), size)

    def test_focused_dialog_text_is_visible(self):
        """N-M12."""
        self.assertIn("QDialog QLabel:focus", theme.stylesheet())


class DamageWordingTests(unittest.TestCase):
    """N-M6."""

    def test_hebrew_names_a_media_player(self):
        text = export_docx.COMPARE_LENGTH + export_docx.WARNING_HE["longer"]
        self.assertNotIn("לנגן", text)
        self.assertIn("תוכנת השמעה", export_docx.COMPARE_LENGTH)

    def test_a_second_track_gets_its_own_advice(self):
        from transcriber.pipeline import warning_advice
        self.assertIn("media player", warning_advice("short", "0:10"))
        self.assertIn("0:10", warning_advice("short", "0:10"))
        self.assertNotIn("0:10", warning_advice("streams", "0:10"))
        self.assertIn("other", warning_advice("streams", "0:10"))


class DocumentTests(Temp):
    def test_each_flag_number_has_its_own_brackets(self):
        """N-M8: "[1,2*]" showed the star beside flag 1."""
        flags = [Flag("low_confidence", "medium", 0.0, 0.1, "שלום", "r", 0, [0], speaker="SPEAKER_00", id=1),
                 Flag("homophone", "high", 0.0, 0.1, "שלום", "r", 0, [0], speaker="SPEAKER_00", id=2)]
        text = self.text(self.word(transcript(flags)))
        self.assertIn("[1][2*]", text)

    def test_a_hebrew_file_name_keeps_date_before_time_in_word(self):
        """N-M9."""
        doc = self.word(transcript(source_file=HEBREW_NAME))
        cell = doc.tables[0].rows[0].cells[1]
        self.assertEqual(cell.text, HEBREW_NAME)
        p = cell.paragraphs[0]
        self.assertFalse(base_rtl(p))
        marked = [(r.text, r._r.rPr.find(base_qn("w:rtl")) is not None) for r in p.runs]
        self.assertEqual(marked, [("שיחה", True), ("_250101_093000.m4a", False)])

    def test_a_hebrew_file_name_keeps_date_before_time_in_excel(self):
        """N-M9: a left-to-right cell of its own, with a mark after the Hebrew word."""
        tr, target = transcript(source_file=HEBREW_NAME), self.dir / "h.xlsx"
        write(target, tr, analyse(tr, load_lexicon()), {"lexicon_file": "x", "lexicon_sha256": "0" * 64})
        cells = [r[0] for r in load_workbook(target)[SHEET_HELP].iter_rows()]
        cell = next(c for c in cells if "250101" in str(c.value))
        self.assertEqual(cell.value, "שיחה‎_250101_093000.m4a")
        self.assertEqual(cell.alignment.readingOrder, 1)


from docx.oxml.ns import qn as base_qn  # noqa: E402
from test_release_0600b_documents import rtl as base_rtl  # noqa: E402

if __name__ == "__main__":
    unittest.main()
