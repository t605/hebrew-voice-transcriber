"""Model files: explicit download step, then strictly offline loading.

Transcription never touches the network: models are loaded from the local Hugging Face cache
with local_files_only=True. Only the "download models" action goes online, and it downloads
model files only.
"""

import os

os.environ["PYANNOTE_METRICS_ENABLED"] = "false"  # pyannote usage statistics: always off
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

from .config import DIARIZATION_MODEL, MODEL_REVISIONS, MODELS


def repo_of(name: str) -> str:
    return MODELS.get(name, name)


# Files that must exist for the speaker-separation model to be usable. A refused (403) download
# can leave a snapshot folder holding only README.md, which must not count as installed.
DIARIZATION_FILES = ("config.yaml", "segmentation/pytorch_model.bin", "embedding/pytorch_model.bin",
                     "plda/plda.npz", "plda/xvec_transform.npz")


def _is_whisper(repo: str) -> bool:
    return repo != DIARIZATION_MODEL


def _complete(path: str, required: tuple[str, ...]) -> bool:
    import os.path
    return all(os.path.isfile(os.path.join(path, f)) for f in required)


def local_path(repo: str) -> str | None:
    """Local folder of a fully downloaded model, or None. Never uses the network.

    Whisper models are fetched with faster-whisper's own file list (a full-repo check would call a
    cache incomplete just because README.md was never downloaded)."""
    try:
        if _is_whisper(repo):
            from faster_whisper.utils import download_model
            return download_model(repo, local_files_only=True, revision=MODEL_REVISIONS.get(repo))
        from huggingface_hub import snapshot_download
        path = snapshot_download(repo, local_files_only=True, revision=MODEL_REVISIONS.get(repo))
        return path if _complete(path, DIARIZATION_FILES) else None
    except Exception:
        return None


def is_cached(repo: str) -> bool:
    return local_path(repo) is not None


def hf_token() -> str | None:
    """Token from the HF_TOKEN environment variable or `hf auth login`. Never stored in code."""
    try:
        from huggingface_hub import get_token
        return get_token()
    except Exception:
        return os.environ.get("HF_TOKEN")


def missing_models(settings) -> list[str]:
    repos = [repo_of(p.model) for p in settings.passes()]
    if settings.runs_diarization:
        repos.append(DIARIZATION_MODEL)
    return [r for r in dict.fromkeys(repos) if not is_cached(r)]


def download(repo: str, token: str | None = None, log=print) -> str:
    """token: typed in by the user for this download only; it is not saved anywhere. Only the speaker
    model needs an account: no token (typed or saved) is sent with any other download."""
    from huggingface_hub import snapshot_download
    token = (token or hf_token()) if repo == DIARIZATION_MODEL else None
    if repo == DIARIZATION_MODEL and not token:
        raise RuntimeError(
            "The speaker-separation model needs a Hugging Face read token and acceptance of its terms at "
            f"https://huggingface.co/{DIARIZATION_MODEL} . Set the HF_TOKEN environment variable and retry.")
    log(f"Downloading model files: {repo}")
    if _is_whisper(repo):
        from faster_whisper.utils import download_model
        # False, not None: not even a saved login
        return download_model(repo, use_auth_token=False, revision=MODEL_REVISIONS.get(repo))
    path = snapshot_download(repo, token=token, revision=MODEL_REVISIONS.get(repo))
    if not _complete(path, DIARIZATION_FILES):
        raise RuntimeError(f"Download of {repo} is incomplete; please try again.")
    return path
