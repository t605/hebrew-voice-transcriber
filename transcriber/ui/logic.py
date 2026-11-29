"""Everything the window decides that does not need Qt: option lists, saved preferences, which
controls are available in each state, status wording and the list of result files."""

import ctypes
import json
import os
from dataclasses import asdict, dataclass
from enum import Enum, auto
from pathlib import Path

from ..config import Settings

APP_TITLE = "Hebrew Voice Transcriber"
SUBTITLE = "Hebrew · local · evidence-safe"
# "Speaker names" started with these examples before; a saved copy of them was never typed by anyone
OLD_EXAMPLE_NAMES = "Jane Doe, John Doe"
# shown wherever the program asks the user to accept the speaker model's terms on Hugging Face
SHARING_NOTE = ("Before you click 'Agree': your user name and e-mail address are shared with the model's "
                "authors. They may e-mail you news about their models and services. If you do not want this, "
                "do not click it.")
APP_DIR = Path(os.environ.get("APPDATA", Path.home())) / "HebrewVoiceTranscriber"
OLD_APP_DIR = Path(os.environ.get("APPDATA", Path.home())) / "CallTranscriber"  # name before 0.3.0
PREFS = APP_DIR / "settings.json"

MODES = {"Voice message (fast)": "two-pass", "Phone call (accurate, slow)": "call",
         "Hebrew model only": "hebrew", "General model only": "general"}
SPEAKERS = {"1": 1, "2": 2, "3": 3, "4": 4, "Auto": None}
HIGHLIGHTS = {"Legal review (all risks)": "legal", "Clean reading (uncertain only)": "clean"}


def keep_awake(on: bool) -> None:
    """Stop Windows from sleeping during a long run."""
    try:
        flags = 0x80000000 | (0x00000001 if on else 0)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
        ctypes.windll.kernel32.SetThreadExecutionState(flags)
    except Exception:
        pass


def is_gated_error(e: Exception) -> bool:
    """Hugging Face 401/403 for a gated model whose terms the account has not accepted."""
    text = str(e).lower()
    return type(e).__name__ == "GatedRepoError" or "gated repo" in text or "authorized list" in text


def _label_for(mapping: dict, value: str) -> str:
    return next((k for k, v in mapping.items() if v == value), next(iter(mapping)))


# ---------------------------------------------------------------- preferences
@dataclass
class Prefs:
    output: str
    glossary: str = ""
    names: str = ""
    mode: str = "two-pass"          # stored as codes, so label wording can change freely
    speakers: str = "1"
    highlight: str = "legal"
    hostility: bool = True


def default_prefs() -> Prefs:
    return Prefs(output=Settings().output_root)


def load_prefs(path: Path = PREFS, old: Path = OLD_APP_DIR / "settings.json") -> Prefs:
    """Saved preferences; anything missing, unreadable or of the wrong type keeps its default."""
    if not path.exists() and old.is_file():  # keep the user's settings after the rename
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(old.read_bytes())
        except OSError:
            pass
    prefs = default_prefs()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return prefs
    if not isinstance(data, dict):
        return prefs
    for key in ("output", "glossary", "names"):
        # an emptied "Speaker names" box stays empty; an empty output folder gets the default again
        if isinstance(data.get(key), str) and (data[key] or key == "names"):
            setattr(prefs, key, data[key])
    if prefs.names == OLD_EXAMPLE_NAMES:
        prefs.names = ""
    allowed = {"mode": MODES.values(), "speakers": SPEAKERS, "highlight": HIGHLIGHTS.values()}
    for key, values in allowed.items():
        if isinstance(data.get(key), str) and data[key] in values:
            setattr(prefs, key, data[key])
    if isinstance(data.get("hostility"), bool):
        prefs.hostility = data["hostility"]
    return prefs


def save_prefs(prefs: Prefs, path: Path = PREFS) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(prefs), ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def split_names(text: str) -> list[str]:
    return [n.strip() for n in text.split(",") if n.strip()]


def clean_path(text: str) -> str:
    """Explorer's "Copy as path" wraps the path in double quotes."""
    return text.strip().strip('"').strip()


def make_settings(prefs: Prefs) -> Settings:
    return Settings(mode=prefs.mode, num_speakers=SPEAKERS.get(prefs.speakers, 1),
                    speaker_names=split_names(prefs.names), highlight=prefs.highlight,
                    glossary_path=clean_path(prefs.glossary) or None, hostility=prefs.hostility,
                    output_root=clean_path(prefs.output) or Settings().output_root)


# ---------------------------------------------------------------- states
class State(Enum):
    READY = auto()
    TRANSCRIBING = auto()
    PAUSED = auto()
    STOPPING = auto()
    DOWNLOADING = auto()
    FINISHED = auto()
    FINISHED_ERRORS = auto()
    STOPPED = auto()
    DOWNLOADED = auto()
    DOWNLOAD_FAILED = auto()


BUSY_STATES = (State.TRANSCRIBING, State.PAUSED, State.STOPPING, State.DOWNLOADING)

BADGE = {  # text, colour kind
    State.READY: ("Ready", "ready"),
    State.TRANSCRIBING: ("Transcribing", "busy"),
    State.PAUSED: ("Paused", "warn"),
    State.STOPPING: ("Stopping", "warn"),
    State.DOWNLOADING: ("Downloading models", "busy"),
    State.FINISHED: ("Finished", "ready"),
    State.FINISHED_ERRORS: ("Finished with errors", "error"),
    State.STOPPED: ("Stopped", "warn"),
    State.DOWNLOADED: ("Download finished", "ready"),
    State.DOWNLOAD_FAILED: ("Download failed", "error"),
}

_FOOTER = {
    State.READY: "Choose recordings, then press Start Transcription.",
    State.TRANSCRIBING: "The computer is kept awake while a job runs. "
                        "The percentage counts the current file's steps, not time.",
    State.PAUSED: "Paused: the engine stops after the current sentence. Press Pause / Resume to continue.",
    State.STOPPING: "Stopping after the current sentence. Finished steps are saved.",
    State.DOWNLOADING: "Downloading model files. This cannot be paused or stopped; closing the window ends it.",
    State.FINISHED: "Finished. For speaker names, use Export Word with Names before you type corrections "
                    "into Word.",
    State.FINISHED_ERRORS: "Finished with errors. Read the Activity Log.",
    State.STOPPED: "Stopped. Finished steps are saved; Start continues from the next one.",
    State.DOWNLOADED: "Models downloaded. Press Start Transcription.",
    State.DOWNLOAD_FAILED: "A download failed. Read the Activity Log, then press Download Models again.",
}


NO_SPEAKER_MODEL = ("The speaker model was NOT downloaded. Set Speakers in recording to 1, or press "
                    "Download Models again and paste a token.")


EXPORTING = ("Writing the Word and Excel files. A long recording can take a minute or more. "
             "Export is greyed out until they are written.")


def isolate(text: str) -> str:
    """For display only: a Hebrew name inside an English line keeps its own direction."""
    return f"\u2068{text}\u2069"


def short_name(name: str, limit: int = 40) -> str:
    """The start and the end of a long file name, so the rest of the progress line stays visible."""
    return name if len(name) <= limit else f"{name[:limit - 18]}…{name[-17:]}"


def friendly_error(e: Exception) -> str:
    if isinstance(e, PermissionError):
        return ("Windows did not let the program read or write a file. Close it if it is open in another "
                f"program, or choose another folder, then try again.\n\n{e}")
    return f"{type(e).__name__}: {e}"


def footer_text(state: State) -> str:
    return _FOOTER[state]


@dataclass(frozen=True)
class Availability:
    start: bool
    pause: bool
    stop: bool
    download: bool
    inputs: bool


def availability(state: State) -> Availability:
    idle = state not in BUSY_STATES
    # Pause / Stop act only on transcription: the model download cannot be paused or stopped.
    running = state in (State.TRANSCRIBING, State.PAUSED)
    return Availability(start=idle, pause=running, stop=running, download=idle, inputs=idle)


def progress_text(file_no: int, file_count: int, label: str, fraction: float) -> str:
    parts = [f"File {file_no} of {file_count}", label, f"{int(fraction * 100)}%"]
    return "  ·  ".join(p for p in parts if p)


def ended_text(state: State, file_no: int, file_count: int) -> str:
    """The progress line after a job: never leaves an old percentage looking current."""
    if state == State.FINISHED:
        return f"Done: {file_count} of {file_count} recordings" if file_count > 1 else "Done"
    if state == State.FINISHED_ERRORS:
        return "Ended with errors: see the Activity Log"
    if state == State.STOPPED:
        return f"Stopped at recording {file_no} of {file_count}" if file_no else "Stopped"
    return ""


# ---------------------------------------------------------------- files
def open_target(last_output: Path | None, output_root: str) -> Path | None:
    """What "Open Output Folder" opens: the newest result, else the output folder, else nothing."""
    if last_output is not None and Path(last_output).is_dir():
        return Path(last_output)
    root = clean_path(output_root)
    return Path(root) if root and Path(root).is_dir() else None


def list_output_files(folder: Path | None) -> list[tuple[Path, int, float]]:
    if folder is None:
        return []
    try:
        found = []
        for p in sorted(Path(folder).iterdir(), key=lambda p: p.name.lower()):
            if p.is_file() and p.suffix.lower() != ".tmp":
                st = p.stat()
                found.append((p, st.st_size, st.st_mtime))
        return found
    except OSError:
        return []


def output_inside_source(files: list[Path], output_root: str) -> bool:
    source = files[0].parent.resolve()
    out = Path(output_root).resolve()
    return out == source or source in out.parents
