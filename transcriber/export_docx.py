"""Word export. The transcript text is written exactly as stored; flags are shading + numbers only."""

from collections import Counter
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from . import __version__
from .compare import RUSSIAN_HEARD
from .model import PRIORITY_ORDER, Flag, Transcript
from .util import HEBREW_RUN, atomic_save, fmt_range, fmt_ts, free_path, is_hebrew_line, script_of

FONT = "Arial"  # covers Hebrew, Cyrillic and Latin
SHADE = {"high": "FFB3B3", "medium": "FFD699", "low": "FFF59D"}
PRIORITY = {"high": "גבוהה", "medium": "בינונית", "low": "נמוכה"}
STATUS = {"clear": "ברור", "requires_review": "דורש בדיקה",
          "possible_transcription": "תמלול משוער", "inaudible": "לא נשמע"}
KIND = {
    "homophone": "מילה דומה בצליל", "negation": "שלילה", "number": "מספר / סכום",
    "datetime": "תאריך / שעה", "key_term": "מונח כספי / משפטי", "glossary": "שם / מונח מהרשימה",
    "low_confidence": "ביטחון נמוך", "disagreement": "אי-התאמה בין המעברים", "language": "החלפת שפה",
    "speaker": "שיוך דובר", "hallucination": "חשד לטקסט מומצא", "inaudible": "לא נשמע",
    "foreign": "שפה זרה: להאזין בקפידה",
    "difficult": "קטע קשה: להאזין בקפידה", "repetition": "חזרה בטקסט",
}
UNCLEAR_KINDS = {"low_confidence", "disagreement", "hallucination", "inaudible", "speaker", "foreign",
                 "difficult", "repetition"}
LANG_NAME = {"he": "עברית", "ru": "רוסית", "en": "אנגלית", "": "-"}


# ---------------------------------------------------------------- low-level helpers
# Word rejects files whose property elements are out of schema order, so insert by this order.
_RPR_ORDER = ["rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike", "dstrike",
              "outline", "shadow", "emboss", "imprint", "noProof", "snapToGrid", "vanish", "webHidden",
              "color", "spacing", "w", "kern", "position", "sz", "szCs", "highlight", "u", "effect",
              "bdr", "shd", "fitText", "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout"]
_PPR_ORDER = ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr",
              "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap",
              "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd",
              "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc",
              "textDirection", "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle",
              "rPr", "sectPr", "pPrChange"]


def _put(parent, tag: str, order: list[str], **attrs):
    """Replace-or-insert child w:<tag> at its schema position."""
    for old in parent.findall(qn(f"w:{tag}")):
        parent.remove(old)
    el = OxmlElement(f"w:{tag}")
    for k, v in attrs.items():
        el.set(qn(f"w:{k}"), v)
    rank = order.index(tag)
    for i, child in enumerate(parent):
        name = child.tag.split("}")[-1]
        if name in order and order.index(name) > rank:
            parent.insert(i, el)
            return el
    parent.append(el)
    return el


def _set_rtl(paragraph, rtl: bool) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    for old in ppr.findall(qn("w:bidi")):
        ppr.remove(old)
    # Always explicit: Word set up for Hebrew shows paragraphs without a direction as right-to-left.
    if rtl:
        _put(ppr, "bidi", _PPR_ORDER)
    else:
        _put(ppr, "bidi", _PPR_ORDER, val="0")


def _run(paragraph, text: str, *, bold=False, italic=False, size=11, color=None, shade=None,
         superscript=False, rtl=None):
    """rtl=None: decide from the text. rtl=True forces right-to-left ordering for a run of Latin text,
    digits or brackets inside a Hebrew paragraph (Word ignores Unicode direction marks for this)."""
    run = paragraph.add_run(text)
    run.bold, run.italic = bold, italic
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.superscript = superscript
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    rpr = run._r.get_or_add_rPr()
    _put(rpr, "rFonts", _RPR_ORDER, ascii=FONT, hAnsi=FONT, cs=FONT)
    _put(rpr, "szCs", _RPR_ORDER, val=str(int(size * 2)))  # size of Hebrew (complex-script) text
    if bold:
        _put(rpr, "bCs", _RPR_ORDER)
    if italic:
        _put(rpr, "iCs", _RPR_ORDER)
    if shade:
        _put(rpr, "shd", _RPR_ORDER, val="clear", color="auto", fill=shade)
    if rtl or (rtl is None and script_of(text) == "he"):
        _put(rpr, "rtl", _RPR_ORDER)
    return run


_TBLPR_ORDER = ["tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize",
                "tblStyleColBandSize", "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders", "shd",
                "tblLayout", "tblCellMar", "tblLook"]


def _para(doc, text: str, style=None, **kw):
    p = doc.add_paragraph(style=style)
    _set_rtl(p, is_hebrew_line(text))
    _run(p, text, **kw)
    return p


def _heading(doc, text: str, level: int):
    h = doc.add_heading("", level=level)
    _set_rtl(h, True)
    run = h.add_run(text)
    rpr = run._r.get_or_add_rPr()
    _put(rpr, "rFonts", _RPR_ORDER, cs=FONT)
    _put(rpr, "rtl", _RPR_ORDER)
    return h


def _cell(cell, text: str, bold=False, size=9, shade=None, rtl=None):
    """rtl=True for the tool's own Hebrew sentences, which stay right-to-left even when they quote a long
    Russian or English text."""
    p = cell.paragraphs[0]
    _set_rtl(p, is_hebrew_line(text) if rtl is None else rtl)
    _run(p, text, bold=bold, size=size, shade=shade)


def _name_cell(cell, name: str):
    """A file name is read left to right, with only its Hebrew words right to left. Otherwise Word shows
    the time before the date in "<Hebrew>_<date>_<time>"."""
    p = cell.paragraphs[0]
    _set_rtl(p, False)
    for i, piece in enumerate(HEBREW_RUN.split(name)):
        if piece:
            _run(p, piece, size=9, rtl=bool(i % 2))


def _new_table(doc, rows: int, cols: int):
    table = doc.add_table(rows=rows, cols=cols)
    table.style = "Table Grid"
    _put(table._tbl.tblPr, "bidiVisual", _TBLPR_ORDER)  # first column on the right
    return table


def _table(doc, headers: list[str], rows: list[list[str]], shades: list[str | None] | None = None,
           hebrew: tuple[int, ...] = ()):
    table = _new_table(doc, 1, len(headers))
    for c, h in zip(table.rows[0].cells, headers):
        _cell(c, h, bold=True)
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))  # repeated on every page
    for i, row in enumerate(rows):
        cells = table.add_row().cells
        for j, (c, v) in enumerate(zip(cells, row)):
            _cell(c, v, shade=(shades[i] if shades and j == 0 else None), rtl=True if j in hebrew else None)
    return table


def _landscape(doc):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width
    return sec


def _source_note(m: dict) -> str:
    ru = m.get("foreign_from_general_s", m.get("russian_from_general_s"))   # older files: Russian only
    filled = m.get("backup_filled_s")
    if filled is not None:
        text = ("שיחת טלפון: עברית מהמודל הגדול; קטעים שבהם לא כתב דבר הושלמו מהמודל המהיר "
                f"({filled:.0f} שניות, מסומנים 'להאזין בקפידה')")
        if ru:
            text += f". קטעים ברוסית או באנגלית ({ru:.0f} שניות): המודל הכללי"
        return text
    if ru is None:
        return "המעבר הראשון" if len(m.get("passes", [])) != 1 else "מעבר יחיד"
    if not ru:
        return "המודל העברי (לא זוהו קטעים ברוסית או באנגלית)"
    return (f"עברית: המודל העברי. קטעים ברוסית או באנגלית ({ru:.0f} שניות): המודל הכללי, "
            "ללא בדיקה צולבת, ומסומנים 'להאזין בקפידה'")


def _speaker_rows(tr: Transcript) -> list[tuple[str, str]]:
    m = tr.meta
    if m.get("num_speakers") == 1:
        given = ", ".join(tr.speaker_names.values())
        if not given:
            names = "תווית ניטרלית (דובר 1)"
        elif m.get("speaker_names_source") == "settings":
            names = "נקבע בהגדרות: " + given
        else:
            names = "הוקצו ידנית על ידי המשתמש: " + given
        return [("הפרדת דוברים", "לא בוצעה: לפי ההגדרות יש דובר אחד בהקלטה"), ("שמות הדוברים", names)]
    named = any(tr.speaker_names.values())
    return [("הפרדת דוברים", (m.get("diarization") or {}).get("model", "לא בוצעה")),
            ("שמות הדוברים", "הוקצו ידנית על ידי המשתמש" if named else "תוויות ניטרליות (דובר 1, דובר 2 ...)")]


# "clean" highlighting colours only the places where the words themselves may be wrong
UNCERTAIN_KINDS = {"low_confidence", "disagreement", "hallucination", "inaudible", "speaker", "foreign",
                   "difficult", "repetition"}
LINE_TAG_KINDS = ("foreign", "difficult")   # one red tag per line instead of colour on every word
HIGHLIGHT_NOTE = {
    "legal": "סקירה משפטית: מסומנים הסוגים האלה: מילים דומות בצליל, שלילות, מספרים וסכומים, תאריכים "
             "ושעות, מונחים כספיים ומשפטיים, שמות מהרשימה, ביטחון נמוך, אי-התאמה בין המעברים, החלפת שפה, "
             "וכן קטעים שבהם שיוך הדובר, השפה או הטקסט עצמו אינם ודאיים. גם מילים שאינן מסומנות עלולות "
             "להיות שגויות",
    "clean": "קריאה נקייה: מסומנים בטקסט רק מקומות לא ודאיים; כל הסימונים מופיעים בדוח האימות",
}


def shown_flags(tr: Transcript, highlight: str) -> list[Flag]:
    return list(tr.flags) if highlight == "legal" else [f for f in tr.flags if f.kind in UNCERTAIN_KINDS]


# shown in red under the title when something is wrong with the recording itself
WARNING_HE = {
    "damaged": "מפענח הקול דיווח על שגיאות: ייתכן שהקובץ פגום וחלק מהדיבור חסר.",
    "short": "פוענח פחות קול מהאורך הרשום בקובץ: ייתכן שחלק מההקלטה חסר.",
    "longer": "נקרא יותר קול מהאורך הרשום בקובץ: ייתכן שמדובר בהקלטות מחוברות, והזמנים בתוכנת ההשמעה עשויים להיות שונים.",
    "ogg": "מבנה הקובץ אינו שלם: ייתכן שחלק מההקלטה חסר או לא נקרא.",
    "streams": "בקובץ כמה ערוצי קול: תומלל רק הראשון.",
    "source_changed": "קובץ המקור השתנה בזמן העיבוד: טביעת האצבע שבמסמך היא של הקובץ לפני השינוי.",
}
COMPARE_LENGTH = "יש להשוות את משך ההקלטה ואת הזמנים עם מה שמוצג בתוכנת השמעה במחשב."
OTHER_TRACKS = "יש להאזין גם לשאר הערוצים בתוכנת השמעה: דיבור שנמצא רק בהם חסר בתמליל."


def _warnings(doc, m: dict) -> None:
    codes = list(dict.fromkeys(w["code"] for w in m.get("audio_warnings") or []))
    if m.get("source_changed"):
        codes.append("source_changed")
    for code in codes:
        text = "אזהרה: " + WARNING_HE.get(code, WARNING_HE["damaged"])
        if code != "source_changed":
            text += " " + (OTHER_TRACKS if code == "streams" else COMPARE_LENGTH)
        _para(doc, text, bold=True, size=11, color="C00000")


# ---------------------------------------------------------------- document parts
def _header(doc, tr: Transcript, highlight: str) -> None:
    m = tr.meta
    _heading(doc, "תמליל הקלטה — תמליל עבודה", 0)
    _para(doc, "תמליל עבודה שהופק אוטומטית. יש לאמת אותו מול ההקלטה המקורית, שהיא המקור המחייב. "
               "אין זה תמליל מאושר.", italic=True, size=10, color="C00000")
    _warnings(doc, m)
    passes = ", ".join(f"{x['pass']}: {x['model']} ({x['options']['language'] or 'auto'})"
                       for x in m.get("passes", []))
    rows = [
        ("קובץ מקור", m.get("source_file", "")),
        ("SHA-256 של קובץ המקור", m.get("sha256", "")),
        ("גודל / שינוי אחרון", f"{m.get('size_bytes', 0):,} bytes / {m.get('modified', '')}"),
        ("מועד ההקלטה (משם הקובץ, לא מאומת)", m.get("call_time_from_filename") or "-"),
        ("משך", fmt_ts(m.get("duration_s", 0))),
        ("מועד העיבוד", m.get("started", "")),
        ("מעברי זיהוי דיבור", passes or "-"),
        ("מקור הטקסט", _source_note(m)),
        *_speaker_rows(tr),
        ("סימון בטקסט", HIGHLIGHT_NOTE[highlight] if len(m.get("passes", [])) != 1
         else HIGHLIGHT_NOTE[highlight].replace(", אי-התאמה בין המעברים", "")),
        ("גרסת הכלי", f"{__version__} ({datetime.now():%Y-%m-%d %H:%M})"),
    ]
    t = _new_table(doc, 0, 2)
    for k, v in rows:
        c = t.add_row().cells
        _cell(c[0], k, bold=True)
        if k == "קובץ מקור":
            _name_cell(c[1], str(v))
        else:
            _cell(c[1], str(v))

    counts = Counter(f.priority for f in tr.flags)
    p = doc.add_paragraph()
    _set_rtl(p, True)
    _run(p, f"סימוני בדיקה: {len(tr.flags)} — גבוהה {counts['high']}, בינונית {counts['medium']}, "
            f"נמוכה {counts['low']}.  ", bold=True, rtl=True)
    for pri in ("high", "medium", "low"):
        _run(p, f" {PRIORITY[pri]} ", shade=SHADE[pri])
        _run(p, " ", rtl=True)
    note = "מספרי הסימון מופיעים אחרי המילים המסומנות, כך: [n]. כוכבית אחרי מספר (*) פירושה עדיפות " \
           "גבוהה. סימון פירושו 'יש להאזין כאן', ואינו קביעה לגבי כוונת הדובר."
    if highlight == "clean":
        note += " בתצוגה זו מסומנים בטקסט רק מקומות לא ודאיים; מספרים, שלילות ומילים דומות בצליל מופיעים בדוח האימות (סעיף 4)."
    _para(doc, note, size=9, italic=True)


def _word_end(turn, wi: int) -> int:
    """Last piece of the written word that starts at wi (pieces without a leading space belong to it),
    so a flag number never lands inside "3,000"."""
    while wi + 1 < len(turn.words) and not turn.words[wi + 1].text[:1].isspace():
        wi += 1
    return wi


def _transcript(doc, tr: Transcript, highlight: str) -> None:
    _heading(doc, "1. תמלול אוטומטי (כפי שהפיק מנוע הזיהוי, ללא עריכה)", 1)
    by_word: dict[tuple[int, int], list[Flag]] = {}
    ends: dict[tuple[int, int], list[int]] = {}
    turn_level: dict[int, list[Flag]] = {}
    shown = shown_flags(tr, highlight)
    line_tags: dict[int, dict[str, list[int]]] = {}
    for f in shown:
        if f.kind in LINE_TAG_KINDS:
            line_tags.setdefault(f.turn, {}).setdefault(f.kind, []).append(f.id)
            continue
        if not f.words:
            turn_level.setdefault(f.turn, []).append(f)
            continue
        for w in f.words:
            by_word.setdefault((f.turn, w), []).append(f)
        key = (f.turn, _word_end(tr.turns[f.turn], f.words[-1]))
        if f.id not in ends.setdefault(key, []):
            ends[key].append(f.id)
    shown_turns = {f.turn for f in shown}
    high = {f.id for f in shown if f.priority == "high"}

    def numbers(ids) -> str:  # a star marks high priority for readers who cannot see the colour
        # each number in its own brackets: in "[1,2*]" the star was shown beside number 1
        return "".join(f"[{i}*]" if i in high else f"[{i}]" for i in ids)

    for ti, turn in enumerate(tr.turns):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        rtl = is_hebrew_line(turn.text)
        _set_rtl(p, rtl)
        # In a Hebrew paragraph the timestamp, name, flag numbers and status are marked right-to-left
        # so Word keeps them in reading order instead of grouping them into one left-to-right block.
        side = True if rtl else None
        name = tr.display_name(turn.speaker)
        _run(p, f"[{fmt_ts(turn.start)}] ", color="666666", size=10, rtl=side)
        _run(p, f"{name}:", bold=True, rtl=side)
        _run(p, " ", rtl=side)
        for kind in LINE_TAG_KINDS:
            if kind not in line_tags.get(ti, {}):
                continue
            label = "קטע קשה" if kind == "difficult" else \
                {"ru": "רוסית", "en": "אנגלית"}.get(script_of(turn.text), "שפה זרה")
            _run(p, f"{label}: להאזין בקפידה", bold=True, shade=SHADE["high"], rtl=side)   # no brackets: they flip
            _run(p, numbers(line_tags[ti][kind]), superscript=True, size=10, color="C00000", rtl=side)
            _run(p, " ", rtl=side)
        if turn.inaudible:
            ids = [f.id for f in turn_level.get(ti, [])]
            _run(p, f"[לא נשמע {fmt_range(turn.start, turn.end)}]", italic=True,
                 shade=SHADE["medium"], rtl=side)
            if ids:
                _run(p, numbers(ids), superscript=True, size=10, color="C00000", rtl=side)
            continue
        for wi, w in enumerate(turn.words):
            fl = by_word.get((ti, wi), [])
            shade = SHADE[min((f.priority for f in fl), key=PRIORITY_ORDER.get)] if fl else None
            _run(p, w.text if wi else w.text.lstrip(), shade=shade)
            if (ti, wi) in ends:
                # the number follows the direction of its word, so it never splits a Russian phrase
                _run(p, numbers(ends[(ti, wi)]), superscript=True, size=10,
                     color="C00000", rtl=rtl and script_of(w.text) != "ru" and script_of(w.text) != "en")
        # in clean reading, a line only gets a status when something in it is actually uncertain
        if turn.status != "clear" and (highlight == "legal" or ti in shown_turns):
            _run(p, f"  ({STATUS[turn.status]})", italic=True, size=9.5, color="595959", rtl=side)


# whose words the "alternative" of a flag are; by default the second pass
ALTERNATIVE_FROM = {"foreign": "המודל העברי כתב (לא בטקסט)"}


def _flag_row(tr: Transcript, f: Flag) -> list[str]:
    return [str(f.id), fmt_ts(f.start), tr.display_name(f.speaker)]


def _unclear(doc, tr: Transcript) -> None:
    _heading(doc, "2. קטעים לא ברורים או דו-משמעיים", 1)
    fl = [f for f in tr.flags if f.kind in UNCLEAR_KINDS]
    if not fl:
        _para(doc, "הכלי לא איתר קטעים כאלה. עדיין יש לאמת את התמליל כולו.")
        return
    rows = [_flag_row(tr, f) + [PRIORITY[f.priority], LANG_NAME[script_of(f.text or f.alternative)],
                                f.text or "-", f.alternative or "-", f.reason] for f in fl]
    _table(doc, ["#", "זמן", "דובר", "עדיפות", "שפה", "כפי שתומלל", "חלופה אפשרית", "סיבה"],
           rows, [SHADE[f.priority] for f in fl], hebrew=(7,))


def _languages(doc, tr: Transcript) -> None:
    _heading(doc, "3. סיכום שפות", 1)
    total: Counter = Counter()
    per_speaker: dict[str, Counter] = {}
    for t in tr.turns:
        for w in t.words:
            sc = script_of(w.text)
            if sc:
                total[sc] += 1
                per_speaker.setdefault(tr.display_name(t.speaker), Counter())[sc] += 1
    n = sum(total.values()) or 1
    _para(doc, "מילים לפי כתב: " + ", ".join(
        f"{LANG_NAME[k]} {v} ({100 * v / n:.0f}%)" for k, v in total.most_common()))
    for name, c in per_speaker.items():
        _para(doc, f"{name}: " + ", ".join(f"{LANG_NAME[k]} {v}" for k, v in c.most_common()),
              style="List Bullet")
    sw = [f for f in tr.flags if f.kind in ("language", "foreign")
          or (f.kind == "disagreement" and f.reason == RUSSIAN_HEARD)]
    names = [p.get("pass") for p in tr.meta.get("passes", [])]
    if len(names) < 2:
        how = "בהרצה זו נעשה מעבר אחד בלבד, ולכן מקומות כאלה אינם מסומנים."
    elif "backup" in names:  # phone call: the comparison is between two Hebrew models
        how = ("בסוג הקלטה זה ההשוואה היא בין שני מודלים לעברית, ולכן מקומות כאלה אינם מסומנים; מסומנים רק "
               "משפטים שהמודל הכללי כתב ברוסית או באנגלית.")
    else:
        how = "מקומות כאלה מפורטים להלן כאשר שני המעברים אינם מסכימים."
    _para(doc, "השפה נקבעת לפי הכתב שבו נכתבה כל מילה. מילים רוסיות שנאמרו בתוך משפט עברי עלולות "
               "להיכתב באותיות עבריות על ידי המודל העברי; " + how)
    if tr.meta.get("foreign_from_general_s", tr.meta.get("russian_from_general_s")) is not None:
        _para(doc, "הכלי מיועד לעברית. משפטים ברוסית או באנגלית נלקחו מהמודל הכללי, כי המודל העברי כותב "
                   "דיבור כזה באותיות עבריות חסרות משמעות. לקטעים אלה אין בדיקה צולבת של מודל שני והם "
                   "מסומנים 'להאזין בקפידה': אין להסתמך עליהם ללא האזנה.")
    if sw:
        _table(doc, ["#", "זמן", "דובר", "טקסט", "גרסה אחרת", "הערה"],
               [_flag_row(tr, f) + [f.text or "-", f.alternative or "-", f.reason] for f in sw], hebrew=(5,))


def _verification(doc, tr: Transcript) -> None:
    _heading(doc, "4. דוח אימות", 1)
    _para(doc, "כל הסימונים, החשובים ביותר תחילה. יש להאזין לכל סימון בזמן המצוין ולרשום את התוצאה "
               "בעמודה האחרונה. תיקונים נרשמים כאן בלבד, ולעולם לא בסעיף 1.")
    fl = sorted(tr.flags, key=lambda f: (PRIORITY_ORDER[f.priority], f.start))
    rows = [[str(f.id), PRIORITY[f.priority], fmt_ts(f.start), tr.display_name(f.speaker),
             KIND.get(f.kind, f.kind), f.text or "-",
             f.reason + (f" | {ALTERNATIVE_FROM.get(f.kind, 'המעבר השני')}: {f.alternative}"
                         if f.alternative else ""), ""]
            for f in fl]
    _table(doc, ["#", "עדיפות", "זמן", "דובר", "סוג", "טקסט", "סיבה", "נבדק ✓ / תיקון"],
           rows, [SHADE[f.priority] for f in fl], hebrew=(6,))
    _heading(doc, "5. תרגום", 1)
    _para(doc, "לא התבקש.")


def export(tr: Transcript, path: str | Path, highlight: str = "legal") -> Path:
    """highlight: "legal" (every meaning-critical word) or "clean" (only uncertain places in the text;
    the report sections always list every flag)."""
    if highlight not in HIGHLIGHT_NOTE:
        raise ValueError(f"unknown highlight mode: {highlight}")
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = FONT
    style.font.size = Pt(11)
    for lang in doc.styles.element.xpath(".//w:docDefaults//w:lang"):
        lang.set(qn("w:bidi"), "he-IL")  # the template says Arabic
    props = doc.core_properties  # what Word and screen readers show instead of the library's defaults
    props.title = f"תמליל עבודה — {tr.meta.get('source_file', '')}"[:250]
    props.author = props.last_modified_by = "Hebrew Voice Transcriber"
    props.comments = ""
    props.language = "he-IL"
    _header(doc, tr, highlight)
    _transcript(doc, tr, highlight)
    _landscape(doc)
    _unclear(doc, tr)
    _languages(doc, tr)
    _verification(doc, tr)
    # an existing document may hold typed corrections: it is never replaced
    path = free_path(Path(path))
    atomic_save(path, doc.save)
    return path
