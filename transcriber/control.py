"""Pause / stop / progress plumbing between the worker thread and the GUI."""

import threading
import time


class Cancelled(Exception):
    pass


class RunControl:
    def __init__(self, on_progress=None, on_log=None):
        self._stop = threading.Event()
        self._running = threading.Event()
        self._running.set()
        self.on_progress = on_progress or (lambda frac, label: None)
        self.on_log = on_log or print
        self.record = None  # run_log.json of the recording being processed

    def stop(self) -> None:
        self._stop.set()
        self._running.set()  # wake a paused worker so it can exit

    def pause(self) -> None:
        self._running.clear()

    def resume(self) -> None:
        self._running.set()

    @property
    def paused(self) -> bool:
        return not self._running.is_set()

    @property
    def stopped(self) -> bool:
        return self._stop.is_set()

    def checkpoint(self) -> None:
        """Called between units of work: blocks while paused, raises Cancelled when stopped."""
        while not self._running.wait(0.2):
            pass
        if self._stop.is_set():
            raise Cancelled()

    def log(self, msg: str) -> None:
        self.on_log(f"{time.strftime('%H:%M:%S')}  {msg}")

    def progress(self, frac: float, label: str = "") -> None:
        self.on_progress(max(0.0, min(1.0, frac)), label)
