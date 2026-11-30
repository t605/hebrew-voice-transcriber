"""The installed program reads audio with a bundled FFmpeg (LGPL build); from source PyAV does it.

Tests that need a real ffmpeg.exe run when the pinned build is in vendor\\ffmpeg (build_installer.ps1
puts it there) and are skipped otherwise."""

import atexit
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

import numpy as np

from transcriber import audio, pipeline

ROOT = Path(__file__).resolve().parent.parent


def tone(path: Path, rate=44100, channels=2, seconds=1.0):
    t = np.arange(int(rate * seconds)) / rate
    left = (0.4 * np.sin(2 * np.pi * 440 * t) * 32767).astype(np.int16)
    right = (0.2 * np.sin(2 * np.pi * 620 * t) * 32767).astype(np.int16)
    data = np.column_stack([left, right][:channels]).ravel()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())


class Temp(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)


class ChoiceTests(Temp):
    def test_the_installed_program_without_its_reader_says_install_again(self):
        with mock.patch.object(audio, "ffmpeg_exe", return_value=None), \
                mock.patch.object(sys, "frozen", True, create=True):
            with self.assertRaisesRegex(RuntimeError, "Install the program again"):
                audio.decode(self.dir / "x.ogg")

    def test_from_source_without_a_bundled_reader_pyav_is_used(self):
        tone(self.dir / "a.wav")
        with mock.patch.object(audio, "ffmpeg_exe", return_value=None):
            samples = audio.decode(self.dir / "a.wav")
        self.assertEqual((samples.dtype, len(samples)), (np.float32, 16000))

    def test_only_local_files_may_be_opened(self):
        command = audio.ffmpeg_command(Path("ffmpeg.exe"), self.dir / "call.m4a", 16000)
        before_input = command[:command.index("-i")]
        self.assertEqual(before_input[before_input.index("-protocol_whitelist") + 1], "file")
        self.assertIn("-nostdin", command)
        self.assertEqual(command[command.index("-i") + 1], str((self.dir / "call.m4a").resolve()))

    def test_the_run_log_names_the_audio_reader(self):
        self.assertIn("audio reader", pipeline._versions())


class StubTests(unittest.TestCase):
    def test_the_installed_program_loads_the_speech_library_without_pyav(self):
        code = ("import sys\n"
                "class Block:\n"
                "    def find_spec(self, name, path=None, target=None):\n"
                "        if name == 'av' or name.startswith('av.'): raise ImportError('no PyAV in the installed program')\n"
                "sys.meta_path.insert(0, Block())\n"
                "sys.frozen = True\n"
                "import transcriber, faster_whisper\n"
                "print('loaded', hasattr(sys.modules['av'], 'open'))\n")
        done = subprocess.run([sys.executable, "-W", "ignore", "-c", code], cwd=ROOT, capture_output=True, text=True,
                              timeout=300)
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "loaded False"), done.stderr[-2000:])


def real_ffmpeg() -> Path | None:
    sys.path.insert(0, str(ROOT / "installer"))
    try:
        import ffmpeg_bundle
    except ImportError:
        return None
    finally:
        sys.path.pop(0)
    if not (ffmpeg_bundle.VENDOR / ffmpeg_bundle.ARCHIVE).is_file():
        return None
    global _extracted
    if _extracted is None:  # a fresh copy for each test run: nothing left in %TEMP% is trusted
        folder = Path(tempfile.mkdtemp(prefix="hvt-test-ffmpeg-"))
        atexit.register(shutil.rmtree, folder, ignore_errors=True)
        ffmpeg_bundle.extract(ffmpeg_bundle.VENDOR / ffmpeg_bundle.ARCHIVE, folder)
        _extracted = folder / "ffmpeg.exe"
    return _extracted


_extracted: Path | None = None


class RealReader(Temp):
    """Base for tests that need the real ffmpeg.exe. build_installer.ps1 makes them compulsory."""

    @classmethod
    def setUpClass(cls):
        cls.exe = real_ffmpeg()
        if cls.exe is None:
            if os.environ.get("HVT_REQUIRE_FFMPEG"):
                raise RuntimeError("the pinned FFmpeg build is missing from vendor\\ffmpeg")
            raise unittest.SkipTest("the pinned FFmpeg build is not in vendor\\ffmpeg")

    def decode(self, path):
        with mock.patch.object(audio, "ffmpeg_exe", return_value=self.exe):
            return audio.decode(path)

    def pyav(self, path):
        with mock.patch.object(audio, "ffmpeg_exe", return_value=None):
            return audio.decode(path)

    def converted(self, name: str, *options: str) -> Path:
        tone(self.dir / "source.wav", rate=48000)
        subprocess.run([str(self.exe), "-v", "error", "-nostdin", "-i", str(self.dir / "source.wav"), *options,
                        str(self.dir / name)], check=True, capture_output=True)
        return self.dir / name


class RealReaderTests(RealReader):
    def test_same_samples_as_pyav_for_each_kind_of_recording(self):
        cases = {"voice.ogg": ("-c:a", "libopus"), "old.ogg": ("-c:a", "libvorbis"), "call.m4a": ("-c:a", "aac"),
                 "a.mp3": ("-c:a", "libmp3lame"), "a.flac": (), "a.wav": (), "a.aac": ("-c:a", "aac"),
                 "a.amr": ("-c:a", "libopencore_amrnb", "-ar", "8000", "-ac", "1"),
                 "a.3gp": ("-c:a", "aac")}
        for name, options in cases.items():
            with self.subTest(name):
                path = self.converted(name, *options)
                new, old = self.decode(path), self.pyav(path)
                self.assertGreater(len(new), 15000)
                np.testing.assert_array_equal(new, old)

    def test_a_hebrew_file_name_with_spaces(self):
        path = self.dir / "הקלטה של 'שיחה' 1.wav"
        tone(path)
        self.assertEqual(len(self.decode(path)), 16000)

    def test_a_file_that_is_not_audio_is_an_error_that_names_it(self):
        (self.dir / "broken.ogg").write_bytes(b"this is not audio" * 100)
        with self.assertRaisesRegex(RuntimeError, "broken.ogg"):
            self.decode(self.dir / "broken.ogg")

    def test_a_recording_without_any_sound_is_an_error(self):
        tone(self.dir / "empty.wav", seconds=0)
        with self.assertRaisesRegex(RuntimeError, "empty.wav"):
            self.decode(self.dir / "empty.wav")

    def test_a_list_that_points_to_the_network_is_not_followed(self):
        (self.dir / "list.ogg").write_text(
            "#EXTM3U\n#EXT-X-TARGETDURATION:5\n#EXTINF:5,\nhttp://192.0.2.1/a.ts\n#EXT-X-ENDLIST\n", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            self.decode(self.dir / "list.ogg")

    def test_the_original_is_not_changed(self):
        path = self.dir / "a.wav"
        tone(path)
        before = (path.read_bytes(), os.stat(path).st_mtime_ns)
        self.decode(path)
        self.assertEqual((path.read_bytes(), os.stat(path).st_mtime_ns), before)


if __name__ == "__main__":
    unittest.main()
