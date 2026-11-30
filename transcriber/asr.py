"""Speech recognition passes (faster-whisper, CPU)."""

import gc
import time
from pathlib import Path

from .config import SAMPLE_RATE, PassSpec
from .control import RunControl
from .modelstore import local_path, repo_of

_loaded: dict[str, object] = {}
_revisions: dict[str, str] = {}  # model name -> downloaded version (the snapshot's folder name)


def load_model(name: str, cpu_threads: int):
    """Load from the local cache only. Keeps at most the two models of a two-pass run in memory."""
    if name in _loaded:
        return _loaded[name]
    from faster_whisper import WhisperModel
    path = local_path(repo_of(name))
    if path is None:
        raise RuntimeError(f"Model '{name}' is not downloaded yet. Use the 'Download models' button first.")
    while len(_loaded) >= 2:
        _loaded.pop(next(iter(_loaded)))
    _loaded[name] = WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=cpu_threads)
    _revisions[name] = Path(path).name
    return _loaded[name]


def unload_models() -> None:
    """Free the memory of the speech models (before speaker separation, which needs much of it)."""
    _loaded.clear()
    gc.collect()


def transcribe_options(spec: PassSpec, settings) -> dict:
    return {
        "language": spec.language,
        "multilingual": spec.language is None,   # re-detect the language on every segment
        "task": "transcribe",                     # never translate
        "word_timestamps": True,
        "vad_filter": True,
        "condition_on_previous_text": False,      # stops one error or loop from spreading
        "beam_size": settings.beam_size,
    }


def run_pass(audio, spec: PassSpec, settings, control: RunControl, span: tuple[float, float]) -> dict:
    """Transcribe the whole recording with one model. span = the progress-bar range of this pass."""
    control.checkpoint()
    control.log(f"Loading model {spec.model} ...")
    model = load_model(spec.model, settings.cpu_threads)
    duration = len(audio) / SAMPLE_RATE
    opts = transcribe_options(spec, settings)
    t0 = time.time()
    segments, info = model.transcribe(audio, **opts)
    out = []
    for seg in segments:  # the generator does the work segment by segment
        control.checkpoint()
        out.append({
            "start": round(seg.start, 3), "end": round(seg.end, 3), "text": seg.text,
            "avg_logprob": round(seg.avg_logprob, 4), "compression_ratio": round(seg.compression_ratio, 3),
            "no_speech_prob": round(seg.no_speech_prob, 4),
            "words": [{"text": w.word, "start": round(w.start, 3), "end": round(w.end, 3),
                       "prob": round(w.probability, 4)} for w in (seg.words or [])],
        })
        frac = seg.end / duration if duration else 1.0
        control.progress(span[0] + (span[1] - span[0]) * frac, f"{spec.name}: {seg.end:.0f}/{duration:.0f}s")
    return {
        "pass": spec.name, "model": spec.model, "repo": repo_of(spec.model), "options": opts,
        "revision": _revisions.get(spec.model, ""),
        "detected_language": info.language, "language_probability": round(info.language_probability, 3),
        "seconds": round(time.time() - t0, 1), "segments": out,
    }


def speech_regions(audio) -> list[tuple[float, float]]:
    """Voice-activity regions (seconds), used to find speech the engine left empty."""
    import onnxruntime
    onnxruntime.disable_telemetry_events()  # the voice detector's usage statistics: off
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    return [(r["start"] / SAMPLE_RATE, r["end"] / SAMPLE_RATE)
            for r in get_speech_timestamps(audio, VadOptions())]
