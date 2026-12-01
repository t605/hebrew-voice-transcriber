"""Defects found by the release test of 2026-11-30 (Setup build and licence notices)."""

import sys
import tempfile
import json
import os
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "installer"))
import finish_folder  # noqa: E402
import notices  # noqa: E402
import ffmpeg_bundle  # noqa: E402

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


class IntelLicenceTests(unittest.TestCase):
    """H6: the Intel runtime and maths library are redistributed only with Intel's copyright and terms."""

    def test_the_licence_text_ships_and_the_notice_points_at_it(self):
        text = (ROOT / "installer" / "licenses" / "Intel-Simplified-Software-License.txt").read_text(encoding="utf-8")
        self.assertIn("Intel Simplified Software License (Version October 2022)", text)
        self.assertIn("Redistributions must reproduce", text)
        self.assertIn("SPECIFICALLY EXCLUDED AND WILL NOT APPLY", " ".join(text.split()))  # the last sentence
        head = notices.header()
        self.assertIn("Intel-Simplified-Software-License.txt", head)
        self.assertIn("Copyright (C) 1997-2025, Intel Corporation", head)


class IntelOpenMPTests(unittest.TestCase):
    """N-M18: the OpenMP runtime comes under another Intel agreement than the maths library."""

    def test_its_own_agreement_and_third_party_list_ship(self):
        folder = ROOT / "installer" / "licenses"
        agreement = (folder / "Intel-EULA-for-Developer-Tools.txt").read_text(encoding="utf-8")
        self.assertIn("Intel End User License Agreement for Developer Tools (Version August 2024)", agreement)
        listing = (folder / "Intel-OpenMP-third-party-programs.txt").read_text(encoding="utf-8", errors="replace")
        self.assertIn("OpenMP Runtime library", listing)
        head = " ".join(notices.header().split())
        for words in ("Intel-EULA-for-Developer-Tools.txt", "Intel-OpenMP-third-party-programs.txt",
                      "may not be reverse engineered"):
            self.assertIn(words, head)


class FfmpegLibraryLicenceTests(Temp):
    """P1: the libraries compiled into FFmpeg were only listed by name, without their licence texts."""

    FOLDER = ROOT / "vendor" / "ffmpeg" / "licences"  # not in git: third-party files, made by ffmpeg_sources.py

    def needs_texts(self):
        if not self.FOLDER.is_dir():
            if os.environ.get("HVT_REQUIRE_FFMPEG"):  # set by the build
                self.fail("run installer\\ffmpeg_sources.py: the licence texts are missing")
            self.skipTest("the FFmpeg licence texts were not collected on this PC")

    def manifest(self):
        return json.loads((ROOT / "installer" / "ffmpeg_libraries.json").read_text(encoding="utf-8"))

    def test_the_list_belongs_to_the_pinned_build_and_every_text_is_there(self):
        self.needs_texts()
        data = self.manifest()
        self.assertIn(data["build"], ffmpeg_bundle.URL)
        for library in data["libraries"]:
            self.assertTrue(library["licences"], library["name"])
            for name in library["licences"]:
                self.assertTrue((self.FOLDER / library["name"] / name).stat().st_size, name)
        self.assertTrue((self.FOLDER / "rust-packages.txt").stat().st_size > 10000)
        self.assertNotIn("fftw3", [x["name"] for x in data["libraries"]])  # GPL only, not linked in this variant

    def test_every_library_switched_on_has_a_licence_folder(self):
        self.needs_texts()
        flags = " ".join(f"--enable-{name}" for name in notices.FLAG_FOLDERS)
        self.assertEqual(notices.missing_library_licences(f"configuration: {flags}", self.FOLDER), [])
        self.assertEqual(notices.missing_library_licences("configuration: --enable-libnew", self.FOLDER), ["libnew"])

    def test_the_notice_points_at_the_texts_and_the_sources(self):
        text = notices.ffmpeg_notice("ffmpeg version x\nconfiguration: --enable-libopus\n")
        self.assertIn("licenses\ffmpeg", text)
        self.assertIn(self.manifest()["source_archive"], text)
        self.assertNotIn("not repeated", " ".join(text.split()))

    def test_the_texts_are_copied_next_to_the_program(self):
        self.needs_texts()
        notices.copy_ffmpeg_licences(self.dir)
        self.assertTrue((self.dir / "ffmpeg" / "lame").is_dir())


class MissingCopyrightTests(Temp):
    """N-H8: a package that ships no licence file got the general MIT text with an empty copyright line."""

    def test_the_authors_own_text_is_supplied_for_packages_that_ship_none(self):
        for name, owner in (("ctranslate2", "SYSTRAN"), ("primePy", "Indrajit Jana")):
            target = self.dir / name
            self.assertEqual(notices.supplied_licence(name, target), 1, name)
            self.assertIn(owner, next(target.iterdir()).read_text(encoding="utf-8"))
        self.assertEqual(notices.supplied_licence("no-such-package", self.dir / "x"), 0)

    def test_a_package_without_any_copyright_text_stops_the_build(self):
        self.assertTrue(notices.needs_own_text("MIT"))
        self.assertTrue(notices.needs_own_text("MIT License"))
        self.assertTrue(notices.needs_own_text("BSD-3-Clause"))
        self.assertFalse(notices.needs_own_text("Apache-2.0"))


class BuildScriptTests(unittest.TestCase):
    def test_the_reader_is_prepared_and_required_before_the_tests(self):
        """M28."""
        script = (ROOT / "build_installer.ps1").read_text(encoding="ascii")
        tests = script.index("unittest discover")
        self.assertLess(script.index("ffmpeg_bundle.py"), tests)
        self.assertLess(script.index("HVT_REQUIRE_FFMPEG"), tests)


if __name__ == "__main__":
    unittest.main()
