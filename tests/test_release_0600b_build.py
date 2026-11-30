"""Defects found by the release test of 2026-11-30 (Setup build and licence notices)."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "installer"))
import finish_folder  # noqa: E402
import notices  # noqa: E402

sys.path.pop(0)


class Temp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)


class GplGuardTests(Temp):
    """M29: every file of the audio reader is looked at, not only what ffmpeg.exe says about itself."""

    def folder(self, **files):
        reader = self.dir / "_internal" / "ffmpeg"
        reader.mkdir(parents=True)
        for name, content in files.items():
            (reader / name.replace("_", ".")).write_bytes(content)
        return self.dir

    def test_a_library_built_with_gpl_parts_is_refused(self):
        app = self.folder(avcodec_dll=b"\0--enable-shared --enable-gpl --enable-libopus\0")
        self.assertIn("avcodec.dll", " ".join(finish_folder.gpl_builds(app)))

    def test_a_clean_build_passes(self):
        app = self.folder(avcodec_dll=b"\0--enable-version3 --disable-libx264 --enable-gplv9-not-a-flag\0",
                          LICENSE_txt=b"--enable-gpl is mentioned in a text")
        self.assertEqual(finish_folder.gpl_builds(app), [])


class Fake:
    def __init__(self, root: Path, files: list[str]):
        self.root, self.files = root, [Path(f) for f in files]
        for f in files:
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            (root / f).write_text(f, encoding="utf-8")

    def locate_file(self, item):
        return self.root / item


class LicenceFileTests(Temp):
    """M31, M33."""

    def copied(self, files):
        target = self.dir / "out"
        notices.copy_licences(Fake(self.dir / "pkg", files), target)
        return sorted(p.name.split("-", 1)[1] for p in target.glob("*"))

    def test_every_licence_file_is_copied(self):
        found = self.copied(["pkg-1.dist-info/LICENSE.WeSpeaker", "pkg-1.dist-info/licenses/third/dragon4.txt",
                             "pkg/COPYING", "pkg/license.py", "pkg/METADATA"])
        self.assertEqual(found, ["COPYING", "LICENSE.WeSpeaker", "dragon4.txt"])

    def test_the_commercial_qt_text_is_left_out(self):
        self.assertEqual(self.copied(["x.dist-info/licenses/LicenseRef-Qt-Commercial.txt"]), [])

    def test_lgpl_packages_point_at_the_lgpl_text(self):
        self.assertEqual(notices.general_text("LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only"), "LGPL-3.0.txt")


class NoticeTextTests(unittest.TestCase):
    def test_the_whole_ffmpeg_configuration_is_listed(self):
        text = notices.ffmpeg_notice("ffmpeg version x\nconfiguration: --enable-iconv --enable-zlib --enable-libopus\n")
        self.assertIn("--enable-iconv --enable-zlib", text)
        self.assertIn("releases", text)

    def test_qt_intel_and_the_models_are_named(self):
        text = notices.header()
        for part in ("Shiboken", "licenses-used-in-qt", "Math Kernel Library", "CTranslate2",
                     "ivrit-ai/whisper-large-v3-turbo-ct2", "ivrit-ai/whisper-large-v3-ct2",
                     "Systran/faster-whisper-large-v3", "speaker-diarization-community-1", "CC-BY-4.0"):
            self.assertIn(part, text)


class BuildScriptTests(unittest.TestCase):
    def test_the_reader_is_prepared_and_required_before_the_tests(self):
        """M28."""
        script = (ROOT / "build_installer.ps1").read_text(encoding="ascii")
        tests = script.index("unittest discover")
        self.assertLess(script.index("ffmpeg_bundle.py"), tests)
        self.assertLess(script.index("HVT_REQUIRE_FFMPEG"), tests)


if __name__ == "__main__":
    unittest.main()
