import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from transcriber import paths, selftest

ROOT = Path(__file__).resolve().parents[1]


class PathTests(unittest.TestCase):
    def test_source_layout(self):
        self.assertEqual(paths.app_dir(), ROOT)
        self.assertEqual(paths.resource_dir(), ROOT)

    def test_installed_program_keeps_user_files_next_to_the_exe(self):
        exe = str(Path("C:/Programs/HVT/HebrewVoiceTranscriber.exe"))
        with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(sys, "executable", exe):
            self.assertEqual(paths.app_dir(), Path("C:/Programs/HVT"))
            self.assertEqual(paths.resource_dir(), ROOT)   # bundled files stay beside the code


class SelfTestTests(unittest.TestCase):
    def test_passes_in_a_working_environment(self):
        # In its own process: it loads torch and the speaker library, whose background threads can crash the
        # test run when Python shuts down. os._exit ends that process right after the report is written.
        program = "import os, sys; from transcriber import selftest; os._exit(selftest.main([sys.argv[1]]))"
        with tempfile.TemporaryDirectory() as t:
            report = Path(t) / "report.json"
            code = subprocess.run([sys.executable, "-W", "ignore", "-c", program, str(report)], cwd=ROOT,
                                  capture_output=True, timeout=300).returncode
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(code, 0, data)
            self.assertTrue(data["ok"], data)
            self.assertEqual(set(data["checks"]), set(selftest.CHECKS))

    def test_a_failing_check_is_reported(self):
        def boom():
            raise ImportError("missing dll")
        checks = {"files": boom, "window": lambda: None}  # the real checks would load torch into this process
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(selftest.CHECKS, checks, clear=True):
            report = Path(t) / "report.json"
            self.assertEqual(selftest.main([str(report)]), 1)
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertFalse(data["ok"])
            self.assertIn("missing dll", data["checks"]["files"])

    def test_wrong_arguments(self):
        self.assertEqual(selftest.main([]), 2)


if __name__ == "__main__":
    unittest.main()
