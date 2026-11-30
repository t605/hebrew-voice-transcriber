"""Reading a recording into samples (mono, 16 kHz, float32). The original file is only read.

The installed program carries FFmpeg (a build under the LGPL, see installer/ffmpeg_bundle.py) in
"_internal\\ffmpeg" and runs its ffmpeg.exe. From source (and in the zip version) PyAV does the same
job. Both gave identical samples on the owner's test recordings and in tests/test_audio_reader.py."""

import functools
import re
import struct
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


# Raise it when the same recording may give other samples or other times than before: saved passes made
# with an earlier reader are then made again.
READER_REVISION = 3
# Containers that hold their own sound. Playlists and manifests (hls, dash, concat ...) are refused:
# they make FFmpeg read OTHER files, so the fingerprint would not belong to what was transcribed.
FORMATS = "mov,ogg,mp3,wav,aac,flac,amr,amrnb,amrwb,matroska,w64,caf,aiff,asf,mpegts,avi"
# for these the length written in the file can be compared with the length that was read
_DECLARED = (".m4a", ".mp4", ".3gp", ".mp3", ".flac", ".wav")


def _input_options() -> list[str]:
    # "file" only: nothing a recording refers to may be fetched from the network
    return ["-protocol_whitelist", "file", "-format_whitelist", FORMATS]


# Time stamps are first made to run only forwards (a joined recording starts them again at zero, and the gap
# filler would then cut that sound away); after that a gap becomes silence, so later times stay the player's.
_FILL_GAPS = ("asetpts='st(1,max(PTS,ld(0)));st(0,ld(1)+NB_SAMPLES/SR/TB);ld(1)',"
              "aresample=async=1")


def ffmpeg_command(exe: Path, source: str | Path, rate: int) -> list[str]:
    # AMR has no time stamps to follow
    gaps = [] if Path(source).suffix.lower() == ".amr" else ["-af", _FILL_GAPS]
    return [str(exe), "-hide_banner", "-nostdin", "-v", "error", *_input_options(), "-err_detect", "crccheck",
            "-i", str(Path(source).resolve()), "-map", "0:a:0", *gaps, "-f", "s16le", "-acodec", "pcm_s16le",
            "-ar", str(rate), "-ac", "1", "pipe:1"]


def probe(exe: Path, source: str | Path) -> tuple[float | None, int]:
    """(length written in the file in seconds; number of sound tracks). The length is None if it is unknown,
    only estimated, or the file also holds a film (whose picture may be longer than its sound)."""
    done = subprocess.run([str(exe), "-hide_banner", "-nostdin", *_input_options(), "-i",
                           str(Path(source).resolve())], capture_output=True, stdin=subprocess.DEVNULL,
                          creationflags=_NO_WINDOW)
    said = done.stderr.decode("utf-8", errors="replace")
    streams = len(re.findall(r"^  Stream #\d+:\d+.*?: Audio:", said, re.MULTILINE))
    length = re.search(r"^  Duration: (\d+):(\d\d):(\d\d(?:\.\d+)?)", said, re.MULTILINE)
    film = any("attached pic" not in line for line in re.findall(r"^  Stream #.*?: Video: .*$", said, re.MULTILINE))
    if not length or film or "Estimating duration from bitrate" in said:
        return None, streams
    hours, minutes, seconds = length.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds), streams


def ogg_problem(source: str | Path) -> str | None:
    """Walks the pages of an Ogg file (WhatsApp voice messages): a cut or holed file can be read by the
    decoder without any complaint. The end-of-stream mark is NOT required: WhatsApp does not set it.
    A file cut exactly between two pages cannot be recognised."""
    cut = "The file ends in the middle of a part: the recording may be cut short."
    last: dict[int, int] = {}
    problem = None
    with open(source, "rb") as f:  # read-only
        if f.read(4) != b"OggS":
            return None
        f.seek(0)
        while header := f.read(27):
            if not b"OggS".startswith(header[:4]):
                if not (header + f.read()).strip(b"\0"):
                    break  # empty padding after the last page
                return "The file has damaged bytes between its parts: some speech may be missing."
            if len(header) < 27:
                return cut
            serial, number = struct.unpack_from("<II", header, 14)
            table = f.read(header[26])
            if len(table) < header[26] or len(f.read(sum(table))) < sum(table):
                return cut
            if serial in last and number != last[serial] + 1:
                problem = "Parts of the file are missing: some speech may be missing."
            last[serial] = number
    if len(last) > 1:
        return "The file holds more than one stream (for example joined recordings): only part may be read."
    return problem


def _warn(warnings: list, code: str, text: str) -> None:
    warnings.append({"code": code, "text": text})


def decode(source: str | Path, rate: int = SAMPLE_RATE, warnings: list | None = None) -> np.ndarray:
    """warnings: if a list is given, signs of damaged or ignored sound are added to it as
    {"code": "damaged" | "short" | "longer" | "ogg" | "streams", "text": ...}."""
    exe = ffmpeg_exe()
    if warnings is not None and (found := ogg_problem(source)):
        _warn(warnings, "ogg", found)
    if exe is None:
        if getattr(sys, "frozen", False):
            raise RuntimeError("The program's audio reader (FFmpeg) is missing. Install the program again.")
        from faster_whisper.audio import decode_audio
        return decode_audio(str(source), sampling_rate=rate)
    done = subprocess.run(ffmpeg_command(exe, source, rate), capture_output=True, stdin=subprocess.DEVNULL,
                          creationflags=_NO_WINDOW)
    said = done.stderr.decode("utf-8", errors="replace").strip()
    if done.returncode != 0 or not done.stdout:
        raise RuntimeError("\n".join([f"Could not read any sound from {Path(source).name}.",
                                      *said.splitlines()[-4:]]))
    samples = np.frombuffer(done.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    if warnings is not None:
        if said:
            _warn(warnings, "damaged", "The audio reader reported errors: the file may be damaged, so speech "
                  f"may be missing. ({said.splitlines()[0][:160]})")
        declared, streams = probe(exe, source)
        read = len(samples) / rate
        if (declared and Path(source).suffix.lower() in _DECLARED
                and declared - read > max(1.0, 0.01 * declared)):
            _warn(warnings, "short", f"Only {read:.0f} s of sound could be read, but the file says it is "
                  f"{declared:.0f} s long: part of the recording may be missing.")
        elif (declared and Path(source).suffix.lower() in _DECLARED
                and read - declared > max(1.0, 0.01 * declared)):
            _warn(warnings, "longer", f"{read:.0f} s of sound were read, but the file says it is {declared:.0f} s "
                  "long: it may hold joined recordings, and a media player may show other times.")
        if streams > 1:
            _warn(warnings, "streams", f"The file has {streams} sound tracks. Only the first one was transcribed.")
    return samples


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
