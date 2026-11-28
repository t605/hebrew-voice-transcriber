"""Where the two independent passes heard different words."""

from difflib import SequenceMatcher

from .model import Flag, Turn, Word
from .util import normalize, script_of

DIFFERENT = "שני המעברים שמעו מילים שונות"
RUSSIAN_HEARD = "המודל הכללי שמע כאן רוסית; ייתכן שהטקסט העברי הוא תעתיק"
NOTHING_HEARD = "המעבר השני לא שמע כאן דבר"
EXTRA_WORDS = "המעבר השני שמע כאן מילים שאינן בטקסט הראשי"


def _nearest_turn(t: float, turns: list[Turn]) -> int:
    best, best_d = -1, float("inf")
    for i, turn in enumerate(turns):
        if turn.inaudible:
            continue
        d = 0.0 if turn.start <= t <= turn.end else min(abs(t - turn.start), abs(t - turn.end))
        if d < best_d:
            best, best_d = i, d
    return best


def distribute(check_words: list[Word], turns: list[Turn]) -> list[list[Word]]:
    """Give every word of the check pass to the main-pass turn closest in time."""
    buckets: list[list[Word]] = [[] for _ in turns]
    for w in check_words:
        i = _nearest_turn((w.start + w.end) / 2, turns)
        if i >= 0:
            buckets[i].append(w)
    return buckets


def disagreements(turns: list[Turn], check_words: list[Word], check_language: str | None) -> list[Flag]:
    """One flag per differing stretch. check_language='he' means the check pass was forced to
    Hebrew, so it is not used to judge Cyrillic text in the main pass."""
    flags = []
    for ti, (turn, alt_words) in enumerate(zip(turns, distribute(check_words, turns))):
        if turn.inaudible:
            continue
        main = [normalize(w.text) for w in turn.words]
        alt = [normalize(w.text) for w in alt_words]
        sm = SequenceMatcher(a=main, b=alt, autojunk=False)
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal":
                continue
            main_txt = "".join(w.text for w in turn.words[i1:i2]).strip()
            alt_txt = "".join(w.text for w in alt_words[j1:j2]).strip()
            if check_language == "he" and main_txt and script_of(main_txt) == "ru":
                continue
            if i1 == i2:
                # the check pass heard words the main pass does not have
                if not alt_txt:
                    continue
                anchor = turn.words[min(i1, len(turn.words) - 1)]
                flags.append(Flag(kind="disagreement", priority="medium", start=alt_words[j1].start,
                                  end=alt_words[j2 - 1].end, text="", alternative=alt_txt, turn=ti,
                                  words=[min(i1, len(turn.words) - 1)],
                                  reason=EXTRA_WORDS, speaker=anchor.speaker))
                continue
            reason = DIFFERENT
            if alt_txt and script_of(alt_txt) == "ru" and script_of(main_txt) == "he":
                reason = RUSSIAN_HEARD
            elif not alt_txt:
                reason = NOTHING_HEARD
            flags.append(Flag(kind="disagreement", priority="medium", start=turn.words[i1].start,
                              end=turn.words[i2 - 1].end, text=main_txt, alternative=alt_txt, turn=ti,
                              words=list(range(i1, i2)), reason=reason, speaker=turn.speaker))
    return flags
