"""Review flags: where a human must listen, and why. Flags never change the transcript text.

Reasons are written in Hebrew because they go straight into the report for the lawyer.
"""

from .lexicon import HALLUCINATION_PHRASES, Glossary, classify_word
from .merge import words_from_pass
from .model import (PRIORITY_ORDER, STATUS_CLEAR, STATUS_INAUDIBLE, STATUS_POSSIBLE,
                    STATUS_REVIEW, Flag, Turn)
from .util import fmt_ts, normalize, script_of

POSSIBLE = "תמלול משוער"
LOW = "ביטחון נמוך של המנוע"


def _join(words) -> str:
    return "".join(w.text for w in words).strip()


def low_confidence_runs(probs: list[float], threshold: float, bridge: int = 1) -> list[list[int]]:
    """Index runs of low-confidence words; a gap of up to `bridge` confident words is absorbed,
    so an unclear phrase becomes one flag instead of one flag per word."""
    runs: list[list[int]] = []
    for i, p in enumerate(probs):
        if p >= threshold:
            continue
        if runs and i - runs[-1][-1] - 1 <= bridge:
            runs[-1].extend(range(runs[-1][-1] + 1, i + 1))
        else:
            runs.append([i])
    return runs


def _word_flags(ti: int, turn: Turn, glossary: Glossary, s) -> list[Flag]:
    out = []
    for wi, w in enumerate(turn.words):
        hit = classify_word(w.text)
        if hit:
            kind, priority, reason = hit
            out.append(Flag(kind, priority, w.start, w.end, w.text.strip(), reason, ti, [wi], speaker=turn.speaker))
    for run in low_confidence_runs([w.prob for w in turn.words], s.low_confidence):
        ws = [turn.words[i] for i in run]
        worst = min(w.prob for w in ws)
        label = POSSIBLE if worst < s.very_low_confidence else LOW
        out.append(Flag("low_confidence", "medium", ws[0].start, ws[-1].end, _join(ws),
                        f"{label} (ביטחון מינימלי {worst:.2f})", ti, run, speaker=turn.speaker))
    for i0, i1, term in glossary.find([w.text for w in turn.words]):
        ws = turn.words[i0:i1]
        out.append(Flag("glossary", "medium", ws[0].start, ws[-1].end, _join(ws),
                        f"שם / מונח מהרשימה: {term}", ti, list(range(i0, i1)), speaker=turn.speaker))
    return out


def _language_flags(ti: int, turn: Turn) -> list[Flag]:
    """Runs of words whose script differs from the turn's main script (code-switching)."""
    main = script_of(turn.text)
    out, run = [], []

    def close():
        if run:
            ws = [turn.words[i] for i in run]
            out.append(Flag("language", "low", ws[0].start, ws[-1].end, _join(ws),
                            "החלפת שפה בתוך המשפט", ti, list(run), speaker=turn.speaker))
            run.clear()

    for wi, w in enumerate(turn.words):
        sc = script_of(w.text)
        if sc and main and sc != main:
            run.append(wi)
        elif sc:
            close()
    close()
    return out


# Consecutive repeats needed before a loop is suspected, per phrase length. People really do say
# "לא, לא, לא" or "לפני, לפני, לפני" when upset, so short repeats alone prove nothing.
REPEAT_TIMES = {1: 5, 2: 4, 3: 3}


FOREIGN_NAME = {"ru": "רוסית", "en": "אנגלית"}


def foreign_flags(turns: list[Turn], main_pass: dict) -> list[Flag]:
    """"Listen carefully" for passages in Russian or English. Release 1 is about Hebrew: such a passage
    is written by the general model alone (the Hebrew model cannot write it and there is no second
    opinion), so it is shown but marked and never presented as reliable."""
    segments = main_pass["segments"]
    out = []
    for ti, turn in enumerate(turns):
        idx = [wi for wi, w in enumerate(turn.words)
               if 0 <= w.segment < len(segments) and segments[w.segment].get("source") == "general"]
        if not idx:
            continue
        ws = [turn.words[i] for i in idx]
        text = _join(ws)
        lang = FOREIGN_NAME.get(script_of(text), "שפה זרה")
        # what the Hebrew model had written there: shown beside the mark, never part of the text
        replaced = " ".join(filter(None, (segments[i].get("replaced", "")
                                          for i in dict.fromkeys(w.segment for w in ws))))
        out.append(Flag("foreign", "high", ws[0].start, ws[-1].end, text,
                        f"קטע ב{lang}: נכתב על ידי המודל הכללי בלבד, ללא בדיקה צולבת. יש להאזין בקפידה",
                        ti, idx, alternative=replaced, speaker=turn.speaker))
    return out


BACKUP_REASON = ("קטע קשה: המודל הראשי לא כתב כאן; הטקסט הושלם מהמודל המהיר וללא בדיקה צולבת. "
                 "להאזין בקפידה")


def backup_flags(turns: list[Turn], main_pass: dict) -> list[Flag]:
    """Phone-call mode: words inserted from the backup model because the main model skipped speech."""
    segments = main_pass["segments"]
    out = []
    for ti, turn in enumerate(turns):
        idx = [wi for wi, w in enumerate(turn.words)
               if 0 <= w.segment < len(segments) and segments[w.segment].get("source") == "backup"]
        if idx:
            ws = [turn.words[i] for i in idx]
            out.append(Flag("difficult", "high", ws[0].start, ws[-1].end, _join(ws), BACKUP_REASON, ti, idx,
                            speaker=turn.speaker))
    return out


def _repeated_ngram(tokens: list[str]) -> bool:
    for size, times in REPEAT_TIMES.items():
        for i in range(len(tokens) - size * times + 1):
            chunk = tokens[i:i + size]
            if all(tokens[i + k * size:i + (k + 1) * size] == chunk for k in range(times)):
                return True
    return False


def hallucination_segments(pass_result: dict) -> dict[int, tuple[str, str]]:
    """Engine segments that look invented: segment index -> (kind, reason).
    kind: "phrase" (known phantom phrase), "repeat" (loop-like repetition), "nospeech"."""
    out = {}
    for si, seg in enumerate(pass_result["segments"]):
        text = seg["text"].lower()
        tokens = [normalize(t) for t in seg["text"].split() if normalize(t)]
        if any(p in text for p in HALLUCINATION_PHRASES):
            out[si] = ("phrase", "ביטוי שהמנוע נוטה להמציא בזמן שקט")
        elif seg.get("compression_ratio", 0) > 2.4 or _repeated_ngram(tokens):
            out[si] = ("repeat", "טקסט חוזר, אופייני ללולאה של המנוע")
        elif seg.get("no_speech_prob", 0) > 0.6 and seg.get("avg_logprob", 0) < -1.0:
            out[si] = ("nospeech", "המנוע מעריך שכנראה לא היה כאן דיבור")
    return out


REPETITION_REASON = "חזרה בטקסט: יש להאזין; ייתכן שהדברים נאמרו בפועל"


def _hallucination_flags(turns: list[Turn], bad: dict[int, tuple[str, str]], disagreement: list[Flag],
                         cross_checked: bool) -> list[Flag]:
    """Repetition is flagged neutrally ("listen, it may really have been said"): people do repeat
    themselves. With two passes it is flagged only where the other model heard something else. Only
    phantom phrases and "probably not speech" are called possibly invented."""
    disputed = {(f.turn, w) for f in disagreement for w in f.words}
    out = []
    for ti, turn in enumerate(turns):
        for repeat in (False, True):
            idx = [wi for wi, w in enumerate(turn.words)
                   if w.segment in bad and (bad[w.segment][0] == "repeat") == repeat]
            if repeat and cross_checked:
                idx = [wi for wi in idx if (ti, wi) in disputed]
            if not idx:
                continue
            ws = [turn.words[i] for i in idx]
            kind = "repetition" if repeat else "hallucination"
            reason = REPETITION_REASON if repeat else "חשד לטקסט מומצא: " + bad[ws[0].segment][1]
            out.append(Flag(kind, "high", ws[0].start, ws[-1].end, _join(ws), reason, ti, idx,
                            speaker=turn.speaker))
    return out


def difficult_spans(main: list, check: list, regions: list, s) -> list[tuple[float, float, int, int]]:
    """Stretches with speech where one model wrote far fewer words than the other: words may have been
    skipped, or added. Returns (start, end, words in main, words in check); overlapping windows merged."""
    end = max([r[1] for r in regions] + [w.end for w in main] + [w.end for w in check], default=0.0)

    def count(ws, a, b):
        return sum(a <= (w.start + w.end) / 2 < b for w in ws)

    spans: list[list[float]] = []
    t = 0.0
    while t < end:
        a, b = t, t + s.difficult_window_s
        speech = sum(max(0.0, min(e, b) - max(st, a)) for st, e in regions)
        m, c = count(main, a, b), count(check, a, b)
        if (speech >= 0.5 * s.difficult_window_s and max(m, c) >= s.difficult_min_words
                and min(m, c) <= s.difficult_ratio * max(m, c)):
            if spans and a <= spans[-1][1]:
                spans[-1][1] = b
            else:
                spans.append([a, b])
        t += s.difficult_step_s
    return [(a, min(b, end), count(main, a, b), count(check, a, b)) for a, b in spans]


def difficult_flags(turns: list[Turn], main: list, check: list, regions: list, settings) -> list[Flag]:
    out = []
    for a, b, m, c in difficult_spans(main, check, regions, settings):
        hit = [ti for ti, t in enumerate(turns) if t.start < b and t.end > a]
        if not hit and turns:
            hit = [min(range(len(turns)), key=lambda ti: abs(turns[ti].start - a))]
        for ti in hit:
            turn = turns[ti]
            idx = [wi for wi, w in enumerate(turn.words) if a <= (w.start + w.end) / 2 < b]
            lo, hi = max(a, turn.start), min(b, turn.end)
            other = "".join(w.text for w in check if lo <= (w.start + w.end) / 2 < hi).strip()
            reason = (f"קטע קשה: בין {fmt_ts(a)} ל-{fmt_ts(b)} המעברים שונים מאוד ({m} מילים מול {c}). "
                      "ייתכן שדיבור הוחמץ או נוסף. להאזין בקפידה")
            out.append(Flag("difficult", "high", lo, max(hi, lo), _join([turn.words[i] for i in idx]),
                            reason, ti, idx, alternative=other, speaker=turn.speaker))
    return out


def _speaker_flags(ti: int, turn: Turn, s, diarized: bool) -> list[Flag]:
    if not diarized or turn.inaudible:
        return []
    out = []
    ov = [wi for wi, w in enumerate(turn.words) if w.overlap]
    if ov:
        ws = [turn.words[i] for i in ov]
        out.append(Flag("speaker", "medium", ws[0].start, ws[-1].end, _join(ws),
                        "דיבור חופף: יש לבדוק מי אמר את המילים", ti, ov, speaker=turn.speaker))
    if turn.speaker is None:
        out.append(Flag("speaker", "medium", turn.start, turn.end, turn.text,
                        "לא ניתן לקבוע את הדובר", ti, list(range(len(turn.words))), speaker=None))
    elif turn.end - turn.start < s.short_turn_s:
        out.append(Flag("speaker", "medium", turn.start, turn.end, turn.text,
                        "תור דיבור קצר מאוד: שיוך הדובר אינו אמין", ti,
                        list(range(len(turn.words))), speaker=turn.speaker))
    return out


def glued(turn: Turn, wi: int) -> bool:
    """The engine sometimes splits one written word into pieces ("3" + ",000", "ב-" + "4K"); a piece
    that does not start with a space continues the word before it."""
    return wi > 0 and not turn.words[wi].text[:1].isspace()


def merge_glued(flags: list[Flag], turns: list[Turn]) -> list[Flag]:
    """One flag for a split word instead of one per piece (otherwise "3,000" becomes two flags)."""
    out: list[Flag] = []
    for f in sorted(flags, key=lambda f: (f.turn, f.kind, f.words[:1] or [-1])):
        p = out[-1] if out else None
        if (p and f.words and p.words and p.turn == f.turn and p.kind == f.kind and p.reason == f.reason
                and f.words[0] == p.words[-1] + 1 and glued(turns[f.turn], f.words[0])):
            p.words += [w for w in f.words if w not in p.words]
            p.end = max(p.end, f.end)
            p.text = "".join(turns[p.turn].words[w].text for w in p.words).strip()
        else:
            out.append(f)
    return out


def raise_critical_disagreements(flags: list[Flag]) -> None:
    """A disagreement touching a high-priority word (לא/לו, negation, number, date) or a listed name
    becomes high priority."""
    critical = {(f.turn, w) for f in flags
                if (f.priority == "high" and f.kind != "disagreement") or f.kind == "glossary" for w in f.words}
    for f in flags:
        if f.kind == "disagreement":
            alt_hit = any((c := classify_word(t)) and c[1] == "high" for t in f.alternative.split())
            if alt_hit or any((f.turn, w) in critical for w in f.words):
                f.priority = "high"


def build_flags(turns: list[Turn], main_pass: dict, disagreement_flags: list[Flag], glossary: Glossary,
                settings, diarized: bool, cross_checked: bool = False, check_words: list | None = None,
                regions: list | None = None) -> list[Flag]:
    flags: list[Flag] = []
    for ti, turn in enumerate(turns):
        if turn.inaudible:
            flags.append(Flag("inaudible", "medium", turn.start, turn.end, "",
                              "זוהה דיבור אך לא ניתן היה לתמלל", ti, speaker=turn.speaker))
            continue
        flags += _word_flags(ti, turn, glossary, settings)
        flags += _language_flags(ti, turn)
        flags += _speaker_flags(ti, turn, settings, diarized)
    flags += _hallucination_flags(turns, hallucination_segments(main_pass), disagreement_flags, cross_checked)
    flags += disagreement_flags
    flags += foreign_flags(turns, main_pass)
    flags += backup_flags(turns, main_pass)
    if check_words is not None and regions:
        flags += difficult_flags(turns, words_from_pass(main_pass), check_words, regions, settings)
    flags = merge_glued(flags, turns)
    raise_critical_disagreements(flags)
    flags.sort(key=lambda f: (f.start, PRIORITY_ORDER[f.priority], f.kind))
    for i, f in enumerate(flags, 1):
        f.id = i
    set_statuses(turns, flags)
    return flags


def set_statuses(turns: list[Turn], flags: list[Flag]) -> None:
    by_turn: dict[int, list[Flag]] = {}
    for f in flags:
        by_turn.setdefault(f.turn, []).append(f)
    for ti, turn in enumerate(turns):
        fs = by_turn.get(ti, [])
        if turn.inaudible:
            turn.status = STATUS_INAUDIBLE
        elif any(f.kind == "hallucination" or f.reason.startswith(POSSIBLE) for f in fs):
            turn.status = STATUS_POSSIBLE
        elif any(f.priority in ("high", "medium") for f in fs):
            turn.status = STATUS_REVIEW
        else:
            turn.status = STATUS_CLEAR


def flag_label(f: Flag) -> str:
    return f"#{f.id} [{fmt_ts(f.start)}]"
