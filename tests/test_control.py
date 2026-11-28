import threading
import time
import unittest

from transcriber.control import Cancelled, RunControl


class ControlTests(unittest.TestCase):
    def test_stop_raises(self):
        c = RunControl(on_log=lambda m: None)
        c.checkpoint()
        c.stop()
        with self.assertRaises(Cancelled):
            c.checkpoint()

    def test_pause_blocks_until_resume(self):
        c = RunControl(on_log=lambda m: None)
        c.pause()
        passed = threading.Event()
        t = threading.Thread(target=lambda: (c.checkpoint(), passed.set()))
        t.start()
        time.sleep(0.4)
        self.assertFalse(passed.is_set())
        c.resume()
        t.join(2)
        self.assertTrue(passed.is_set())

    def test_stop_wakes_paused_worker(self):
        c = RunControl(on_log=lambda m: None)
        c.pause()
        result = []

        def work():
            try:
                c.checkpoint()
            except Cancelled:
                result.append("cancelled")

        t = threading.Thread(target=work)
        t.start()
        c.stop()
        t.join(2)
        self.assertEqual(result, ["cancelled"])

    def test_progress_clamped(self):
        seen = []
        c = RunControl(on_progress=lambda f, l: seen.append(f))
        c.progress(1.7)
        c.progress(-1)
        self.assertEqual(seen, [1.0, 0.0])


if __name__ == "__main__":
    unittest.main()
