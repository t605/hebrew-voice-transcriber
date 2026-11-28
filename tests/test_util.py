import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from transcriber.util import (call_time_from_filename, fmt_ts, list_audio, normalize, safe_folder_name,
                              script_of, sha256_file)


class UtilTests(unittest.TestCase):
    def test_fmt_ts(self):
        self.assertEqual(fmt_ts(0), "00:00:00")
        self.assertEqual(fmt_ts(207.9), "00:03:27")  # truncates, never rounds up past the word
        self.assertEqual(fmt_ts(3725), "01:02:05")
        self.assertEqual(fmt_ts(-3), "00:00:00")

    def test_script_of(self):
        self.assertEqual(script_of("לא אכפת לי"), "he")
        self.assertEqual(script_of("Мы на эту тему"), "ru")
        self.assertEqual(script_of("WhatsApp"), "en")
        self.assertEqual(script_of("2.5 !"), "")
        self.assertEqual(script_of("אני אמרתי לך сказал"), "he")  # majority of letters wins

    def test_normalize(self):
        self.assertEqual(normalize(" לֹא,"), "לא")
        self.assertEqual(normalize("Ещё!"), "еще")
        self.assertEqual(normalize('ש"ח.'), 'ש"ח')
        self.assertEqual(normalize("..."), "")

    def test_sha256(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.bin"
            p.write_bytes(b"abc")
            self.assertEqual(sha256_file(p),
                             "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_call_time_from_samsung_name(self):
        self.assertEqual(call_time_from_filename("Call Jane X_260101_120000.m4a"),
                         datetime(2026, 1, 1, 12, 0, 0))
        self.assertIsNone(call_time_from_filename("recording.m4a"))
        self.assertIsNone(call_time_from_filename("Call_261399_999999.m4a"))  # invalid date

    def test_safe_folder_name(self):
        self.assertEqual(safe_folder_name('a:b/c?'), "a_b_c_")
        self.assertEqual(safe_folder_name("   "), "recording")
        self.assertEqual(safe_folder_name("Call Джейн ג'יין"), "Call Джейн ג'יין")

    def test_list_audio(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("b.m4a", "a.MP3", "notes.txt"):
                (Path(d) / n).write_bytes(b"")
            self.assertEqual([p.name for p in list_audio(d)], ["a.MP3", "b.m4a"])
            self.assertEqual(list_audio(Path(d) / "b.m4a"), [Path(d) / "b.m4a"])
            self.assertEqual(list_audio(Path(d) / "missing"), [])


if __name__ == "__main__":
    unittest.main()
