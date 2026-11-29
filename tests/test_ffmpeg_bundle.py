"""The build takes one pinned FFmpeg (LGPL) and refuses anything under the GPL."""

import hashlib
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "installer"))
import ffmpeg_bundle  # noqa: E402
import finish_folder  # noqa: E402
import notices  # noqa: E402

CLEAN = ("ffmpeg version n8.1.3-27-g8dca1586f4-20261031\nconfiguration: --enable-version3 --enable-shared "
         "--disable-libx264 --disable-libx265 --disable-libxvid --enable-libopus --enable-libmp3lame\n")


class Temp(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def archive(self, leave_out=()) -> Path:
        path = self.dir / "build.zip"
        with zipfile.ZipFile(path, "w") as z:
            for name in (*ffmpeg_bundle.FILES, "bin/ffplay.exe", "include/x.h"):
                inside = name if "/" in name else ("bin/" + name if name != "LICENSE.txt" else name)
                if name not in leave_out:
                    z.writestr(f"top/{inside}", name)
        return path


class BundleTests(Temp):
    def test_only_the_needed_files_are_taken(self):
        ffmpeg_bundle.extract(self.archive(), self.dir / "out")
        self.assertEqual(sorted(p.name for p in (self.dir / "out").iterdir()), sorted(ffmpeg_bundle.FILES))

    def test_a_missing_file_stops_the_build(self):
        with self.assertRaisesRegex(RuntimeError, "avcodec-62.dll"):
            ffmpeg_bundle.extract(self.archive(leave_out=("avcodec-62.dll",)), self.dir / "out")

    def test_a_file_with_another_checksum_is_refused_and_nothing_is_taken(self):
        path = self.archive()
        with mock.patch.object(ffmpeg_bundle, "VENDOR", self.dir), mock.patch.object(ffmpeg_bundle, "ARCHIVE", path.name):
            with self.assertRaisesRegex(RuntimeError, "checksum"):
                ffmpeg_bundle.prepare(self.dir / "out")
        self.assertFalse((self.dir / "out").exists())

    def test_it_is_downloaded_only_when_it_is_missing(self):
        content = self.archive().read_bytes()
        calls = []

        def fetch(url, target):
            calls.append(url)
            Path(target).write_bytes(content)

        with mock.patch.object(ffmpeg_bundle, "VENDOR", self.dir / "vendor"), \
                mock.patch.object(ffmpeg_bundle, "SHA256", hashlib.sha256(content).hexdigest()), \
                mock.patch("builtins.print"):
            ffmpeg_bundle.prepare(self.dir / "one", fetch=fetch)
            ffmpeg_bundle.prepare(self.dir / "two", fetch=fetch)
        self.assertEqual(calls, [ffmpeg_bundle.URL])
        self.assertTrue((self.dir / "two" / "ffmpeg.exe").is_file())


class NoGplTests(Temp):
    def test_a_clean_configuration_passes(self):
        self.assertEqual(finish_folder.ffmpeg_config_problems(CLEAN), [])

    def test_gpl_and_nonfree_parts_are_refused(self):
        for flag in ("--enable-gpl", "--enable-nonfree", "--enable-libx264", "--enable-libx265", "--enable-libxvid"):
            with self.subTest(flag):
                self.assertEqual(len(finish_folder.ffmpeg_config_problems(CLEAN + f"configuration: {flag} "
                                                                          "--enable-version3\n")), 1)

    def test_output_without_a_configuration_is_refused(self):
        self.assertTrue(finish_folder.ffmpeg_config_problems("nonsense"))

    def test_gpl_codec_files_in_the_folder_are_found(self):
        (self.dir / "_internal" / "av.libs").mkdir(parents=True)
        (self.dir / "_internal" / "av.libs" / "libx264-165-abc.dll").write_bytes(b"x")
        (self.dir / "_internal" / "libx265.dll").write_bytes(b"x")
        (self.dir / "_internal" / "fine.dll").write_bytes(b"x")
        found = finish_folder.gpl_files(self.dir)
        self.assertEqual(len(found), 3, found)  # the av.libs folder and the two codec files


class NoticeTests(unittest.TestCase):
    def test_the_notice_names_the_exact_build_its_sources_and_libraries(self):
        text = notices.ffmpeg_notice(CLEAN)
        for part in ("LGPL", ffmpeg_bundle.URL, ffmpeg_bundle.FFMPEG_SOURCE, "libopus", "libmp3lame",
                     "_internal\\ffmpeg"):
            self.assertIn(part, text)
        self.assertNotIn("libx264", text)  # a disabled library is not listed as built in
        self.assertNotIn("PyAV (\"av\") includes", notices.HEADER)

    def test_pyav_is_not_listed_as_a_component(self):
        self.assertIn("av", notices.NOT_SHIPPED)


if __name__ == "__main__":
    unittest.main()
