"""Reading a recording into samples (mono, 16 kHz, float32). The original file is only read.

The installed program carries FFmpeg (a build under the LGPL, see installer/ffmpeg_bundle.py) in
"_internal\\ffmpeg" and runs its ffmpeg.exe. From source (and in the zip version) PyAV does the same
job. Both gave identical samples on the owner's test recordings and in tests/test_audio_reader.py."""

import functools
import subprocess
import sys
from importlib import metadata
from pathlib import Path

import numpy as np

from . import paths

SAMPLE_RATE = 16000
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def ffmpeg_exe() -> Path | None:
    exe = paths.resource_dir() / "ffmpeg" / "ffmpeg.exe"
    return exe if exe.is_file() else None


def ffmpeg_command(exe: Path, source: str | Path, rate: int) -> list[str]:
    # "file" only: nothing a recording refers to may be fetched from the network
    return [str(exe), "-hide_banner", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
            "-i", str(Path(source).resolve()), "-map", "0:a:0", "-f", "s16le", "-acodec", "pcm_s16le",
            "-ar", str(rate), "-ac", "1", "pipe:1"]


def decode(source: str | Path, rate: int = SAMPLE_RATE) -> np.ndarray:
    exe = ffmpeg_exe()
    if exe is None:
        if getattr(sys, "frozen", False):
            raise RuntimeError("The program's audio reader (FFmpeg) is missing. Install the program again.")
        from faster_whisper.audio import decode_audio
        return decode_audio(str(source), sampling_rate=rate)
    done = subprocess.run(ffmpeg_command(exe, source, rate), capture_output=True, stdin=subprocess.DEVNULL,
                          creationflags=_NO_WINDOW)
    if done.returncode != 0 or not done.stdout:
        said = done.stderr.decode("utf-8", errors="replace").strip().splitlines()[-4:]
        raise RuntimeError("\n".join([f"Could not read any sound from {Path(source).name}.", *said]))
    return np.frombuffer(done.stdout, dtype=np.int16).astype(np.float32) / 32768.0


@functools.lru_cache
def _ffmpeg_version(exe: Path) -> str:
    done = subprocess.run([str(exe), "-version"], capture_output=True, stdin=subprocess.DEVNULL,
                          creationflags=_NO_WINDOW)
    first = done.stdout.decode("utf-8", errors="replace").split("\n")[0]
    return " ".join(first.split()[:3])  # "ffmpeg version <build>"


def reader_name() -> str:
    """Which program turns recordings into samples here (written into run_log.json)."""
    exe = ffmpeg_exe()
    if exe is not None:
        return _ffmpeg_version(exe)
    try:
        return f"PyAV {metadata.version('av')}"
    except metadata.PackageNotFoundError:
        return "none"
