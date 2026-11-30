"""Small pure helpers: timestamps, scripts, normalization, hashing, file-name dates."""

import hashlib
import os
import re
import threading
import unicodedata
from datetime import datetime
from pathlib import Path

_HEBREW = re.compile(r"[א-ת]")
_CYRILLIC = re.compile(r"[Ѐ-ӿ]")
_LATIN = re.compile(r"[A-Za-z]")
_NIQQUD = re.compile(r"[֑-ׇ]")
_EDGE_PUNCT = re.compile(r"^[\W_]+|[\W_]+$", re.UNICODE)


def fmt_ts(seconds: float) -> str:
    """00:03:27 style timestamp (truncated, so it never points past the spoken word)."""
    s = max(0, int(seconds))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def fmt_range(start: float, end: float) -> str:
    """"00:00:39–00:00:41" wrapped in a left-to-right embedding (U+202A ... U+202C). Without it the
    dash between two numbers takes the right-to-left direction and the range displays reversed
    inside Hebrew text, in both Word and Excel."""
    return f"‪{fmt_ts(start)}–{fmt_ts(end)}‬"


def script_of(text: str) -> str:
    """Dominant script of a text: 'he', 'ru', 'en' or '' when there are no letters."""
    counts = {
        "he": len(_HEBREW.findall(text)),
        "ru": len(_CYRILLIC.findall(text)),
        "en": len(_LATIN.findall(text)),
    }
    best = max(counts, key=counts.get)
    return best if counts[best] else ""


# Hebrew words of a file name (the group makes re.split keep them)
HEBREW_RUN = re.compile("([\u0590-\u05ff]+(?:[ '\"\u05f3\u05f4-]+[\u0590-\u05ff]+)*)")


def is_hebrew_line(text: str) -> bool:
    """Reading direction of a line in the Hebrew documents. A line with a Hebrew word stays right-to-left,
    also with long English terms in it, unless its Russian words outnumber the Hebrew ones. A line
    without letters (a number, "inaudible") follows the document; Russian or English alone is left-to-right."""
    scripts = [script_of(word) for word in text.split()]
    if _HEBREW.search(text):
        return scripts.count("ru") <= max(1, scripts.count("he"))
    return not any(scripts)


def normalize(token: str) -> str:
    """Comparison form of a word: no niqqud, no edge punctuation, lower case, ё→е, final letters kept."""
    t = unicodedata.normalize("NFC", token.strip())
    t = _NIQQUD.sub("", t)
    t = t.replace("׳", "'").replace("״", '"')  # Hebrew geresh / gershayim
    t = _EDGE_PUNCT.sub("", t)
    return t.lower().replace("ё", "е")


def sha256_file(path: str | Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:  # read-only: the original is never opened for writing
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


# Samsung call recorder: "Call <name>_YYMMDD_HHMMSS.m4a"
_SAMSUNG = re.compile(r"_(\d{6})_(\d{6})$")
# WhatsApp: "WhatsApp Ptt 2026-01-01 at 12.00.00.ogg", "WhatsApp Audio 2026-01-01 at 12.00.00.ogg"
_WHATSAPP = re.compile(r"(\d{4}-\d{2}-\d{2}) at (\d{2})\.(\d{2})\.(\d{2})")


def call_time_from_filename(path: str | Path) -> datetime | None:
    """Recording time encoded in the file name, or None. This is NOT verified metadata."""
    stem = Path(path).stem
    try:
        if m := _SAMSUNG.search(stem):
            return datetime.strptime(m.group(1) + m.group(2), "%y%m%d%H%M%S")
        if m := _WHATSAPP.search(stem):
            return datetime.strptime(f"{m.group(1)} {m.group(2)}:{m.group(3)}:{m.group(4)}", "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    return None


def list_audio(path: str | Path) -> list[Path]:
    """A single audio file, or the audio files directly inside a folder (sorted)."""
    from .config import AUDIO_EXTENSIONS
    p = Path(path)
    if p.is_file():
        return [p]
    if p.is_dir():
        return sorted(f for f in p.iterdir() if f.is_file() and f.suffix.lower() in AUDIO_EXTENSIONS)
    return []


def free_path(path: Path) -> Path:
    """path itself if nothing is there, else a new name with the date and time: nothing a person may
    have edited is ever overwritten."""
    path = Path(path)
    stamp = f"{datetime.now():%Y%m%d_%H%M%S}"
    candidate, n = path, 1
    while candidate.exists():
        extra = stamp if n == 1 else f"{stamp}_{n}"
        candidate = path.with_name(f"{path.stem}_{extra}{path.suffix}")
        n += 1
    return candidate


def atomic_save(path: Path, save) -> None:
    """save(temporary path), then move it into place: a stop or an error never leaves half a file."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}-{threading.get_ident()}.tmp")
    try:
        save(tmp)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def looks_like_playlist(path: str | Path) -> bool:
    """A text playlist makes the audio decoder open OTHER files, so the recorded fingerprint would
    not belong to what was transcribed."""
    with open(path, "rb") as f:
        head = f.read(64)
    head = head.removeprefix(b"\xef\xbb\xbf").lstrip().lower()
    return head.startswith((b"ffconcat", b"#extm3u", b"[playlist]"))


def safe_folder_name(stem: str, max_len: int = 60) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", stem).strip(" .")
    return cleaned[:max_len] or "recording"
