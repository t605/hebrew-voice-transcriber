import faulthandler
import multiprocessing
import os
import sys
from pathlib import Path

# Under pythonw (no console) sys.stdout/stderr are None, and libraries that print progress bars
# crash with "'NoneType' object has no attribute 'write'". Send their output to a log file instead.
if sys.stdout is None or sys.stderr is None:
    log_dir = Path(os.environ.get("APPDATA", Path.home())) / "HebrewVoiceTranscriber"
    log_dir.mkdir(parents=True, exist_ok=True)
    stream = open(log_dir / "console.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or stream
    sys.stderr = sys.stderr or stream
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
try:
    faulthandler.enable()  # a crash inside a library is written to the console or console.log
except (OSError, ValueError, AttributeError):
    pass

from transcriber.ui import main  # noqa: E402

if __name__ == "__main__":
    multiprocessing.freeze_support()  # needed in the installed .exe if a library starts a helper process
    if sys.argv[1:2] == ["--selftest"]:
        from transcriber.selftest import main as selftest
        sys.exit(selftest(sys.argv[2:]))
    main()
