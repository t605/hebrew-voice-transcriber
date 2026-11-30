"""Combine engine words, speaker turns and speech regions into transcript turns."""

from .model import Turn, Word
from .util import script_of

Span = tuple[float, float, str]  # (start, end, speaker)


def words_from_pass(pass_result: dict) -> list[Word]:
    words = []
    for si, seg in enumerate(pass_result["segments"]):
        seg_words = seg.get("words") or []
        if not seg_words and seg["text"].strip():
            # no word timing: keep the whole segment as one unit so nothing is lost
            seg_words = [{"text": seg["text"], "start": seg["start"], "end": seg["end"], "prob": 0.0}]
        for w in seg_words:
            words.append(Word(text=w["text"], start=w["start"], end=w["end"], prob=w["prob"], segment=si))
    words.sort(key=lambda w: (w.start, w.end))
    return words


MIN_ENGLISH_WORDS = 2
ENGLISH_PER_HEBREW = 4  # with Hebrew words in it, a segment is English only if English words are this many times more
FOREIGN_BRIDGE_S = 1.0  # words of one foreign segment closer than this belong to one foreign passage


def is_foreign(text: str) -> bool:
    """A segment the general model wrote in Russian or English. Decided by counting WORDS, so one long
    Russian word does not take over a Hebrew sentence, and one stray Hebrew letter does not hide an English
    one. English also needs MIN_ENGLISH_WORDS words: a technical term inside Hebrew speech ("PowerShell",
    "ב-Configuration") stays Hebrew, because the Hebrew model already writes it well."""
    scripts = [script_of(word) for word in text.split()]
    hebrew = scripts.count("he")
    whole = script_of(text)
    if whole == "ru":
        return scripts.count("ru") > hebrew
    if whole == "en":
        english = scripts.count("en")
        return english >= MIN_ENGLISH_WORDS and english >= ENGLISH_PER_HEBREW * hebrew
    return False


def written_words(words: list[dict]) -> list[list[dict]]:
    """The engine can write one word in pieces (" 3", ",000"): a piece without a leading space belongs to
    the piece before it. They are always kept, left out or added together, so no number is ever changed."""
    groups: list[list[dict]] = []
    for w in words:
        if groups and not w["text"][:1].isspace():
            groups[-1].append(w)
        else:
            groups.append([w])
    return groups


def _foreign_spans(segments: list[dict]) -> list[list[float]]:
    """Where the foreign WORDS are (an engine segment's own times can reach far beyond its words). Short
    pauses are joined only inside one segment: between two foreign segments there may be a Hebrew word."""
    spans: list[list[float]] = []
    for segment in segments:
        own: list[list[float]] = []
        for a, b in sorted((w["start"], w["end"]) for w in (segment.get("words") or [segment])):
            if own and a - own[-1][1] <= FOREIGN_BRIDGE_S:
                own[-1][1] = max(own[-1][1], b)
            else:
                own.append([a, b])
        spans += own
    return spans


def merge_by_language(hebrew_pass: dict, general_pass: dict) -> dict:
    """Main text for two-pass mode: the Hebrew model is forced to Hebrew, so for Russian or English
    speech it writes meaningless Hebrew letters. Wherever the general model wrote a foreign segment
    (see is_foreign), that segment is used instead. Only the Hebrew-model words that lie inside the foreign
    words are left out of the text (a written word in pieces is kept whole if any piece lies outside); they
    are stored in the foreign segment as "replaced", so the report shows them beside the "listen carefully"
    mark. A Hebrew segment without word times is kept whole (twice is better than lost). Every segment
    keeps a "source" field so the document can say which model wrote what."""
    foreign = [{**s, "source": "general"} for s in general_pass["segments"] if is_foreign(s["text"])]
    spans = _foreign_spans(foreign)

    def inside(word, where) -> bool:
        mid = (word["start"] + word["end"]) / 2
        return any(a <= mid <= b for a, b in where)

    segs, removed = [], []
    for s in hebrew_pass["segments"]:
        s = {**s, "source": s.get("source", "hebrew")}
        words = s.get("words") or []
        kept = []
        for group in written_words(words):
            if all(inside(w, spans) for w in group):
                removed.append(group)
            else:
                kept.extend(group)
        if len(kept) == len(words):
            segs.append(s)
        elif kept:
            segs.append({**s, "words": kept, "text": "".join(w["text"] for w in kept),
                         "start": kept[0]["start"], "end": kept[-1]["end"]})
    for s in foreign:
        own = _foreign_spans([s])
        s["replaced"] = "".join(w["text"] for g in removed if inside(g[0], own) for w in g).strip()
    segs += foreign
    segs.sort(key=lambda s: (s["start"], s["end"]))
    return {**hebrew_pass, "pass": "merged", "segments": segs,
            "foreign_seconds": round(sum(s["end"] - s["start"] for s in foreign), 1)}


def backup_runs(main: dict, backup: dict, min_words: int, near_s: float) -> list[list[dict]]:
    """Runs of consecutive backup words where the main model wrote nothing nearby (it skipped speech)."""
    mids = sorted((w["start"] + w["end"]) / 2 for s in main["segments"] for w in s["words"])
    from bisect import bisect_left

    def near(w) -> bool:
        m = (w["start"] + w["end"]) / 2
        i = bisect_left(mids, m - near_s)
        return i < len(mids) and mids[i] <= m + near_s

    runs, cur = [], []
    for s in backup["segments"]:
        for group in written_words(s["words"]):
            if any(near(w) for w in group):
                if len(cur) >= min_words:
                    runs.append(cur)
                cur = []
            else:
                cur.extend(group)
    if len(cur) >= min_words:
        runs.append(cur)
    return runs


def fill_from_backup(main: dict, backup: dict, min_words: int = 4, near_s: float = 1.0) -> dict:
    """The main pass plus the backup words it skipped, as segments marked source="backup". Nothing the
    main model wrote is removed."""
    added = []
    for run in backup_runs(main, backup, min_words, near_s):
        added.append({"start": run[0]["start"], "end": run[-1]["end"], "text": "".join(w["text"] for w in run),
                      "words": run, "avg_logprob": 0.0, "compression_ratio": 1.0, "no_speech_prob": 0.0,
                      "source": "backup"})
    segs = sorted(main["segments"] + added, key=lambda s: (s["start"], s["end"]))
    return {**main, "segments": segs, "backup_seconds": round(sum(s["end"] - s["start"] for s in added), 1)}


def _overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def speaker_at(start: float, end: float, spans: list[Span], max_distance: float = 0.5) -> str | None:
    """Speaker with the largest time overlap; nearest span within max_distance if none overlaps."""
    best, best_ov = None, 0.0
    for s0, s1, spk in spans:
        ov = _overlap(start, end, s0, s1)
        if ov > best_ov:
            best, best_ov = spk, ov
    if best is not None:
        return best
    mid = (start + end) / 2
    near, near_d = None, max_distance
    for s0, s1, spk in spans:
        d = s0 - mid if mid < s0 else (mid - s1 if mid > s1 else 0.0)
        if d <= near_d:
            near, near_d = spk, d
    return near


def speakers_active(start: float, end: float, spans: list[Span], min_overlap: float = 0.05) -> set[str]:
    need = min(min_overlap, end - start)
    active = set()
    for s0, s1, spk in spans:
        ov = _overlap(start, end, s0, s1)
        if ov > 0 and ov >= need:
            active.add(spk)
    return active


def assign_speakers(words: list[Word], exclusive: list[Span], full: list[Span]) -> None:
    before = None
    for w in words:
        w.speaker = speaker_at(w.start, w.end, exclusive or full)
        w.overlap = len(speakers_active(w.start, w.end, full)) > 1
        if before is not None and w.segment == before.segment and not w.text[:1].isspace():
            if w.speaker != before.speaker:  # one written word is never split between two speakers
                before.overlap = w.overlap = True
            w.speaker = before.speaker
        before = w


def build_turns(words: list[Word], gap_s: float, seg_scripts: list[str] | None = None) -> list[Turn]:
    """New paragraph on every speaker change, after a silence longer than gap_s, and where the
    written language changes from one engine segment to the next (seg_scripts[i] = script of
    segment i), so Hebrew and Russian sentences get their own right-to-left / left-to-right lines."""
    turns: list[Turn] = []
    for w in words:
        cur = turns[-1] if turns else None
        lang_change = False
        if cur is not None and seg_scripts:
            prev = cur.words[-1].segment
            if prev != w.segment and 0 <= prev < len(seg_scripts) and 0 <= w.segment < len(seg_scripts):
                a, b = seg_scripts[prev], seg_scripts[w.segment]
                lang_change = bool(a and b and a != b)
        if cur is None or lang_change or w.speaker != cur.speaker or w.start - cur.end > gap_s:
            turns.append(Turn(speaker=w.speaker, start=w.start, end=w.end, words=[w]))
        else:
            cur.words.append(w)
            cur.end = max(cur.end, w.end)
    return turns


def uncovered_speech(regions: list[tuple[float, float]], words: list[Word], min_s: float,
                     pad: float = 0.3) -> list[tuple[float, float]]:
    """Parts of detected speech where the engine wrote nothing, at least min_s long."""
    covered = sorted((w.start - pad, w.end + pad) for w in words)
    gaps = []
    for r0, r1 in regions:
        cur = r0
        for c0, c1 in covered:
            if c1 <= cur or c0 >= r1:
                continue
            if c0 > cur and c0 - cur >= min_s:
                gaps.append((cur, c0))
            cur = max(cur, c1)
            if cur >= r1:
                break
        if r1 - cur >= min_s:
            gaps.append((cur, r1))
    return gaps


def add_inaudible(turns: list[Turn], gaps: list[tuple[float, float]], spans: list[Span]) -> list[Turn]:
    extra = [Turn(speaker=speaker_at(g0, g1, spans), start=g0, end=g1, inaudible=True) for g0, g1 in gaps]
    return sorted(turns + extra, key=lambda t: (t.start, t.end))
