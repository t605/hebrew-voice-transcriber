"""Hebrew Voice Transcriber: local Hebrew speech transcription for review."""

__version__ = "0.6.0"

import sys
import types

# The installed program has no PyAV: it reads audio with its own FFmpeg (audio.py). The speech library
# still says "import av" when it is loaded, so it gets an empty module that is never used.
if getattr(sys, "frozen", False):
    sys.modules.setdefault("av", types.ModuleType("av"))
