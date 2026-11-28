"""Word lists behind the review flags.

A match means "a transcription error here could change the meaning", never anything about what
the speaker meant. Lists are deliberately broad: a false alarm costs a few seconds of listening,
a missed negation can reverse a statement.
"""

from pathlib import Path

from .util import normalize

HEB_PREFIXES = "ובכלמשה"


def hebrew_stems(word: str, max_prefix: int = 3) -> set[str]:
    """The word plus the forms left after removing up to max_prefix one-letter Hebrew prefixes.
    Stems shorter than three letters are not produced (שעה must not become עה)."""
    out = {word}
    cur = word
    for _ in range(max_prefix):
        if len(cur) > 3 and cur[0] in HEB_PREFIXES:
            cur = cur[1:]
            out.add(cur)
        else:
            break
    return out


def _with_prefixes(words: set[str], prefixes=("", "ו", "ש", "וש", "כש", "וכש")) -> frozenset[str]:
    return frozenset(p + w for w in words for p in prefixes)


# --- Sound-alike words: identical in speech, different in meaning. Exact forms only (no prefix
# stripping), otherwise מלא "full" would match לא.
# form -> (priority, reason). Only לא/לו is high: the others are frequent and would bury it.
HOMOPHONES: dict[str, tuple[str, str]] = {}
for _group, _priority, _why, _prefixes in (
    (("לא", "לו"), "high", 'לא ("לא/אין") ו-לו ("אליו/שלו") נשמעים זהה', ("", "ו", "ש", "וש", "כש", "וכש")),
    (("אם", "עם"), "medium", "אם ו-עם נשמעים זהה", ("", "ו", "ש", "וש", "כש")),
    # only ו: with ש, שאל would be "asked"
    (("אל", "על"), "medium", "אל ו-על נשמעים דומה", ("", "ו")),
    (("не", "ни"), "medium", "ברוסית не ו-ни מתבלבלים בקלות", ("",)),
):
    for _form in _with_prefixes(set(_group), _prefixes):
        HOMOPHONES[_form] = (_priority, _why)

# --- Negations (exact forms; prefixes ו/ש only, since e.g. שאל "asked" contains אל).
NEGATIONS = _with_prefixes({
    "אין", "אינני", "איני", "אינו", "אינה", "אינם", "אינן", "אינך", "אינכם", "אינכן",
    "בלי", "אף", "לעולם", "מעולם", "שום", "אסור", "לאו", "ללא", "בל",
}) | frozenset({
    "нет", "никогда", "ничего", "нельзя", "никто", "нигде", "никак", "ничем", "никому", "без", "нету",
})

# --- Numbers and money (Hebrew forms are matched after prefix stripping).
HEB_NUMBERS = frozenset({
    "אפס", "אחד", "אחת", "שניים", "שתיים", "שני", "שתי", "שלוש", "שלושה", "שלושת", "ארבע",
    "ארבעה", "ארבעת", "חמש", "חמישה", "חמשת", "שש", "שישה", "ששת", "שבע", "שבעה", "שבעת",
    "שמונה", "שמונת", "תשע", "תשעה", "תשעת", "עשר", "עשרה", "עשרת", "עשרים", "שלושים",
    "ארבעים", "חמישים", "שישים", "שבעים", "שמונים", "תשעים", "מאה", "מאות", "מאתיים", "אלף",
    "אלפים", "אלפיים", "מיליון", "מיליונים", "מיליארד", "חצי", "רבע", "אחוז", "אחוזים",
    "שקל", "שקלים", 'ש"ח', "דולר", "דולרים", "יורו", "אגורות", "אגורה",
})
RU_NUMBERS = frozenset({
    "ноль", "один", "одна", "одно", "одну", "два", "две", "три", "четыре", "пять", "шесть",
    "семь", "восемь", "девять", "десять", "одиннадцать", "двенадцать", "пятнадцать", "двадцать",
    "тридцать", "сорок", "пятьдесят", "шестьдесят", "семьдесят", "восемьдесят", "девяносто",
    "сто", "двести", "триста", "четыреста", "пятьсот", "полтора", "полторы", "половина",
    "половину", "евро",
})
RU_NUMBER_STEMS = ("тысяч", "миллион", "миллиард", "процент", "шекел", "доллар", "рубл", "сотн")
CURRENCY_SYMBOLS = "₪$€"

# --- Dates and times.
HEB_DATETIME = frozenset({
    "היום", "מחר", "אתמול", "מחרתיים", "שלשום", "שעה", "שעות", "דקה", "דקות", "שבוע",
    "שבועות", "שבועיים", "חודש", "חודשים", "חודשיים", "שנה", "שנים", "שנתיים", "ראשון",
    "שלישי", "רביעי", "חמישי", "שישי", "שבת", "בוקר", "ערב", "לילה", "צהריים", "ינואר",
    "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר",
    "דצמבר", "תאריך",
})
RU_DATETIME = frozenset({
    "сегодня", "завтра", "вчера", "послезавтра", "позавчера", "утром", "вечером", "ночью",
    "днём", "днем", "понедельник", "вторник", "среда", "среду", "четверг", "пятница", "пятницу",
    "суббота", "субботу", "воскресенье",
})
RU_DATETIME_STEMS = ("час", "минут", "недел", "месяц", "январ", "феврал", "март", "апрел",
                     "мая", "июн", "июл", "август", "сентябр", "октябр", "ноябр", "декабр")

# --- Money, legal and commitment vocabulary (typical for family-law calls). Medium priority.
HEB_KEY_TERMS = frozenset({
    "כסף", "תשלום", "תשלומים", "לשלם", "שילמתי", "אשלם", "מזונות", "חוב", "חובות", "הלוואה",
    "העברה", "להעביר", "העברתי", "אעביר", "חשבון", "בנק", "צ'ק", "עורך", 'עו"ד', "משפט",
    "משטרה", "תלונה", "תביעה", "הסכם", "חוזה", "גירושין", "גט", "משמורת", "הסדרי", "מבטיח",
    "מבטיחה", "הבטחתי", "מתחייב", "מתחייבת", "חתמתי", "לחתום", "דירה", "רכב", "ילדים",
})
RU_KEY_TERMS = frozenset({
    "деньги", "денег", "алименты", "алиментов", "долг", "перевод", "перевёл", "перевел",
    "переведу", "счёт", "счет", "банк", "адвокат", "суд", "полиция", "полицию", "заявление",
    "договор", "развод", "обещаю", "обещал", "обещала", "подписал", "подписала", "квартира",
    "машина", "дети", "детей",
})

# --- Phrases Whisper is known to invent over silence or noise.
HALLUCINATION_PHRASES = (
    "תודה שצפיתם", "תודה רבה שצפיתם", "כתוביות", "תורגם על ידי", "הירשמו לערוץ",
    "субтитры", "продолжение следует", "редактор субтитров", "спасибо за просмотр",
    "подписывайтесь на канал", "thanks for watching", "subtitles by",
)


def has_digit(word: str) -> bool:
    return any(ch.isdigit() for ch in word) or any(ch in word for ch in CURRENCY_SYMBOLS)


def classify_word(raw: str) -> tuple[str, str, str] | None:
    """(kind, priority, reason) for the highest-risk category a single word falls into, or None."""
    w = normalize(raw)
    if not w and not has_digit(raw):
        return None
    if w in HOMOPHONES:
        priority, reason = HOMOPHONES[w]
        return "homophone", priority, reason
    if w in NEGATIONS:
        return "negation", "high", "שלילה: החמצה של מילה אחת הופכת את המשמעות"
    if has_digit(raw):
        return "number", "high", "מספר או סכום"
    stems = hebrew_stems(w)
    if stems & HEB_NUMBERS or w in RU_NUMBERS or w.startswith(RU_NUMBER_STEMS):
        return "number", "high", "מספר או סכום"
    if stems & HEB_DATETIME or w in RU_DATETIME or w.startswith(RU_DATETIME_STEMS):
        return "datetime", "high", "תאריך או שעה"
    if stems & HEB_KEY_TERMS or w in RU_KEY_TERMS:
        return "key_term", "medium", "מונח כספי / משפטי / התחייבות"
    return None


class Glossary:
    """User terms (names, places, companies). One term per line, '#' starts a comment.

    Several spellings of the same term may share a line separated by '|', e.g.
        ג'יין דו | Джейн Доу | Jane Doe
    """

    def __init__(self, entries: list[list[str]] | None = None):
        # each entry: list of spellings; each spelling: tuple of normalized tokens
        self.entries: list[list[tuple[str, ...]]] = []
        for spellings in entries or []:
            toks = [tuple(normalize(t) for t in s.split() if normalize(t)) for s in spellings]
            toks = [t for t in toks if t]
            if toks:
                self.entries.append(toks)

    @classmethod
    def load(cls, path: str | Path | None) -> "Glossary":
        if not path or not Path(path).is_file():
            return cls()
        entries = []
        for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
            line = line.split("#", 1)[0].strip()
            if line:
                entries.append([s.strip() for s in line.split("|") if s.strip()])
        return cls(entries)

    def find(self, words: list[str]) -> list[tuple[int, int, str]]:
        """(first index, end index exclusive, matched spelling) for every occurrence in words."""
        norm = [normalize(w) for w in words]
        hits = []
        for spellings in self.entries:
            for toks in spellings:
                n = len(toks)
                for i in range(len(norm) - n + 1):
                    first_ok = toks[0] in hebrew_stems(norm[i]) or toks[0] == norm[i]
                    if first_ok and tuple(norm[i + 1:i + n]) == toks[1:]:
                        hits.append((i, i + n, " ".join(toks)))
        return hits

    def __len__(self) -> int:
        return len(self.entries)
