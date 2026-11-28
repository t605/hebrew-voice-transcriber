"""Hostility analysis of a finished transcript (separate from the transcript itself).

The matching logic and file format are taken from the WhatsApp Chat Report project
(`wca/detector.py` + `keywords.txt`): word/phrase lists in four levels, Hebrew prefixes and any
ending matched automatically, `re:` lines for regular expressions. Differences here:
- it scores transcript turns instead of chat messages;
- no "!!!"/"???" signal (the speech engine chooses punctuation, not the speaker);
- every match records WHICH words it covers, so it can be checked against the transcription flags:
  a hostile word the engine was unsure about is marked "not verified".

This is interpretation. It is written only to its own Excel file and never alters the transcript.
Both speakers are scored by exactly the same rules.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .model import Transcript, Turn
from .paths import app_dir

SEVERITY_LABELS = {0: "ללא", 1: "לחץ / עוינות", 2: "עלבון / השפלה", 3: "איום"}
_PREFIXES = "ובכלמשה"
# transcription flags that mean "the words themselves may be wrong"
UNCERTAIN_KINDS = {"low_confidence", "disagreement", "hallucination", "foreign", "difficult", "repetition"}
# sound-alikes / negations inside a matched phrase can change its meaning (אתה לא/לו מסוגל)
MEANING_KINDS = {"homophone", "negation"}

RELIABLE = "ברור"
UNVERIFIED = "לא מאומת: המילה שזוהתה מסומנת בתמליל כלא ודאית"
SPEAKER_CHECK = "שיוך הדובר אינו ודאי"
CHECK_TURN = "יש לבדוק את התמלול בשורה"

DEFAULT_LEXICON = app_dir() / "hostility_keywords.txt"


class LexiconError(Exception):
    pass


@dataclass
class Category:
    name: str
    level: int
    label: str
    patterns: list[tuple[str, re.Pattern]] = field(default_factory=list)


def _term_pattern(term: str) -> re.Pattern:
    body = r"\s+".join(re.escape(w) for w in term.split())
    # optional Hebrew prefixes at the start, any ending after the last word
    return re.compile(rf"(?<![\w])[{_PREFIXES}]{{0,3}}{body}", re.IGNORECASE)


def load_lexicon(path: str | Path = DEFAULT_LEXICON) -> list[Category]:
    cats: list[Category] = []
    current: Category | None = None
    header = re.compile(r"^\[\s*([^|\]]+?)\s*\|\s*(\d)\s*\|\s*([^\]]*?)\s*\]$")
    try:
        lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    except OSError as e:
        raise LexiconError(f"Cannot read the hostility word list '{path}': {e}") from e
    except UnicodeDecodeError as e:
        raise LexiconError(f"The hostility word list '{path}' is not saved as UTF-8. Open it in Notepad "
                           "and choose Save as, encoding UTF-8.") from e
    for lineno, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        h = header.match(line)
        if h:
            current = Category(h.group(1), int(h.group(2)), h.group(3))
            if current.level not in SEVERITY_LABELS:
                raise LexiconError(f"hostility word list line {lineno}: level must be 0, 1, 2 or 3.")
            cats.append(current)
            continue
        if current is None:
            raise LexiconError(f"hostility word list line {lineno}: a word appears before the first [section].")
        try:
            pat = re.compile(line[3:].strip(), re.IGNORECASE) if line.startswith("re:") else _term_pattern(line)
        except re.error as e:
            raise LexiconError(f"hostility word list line {lineno}: invalid regular expression ({e}).") from e
        if line.startswith("re:") and (not line[3:].strip() or pat.search("")):
            raise LexiconError(f"hostility word list line {lineno}: this regular expression matches "
                               "everything.")
        # regular expressions keep their "re:" prefix so the matched words can be shown instead
        current.patterns.append((line, pat))
    if not cats:
        raise LexiconError("The hostility word list contains no sections.")
    return cats


@dataclass
class Hit:
    term: str
    category: str
    level: int
    words: list[int]  # word indices inside the turn


@dataclass
class TurnResult:
    turn: int
    severity: int = 0
    hits: list[Hit] = field(default_factory=list)
    reliability: str = RELIABLE

    @property
    def terms(self) -> list[str]:
        return list(dict.fromkeys(h.term for h in self.hits if h.level > 0))

    @property
    def legal_terms(self) -> list[str]:
        return list(dict.fromkeys(h.term for h in self.hits if h.level == 0))


def _word_spans(turn: Turn) -> tuple[str, list[tuple[int, int]]]:
    """Turn text exactly as shown in the transcript, plus each word's character span in it."""
    spans, pos, parts = [], 0, []
    for i, w in enumerate(turn.words):
        t = w.text.lstrip() if i == 0 else w.text
        lead = len(t) - len(t.lstrip())
        spans.append((pos + lead, pos + len(t)))
        parts.append(t)
        pos += len(t)
    return "".join(parts), spans


def _words_in(start: int, end: int, spans: list[tuple[int, int]]) -> list[int]:
    return [i for i, (a, b) in enumerate(spans) if a < end and b > start]


def analyse(tr: Transcript, lexicon: list[Category]) -> list[TurnResult]:
    """One result per transcript turn (inaudible turns get an empty result)."""
    uncertain: dict[int, set[int]] = {}   # turn -> words whose transcription is doubtful
    meaning: dict[int, set[int]] = {}     # turn -> sound-alike / negation words
    speaker_doubt: set[int] = set()       # turns with an uncertain speaker attribution
    for f in tr.flags:
        if f.kind in UNCERTAIN_KINDS:
            uncertain.setdefault(f.turn, set()).update(f.words)
        elif f.kind in MEANING_KINDS:
            meaning.setdefault(f.turn, set()).update(f.words)
        elif f.kind == "speaker":
            speaker_doubt.add(f.turn)

    results = []
    for ti, turn in enumerate(tr.turns):
        res = TurnResult(ti)
        if turn.inaudible or not turn.words:
            results.append(res)
            continue
        text, spans = _word_spans(turn)
        for cat in lexicon:
            for term, pat in cat.patterns:
                for m in pat.finditer(text):
                    # for a regular expression show what was actually said, not the pattern
                    shown = m.group(0).strip() if term.startswith("re:") else term
                    res.hits.append(Hit(shown, cat.name, cat.level, _words_in(m.start(), m.end(), spans)))
                    break  # one hit per term per turn is enough
        scored = [h for h in res.hits if h.level > 0]
        res.severity = max((h.level for h in scored), default=0)
        if scored:
            hit_words = {w for h in scored for w in h.words}
            if hit_words & uncertain.get(ti, set()):
                res.reliability = UNVERIFIED
            elif ti in speaker_doubt:
                res.reliability = SPEAKER_CHECK
            elif hit_words & meaning.get(ti, set()) or uncertain.get(ti):
                res.reliability = CHECK_TURN
        results.append(res)
    return results
