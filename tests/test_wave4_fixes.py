"""Defects left after the fourth wave of the release test (2026-11-29)."""

import importlib.util
import json
import os
import threading
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from transcriber import util  # noqa: E402
from transcriber.hostility import analyse, load_lexicon  # noqa: E402
from transcriber.hostility_xlsx import write  # noqa: E402
from transcriber.pipeline import export_hostility  # noqa: E402
from transcriber.ui import jobs, theme  # noqa: E402

from test_release_fixes import LEX, Temp  # noqa: E402
from test_ui_window import WindowBase, sample_transcript  # noqa: E402

app = QApplication.instance() or QApplication([])
theme.apply(app)


class StartWaitsForExportTests(WindowBase):
    def test_start_is_refused_while_files_are_being_written(self):
        go = threading.Event()
        self.win.export_worker = threading.Thread(target=go.wait, args=(10,), daemon=True)
        self.win.export_worker.start()
        self.addCleanup(go.set)
        self.win.start()
        self.assertEqual(self.told[-1][0], "Busy")
        self.assertIsNone(self.win.worker)


class TemporaryNameTests(Temp):
    def test_two_writers_never_share_a_temporary_file(self):
        names = []

        def save(tmp):
            names.append(tmp.name)
            tmp.write_bytes(b"x")
        other = threading.Thread(target=util.atomic_save, args=(self.dir / "a.xlsx", save))
        util.atomic_save(self.dir / "a.xlsx", save)
        other.start()
        other.join()
        self.assertEqual(len(set(names)), 2, names)
        self.assertTrue(all(n.endswith(".tmp") for n in names))


class UnreadableNotesTests(Temp):
    def test_notes_that_cannot_be_read_are_reported(self):
        tr, lexicon = sample_transcript(), load_lexicon()
        target = self.dir / "call_hostility.xlsx"
        self.assertFalse(write(target, tr, analyse(tr, lexicon), LEX)["previous_unreadable"])
        target.write_bytes(b"damaged")
        lines = []
        result = export_hostility(tr, self.dir, None, lines.append)
        self.assertTrue(result["previous_unreadable"])
        self.assertIn("could not be read", " ".join(lines))

    def test_the_window_says_so_and_names_the_word_file_honestly(self):
        tr, messages = sample_transcript(), []
        (self.dir / "call_hostility.xlsx").write_bytes(b"damaged")
        jobs.export_files(tr, self.dir, "legal", True, messages.append)
        self.assertEqual(messages[-1][3][0], "Some notes were not copied")
        messages.clear()
        with mock.patch("transcriber.pipeline.export_hostility", side_effect=RuntimeError("boom")):
            jobs.export_files(tr, self.dir, "legal", True, messages.append)
        self.assertEqual(messages[-1][3][0], "Hostility file not written")
        self.assertIsNotNone(messages[-1][2])


class LicenceTextTests(Temp):
    def test_licence_files_inside_the_package_folder_are_copied_too(self):
        spec = importlib.util.spec_from_file_location(
            "notices", Path(__file__).resolve().parent.parent / "installer" / "notices.py")
        notices = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(notices)
        pkg = self.dir / "pkg"
        pkg.mkdir()
        for name in ("LICENSE", "ThirdPartyNotices.txt", "license.py"):
            (pkg / name).write_text("x", encoding="utf-8")
        dist = mock.Mock(files=[Path("pkg/LICENSE"), Path("pkg/ThirdPartyNotices.txt"), Path("pkg/license.py")])
        dist.locate_file = lambda item: self.dir / item
        self.assertEqual(notices.copy_licences(dist, self.dir / "out"), 2)
        self.assertEqual(notices.general_text("MIT License"), "MIT.txt")
        self.assertEqual(notices.general_text("Apache Software License"), "Apache-2.0.txt")
        self.assertIsNone(notices.general_text("something else"))
        for name in ("MIT.txt", "Apache-2.0.txt"):
            self.assertTrue((Path(notices.__file__).parent / "licenses" / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
