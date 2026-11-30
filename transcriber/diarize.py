"""Speaker separation with pyannote, fully offline (model loaded from the local cache)."""

import time
from pathlib import Path

from .config import DIARIZATION_MODEL, SAMPLE_RATE
from .control import RunControl
from .modelstore import local_path

_pipeline = None


def _load():
    global _pipeline
    if _pipeline is None:
        path = local_path(DIARIZATION_MODEL)
        if path is None:
            raise RuntimeError("Speaker-separation model is not downloaded yet. Use 'Download models' first.")
        from pyannote.audio import Pipeline
        _pipeline = Pipeline.from_pretrained(path)
    return _pipeline


def _spans(annotation) -> list[list]:
    return [[round(seg.start, 3), round(seg.end, 3), str(spk)]
            for seg, _, spk in annotation.itertracks(yield_label=True)]


def run(audio, num_speakers: int | None, control: RunControl, span: tuple[float, float]) -> dict:
    import torch
    control.checkpoint()
    control.log("Separating speakers ...")
    pipe = _load()

    def hook(step, artifact, file=None, total=None, completed=None):
        control.checkpoint()
        if total and completed is not None:
            control.progress(span[0] + (span[1] - span[0]) * completed / total, f"speakers: {step}")

    t0 = time.time()
    waveform = torch.from_numpy(audio).unsqueeze(0)
    kwargs = {"num_speakers": num_speakers} if num_speakers else {}
    out = pipe({"waveform": waveform, "sample_rate": SAMPLE_RATE}, hook=hook, **kwargs)
    full = getattr(out, "speaker_diarization", out)
    exclusive = getattr(out, "exclusive_speaker_diarization", None)
    return {"model": DIARIZATION_MODEL, "revision": Path(local_path(DIARIZATION_MODEL) or "").name,
            "seconds": round(time.time() - t0, 1),
            "turns": _spans(full), "exclusive": _spans(exclusive) if exclusive is not None else []}
