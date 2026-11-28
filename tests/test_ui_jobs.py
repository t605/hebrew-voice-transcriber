import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from transcriber.control import Cancelled, RunControl
from transcriber.ui import jobs
from transcriber.ui.logic import State

FILES = [Path("a.ogg"), Path("b.ogg"), Path("c.ogg")]


class Base(unittest.TestCase):
    def setUp(self):
        self.messages = []
        self.control = RunControl(on_log=lambda m: self.messages.append(("log", m)))
        patcher = mock.patch.object(jobs, "keep_awake")
        self.awake = patcher.start()
        self.addCleanup(patcher.stop)

    def kinds(self, kind):
        return [m[1:] for m in self.messages if m[0] == kind]

    def logs(self):
        return "\n".join(m[0] for m in self.kinds("log"))

    def run_job(self, process, files=FILES):
        jobs.transcribe(files, None, self.control, self.messages.append, process=process)


class TranscribeTests(Base):
    def test_success(self):
        self.run_job(lambda f, s, c: Path("out") / f.stem)
        self.assertEqual(self.kinds("file"), [(1, 3, "a.ogg"), (2, 3, "b.ogg"), (3, 3, "c.ogg")])
        self.assertEqual(self.kinds("output"), [(Path("out/a"),), (Path("out/b"),), (Path("out/c"),)])
        self.assertEqual(self.kinds("end"), [(State.FINISHED,)])
        self.assertEqual([c.args[0] for c in self.awake.call_args_list], [True, False])

    def test_one_failed_file_does_not_stop_the_others(self):
        def process(f, s, c):
            if f.stem == "b":
                raise ValueError("broken audio")
            return Path(f.stem)
        self.run_job(process)
        self.assertEqual(len(self.kinds("output")), 2)
        self.assertEqual(self.kinds("end"), [(State.FINISHED_ERRORS,)])
        self.assertIn("ERROR in b.ogg: broken audio", self.logs())

    def test_cancel_ends_as_stopped(self):
        def process(f, s, c):
            raise Cancelled()
        self.run_job(process)
        self.assertEqual(self.kinds("end"), [(State.STOPPED,)])
        self.assertIn("Stopped by user", self.logs())

    def test_stop_between_files_does_not_start_the_next(self):
        def process(f, s, c):
            c.stop()
            return Path(f.stem)
        self.run_job(process)
        self.assertEqual(len(self.kinds("file")), 1)
        self.assertEqual(self.kinds("end"), [(State.STOPPED,)])

    def test_stop_while_paused(self):
        self.control.pause()
        t = threading.Thread(target=self.run_job, args=(lambda f, s, c: Path("x"),))
        t.start()
        time.sleep(0.3)
        self.assertTrue(t.is_alive())
        self.control.stop()
        t.join(3)
        self.assertEqual(self.kinds("end"), [(State.STOPPED,)])
        self.assertEqual(self.kinds("file"), [])

    def test_unexpected_crash_still_ends_once(self):
        with mock.patch.object(jobs, "_load_process", side_effect=ImportError("no torch")):
            jobs.transcribe(FILES, None, self.control, self.messages.append)
        self.assertEqual(self.kinds("end"), [(State.FINISHED_ERRORS,)])
        self.assertIn("no torch", self.logs())
        self.assertEqual(self.awake.call_args_list[-1].args[0], False)


class DownloadTests(Base):
    def download(self, fetch, repos=("a/x", "b/y")):
        jobs.download_models(list(repos), None, self.control.log, self.messages.append, fetch=fetch)

    def test_ok(self):
        self.download(lambda r, token=None, log=print: r)
        self.assertEqual(self.kinds("download"), [("a/x", 1, 2), ("b/y", 2, 2)])
        self.assertEqual(self.kinds("end"), [(State.DOWNLOADED,)])

    def test_failure_continues_with_the_next(self):
        def fetch(r, token=None, log=print):
            if r == "a/x":
                raise OSError("timeout")
        self.download(fetch)
        self.assertEqual(len(self.kinds("download")), 2)
        self.assertEqual(self.kinds("end"), [(State.DOWNLOAD_FAILED,)])
        self.assertIn("Download failed for a/x: timeout", self.logs())

    def test_gated_model_offers_the_terms_page(self):
        def fetch(r, token=None, log=print):
            raise RuntimeError("Cannot access gated repo")
        self.download(fetch, repos=("a/x",))
        self.assertEqual(self.kinds("gated"), [("a/x",)])
        self.assertEqual(self.kinds("end"), [(State.DOWNLOAD_FAILED,)])

    def test_token_is_never_logged(self):
        def fetch(r, token=None, log=print):
            raise OSError("boom")
        jobs.download_models(["a/x"], "hf_SECRET", self.control.log, self.messages.append, fetch=fetch)
        self.assertNotIn("hf_SECRET", self.logs())


if __name__ == "__main__":
    unittest.main()
