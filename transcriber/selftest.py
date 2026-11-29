"""Hidden check used after building the .exe: does everything the program needs load on this PC?

    HebrewVoiceTranscriber.exe --selftest REPORT.json [RECORDING OUTPUT_FOLDER]

Writes a JSON report; exit code 0 = all checks passed. With a recording it also runs a real
transcription (the models must be downloaded). Nothing goes to the network."""

import json
import sys
import tempfile
import traceback
from pathlib import Path

from . import __version__, paths


def _files():
    for p in (paths.resource_dir() / "assets" / "logo.ico", paths.resource_dir() / "assets" / "logo.png",
              paths.app_dir() / "README.txt", paths.app_dir() / "hostility_keywords.txt"):
        if not p.is_file():
            raise FileNotFoundError(str(p))


def _window():
    from PySide6.QtSvg import QSvgRenderer  # noqa: F401
    from .ui import theme, window  # noqa: F401


def _speech():
    import numpy
    from faster_whisper import WhisperModel  # noqa: F401
    from .asr import speech_regions
    speech_regions(numpy.zeros(16000, dtype=numpy.float32))  # loads the bundled voice detector


def _speakers():
    import torch
    from pyannote.audio import Pipeline  # noqa: F401
    from pyannote.audio.models.embedding import WeSpeakerResNet34  # noqa: F401
    from pyannote.audio.models.segmentation import PyanNet  # noqa: F401
    from pyannote.audio.pipelines import SpeakerDiarization  # noqa: F401
    (torch.ones(4) @ torch.ones(4)).item()


def _audio():
    """Reads a short recording with the same reader that reads the user's files."""
    import wave
    from .audio import decode, ffmpeg_exe
    if getattr(sys, "frozen", False) and ffmpeg_exe() is None:
        raise FileNotFoundError("the audio reader (ffmpeg.exe) is not in the program folder")
    with tempfile.TemporaryDirectory() as t:
        path = Path(t) / "בדיקה.wav"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(bytes(16000))
        found = len(decode(path))
    if found != 16000:
        raise RuntimeError(f"one second of sound gave {found} samples instead of 16000")


def _documents():
    from .export_docx import export
    from .hostility import DEFAULT_LEXICON, analyse, load_lexicon
    from .hostility_xlsx import write
    from .model import Transcript, Turn, Word
    words = [Word(text=" שלום", start=0.0, end=0.5, prob=0.9, speaker="SPEAKER_00")]
    transcript = Transcript(
        meta={"source_file": "selftest.ogg", "sha256": "0" * 64, "duration_s": 1.0},
        turns=[Turn(speaker="SPEAKER_00", start=0.0, end=0.5, words=words)], flags=[])
    with tempfile.TemporaryDirectory() as t:
        export(transcript, Path(t) / "selftest.docx")
        write(Path(t) / "selftest.xlsx", transcript, analyse(transcript, load_lexicon(DEFAULT_LEXICON)),
              {"lexicon_file": DEFAULT_LEXICON.name, "lexicon_sha256": "0" * 64})


def _versions():
    from .pipeline import _versions as versions
    found = versions()
    missing = [p for p in ("faster-whisper", "ctranslate2", "pyannote.audio", "torch", "python-docx")
               if p not in found]
    if missing:
        raise RuntimeError(f"version information missing for: {', '.join(missing)}")


CHECKS = {"files": _files, "window": _window, "audio": _audio, "speech": _speech, "speakers": _speakers,
          "documents": _documents, "versions": _versions}


def _transcribe(source: str, output: str) -> dict:
    from .config import Settings
    from .control import RunControl
    from .pipeline import process_file
    settings = Settings(output_root=output, num_speakers=2)
    folder = process_file(source, settings, RunControl(on_log=lambda m: None))
    run = json.loads((folder / "run_log.json").read_text(encoding="utf-8"))
    return {"status": run["status"], "seconds": run["wall_seconds"], "source_unchanged":
            run["sha256"] == run["sha256_after"], "files": sorted(p.name for p in folder.iterdir())}


def main(args: list[str]) -> int:
    if len(args) not in (1, 3):
        return 2
    report = {"version": __version__, "checks": {}, "ok": True}
    jobs = dict(CHECKS)
    if len(args) == 3:
        jobs["transcription"] = lambda: report.update(transcription=_transcribe(args[1], args[2]))
    for name, check in jobs.items():
        try:
            check()
            report["checks"][name] = "ok"
        except BaseException:
            report["checks"][name] = traceback.format_exc()
            report["ok"] = False
    Path(args[0]).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if report["ok"] else 1
