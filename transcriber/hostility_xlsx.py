"""Hostility analysis as a separate Excel file, in the style of the WhatsApp Chat Report review file:
right-to-left sheets, one row per transcript turn (the whole call, in order), whole row coloured by
severity (red threat / orange insult / yellow pressure), bold text from level 2.

The owner can set "חומרה ידנית" (manual severity) and notes. When the file is written again (e.g.
after assigning speaker names) those entries are carried over by a key of each turn. Every earlier
file is kept: "... - previous version.xlsx", then the same name with the date and time. An entry whose
line changed cannot be carried over; it is counted and stays in the earlier file.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.hyperlink import Hyperlink

from . import __version__
from .hostility import SEVERITY_LABELS, TurnResult
from .model import Transcript, Turn
from .util import HEBREW_RUN, atomic_save, fmt_range, fmt_ts, free_path, is_hebrew_line, script_of

SHEET_REVIEW = "סקירה"
SHEET_LIST = "רשימה"
SHEET_HELP = "הוראות"
SHEET_META = "_meta"

HEADERS = ["#", "זמן", "דובר", "שפה", "טקסט (מהתמליל)", "חומרה (אוטומטי)", "מה זוהה",
           "אמינות התמלול", "חומרה ידנית", "הערות", "מפתח"]
(C_NUM, C_TIME, C_SPEAKER, C_LANG, C_TEXT, C_AUTO, C_WHY, C_RELIABLE, C_MANUAL, C_NOTES, C_KEY) = range(1, 12)
N_COLS = C_KEY
LABEL_TO_LEVEL = {v: k for k, v in SEVERITY_LABELS.items()}
LANG_NAME = {"he": "עברית", "ru": "רוסית", "en": "אנגלית", "": ""}

FILLS = {3: "F4B6B6", 2: "F8CBAD", 1: "FFF2CC"}   # same colours as WhatsApp Chat Report
HEADER_FILL = "1F4E79"

_RTL = Alignment(horizontal="right", vertical="top", wrap_text=True, readingOrder=2)
_LTR = Alignment(horizontal="left", vertical="top", wrap_text=True, readingOrder=1)
_CENTER = Alignment(horizontal="center", vertical="top", wrap_text=True)
_THIN = Side(style="thin", color="BFBFBF")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


class HostilityFileError(Exception):
    pass


def _clean(text: str) -> str:
    return ILLEGAL_CHARACTERS_RE.sub("", text or "")


def turn_key(turn: Turn) -> str:
    """Stable per turn across re-exports of the same transcript (names do not change it)."""
    digest = hashlib.sha1(turn.text.encode("utf-8")).hexdigest()[:10]
    return f"{turn.start:.2f}|{digest}"


def read_previous(path: Path) -> dict[str, tuple[str, str]] | None:
    """key -> (manual severity label, notes) from an earlier version of the file; None if there is a
    file but it cannot be read (damaged, or its sheet was renamed)."""
    if not Path(path).is_file():
        return {}
    try:
        ws = load_workbook(path, data_only=True)[SHEET_REVIEW]
    except PermissionError as e:
        raise HostilityFileError(f"Could not open '{Path(path).name}'. Close it in Excel and try again.") from e
    except Exception:
        return None
    prev = {}
    for vals in ws.iter_rows(min_row=2, max_col=N_COLS, values_only=True):
        key = vals[C_KEY - 1]
        manual = (vals[C_MANUAL - 1] or "").strip() if isinstance(vals[C_MANUAL - 1], str) else ""
        notes = "" if vals[C_NOTES - 1] is None else str(vals[C_NOTES - 1])
        if key and (manual or notes):
            prev[str(key)] = (manual if manual in LABEL_TO_LEVEL else "", notes)
    return prev


def _readable(path: Path) -> bool:
    try:
        load_workbook(path, read_only=True).close()
        return True
    except Exception:
        return False


def _style_header(ws, headers: list[str], widths: list[float]) -> None:
    for col, (title, width) in enumerate(zip(headers, widths), 1):
        c = ws.cell(row=1, column=col, value=title)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=HEADER_FILL)
        c.alignment = _CENTER
        c.border = _BORDER
        ws.column_dimensions[c.column_letter].width = width


def write(path: str | Path, tr: Transcript, results: list[TurnResult], lexicon_info: dict) -> dict:
    """Writes the workbook. Returns counts: flagged turns per level, carried-over and lost entries."""
    path = Path(path)
    prev = read_previous(path)
    unreadable = prev is None
    prev = prev or {}
    counts = {"threat": 0, "insult": 0, "pressure": 0, "carried": 0, "previous_unreadable": unreadable,
              "not_carried": len(set(prev) - {turn_key(t) for t in tr.turns})}

    wb = Workbook()
    ws = wb.active
    ws.title = SHEET_REVIEW
    ws.sheet_view.rightToLeft = True
    ws.freeze_panes = "A2"
    _style_header(ws, HEADERS, [5, 9, 12, 7, 70, 14, 26, 24, 16, 30, 4])
    ws.column_dimensions["K"].hidden = True

    dv = DataValidation(type="list", formula1='"' + ",".join(SEVERITY_LABELS[i] for i in range(4)) + '"',
                        allow_blank=True)
    dv.error = "Please choose a value from the list."
    dv.showErrorMessage = True
    ws.add_data_validation(dv)

    flagged_rows: list[tuple[int, Turn, TurnResult]] = []
    for row, (turn, res) in enumerate(zip(tr.turns, results), 2):
        key = turn_key(turn)
        manual, notes = prev.get(key, ("", ""))
        if manual or notes:
            counts["carried"] += 1
        if turn.inaudible:
            text = f"[לא נשמע {fmt_range(turn.start, turn.end)}]"
        else:
            text = turn.text
        why = ", ".join(res.terms)
        if res.legal_terms:
            why = (why + " | " if why else "") + "הקשר משפטי: " + ", ".join(res.legal_terms)
        values = {
            C_NUM: row - 1, C_TIME: fmt_ts(turn.start), C_SPEAKER: tr.display_name(turn.speaker),
            C_LANG: LANG_NAME.get(script_of(turn.text), ""), C_TEXT: _clean(text),
            C_AUTO: SEVERITY_LABELS[res.severity] if res.severity else "", C_WHY: _clean(why),
            C_RELIABLE: res.reliability if res.severity else "", C_MANUAL: manual, C_NOTES: notes, C_KEY: key,
        }
        level = LABEL_TO_LEVEL.get(manual, res.severity) if manual else res.severity
        ltr_text = not is_hebrew_line(turn.text)
        for col in range(1, N_COLS + 1):
            c = ws.cell(row=row, column=col, value=values.get(col))
            if col == C_KEY:
                continue
            c.border = _BORDER
            c.alignment = _CENTER if col in (C_NUM, C_TIME, C_LANG) else (_LTR if col == C_TEXT and ltr_text else _RTL)
            if level:
                c.fill = PatternFill("solid", fgColor=FILLS[level])
            if turn.inaudible:
                c.font = Font(italic=True, color="808080")
            elif level >= 2 and col == C_TEXT:
                c.font = Font(bold=True)
        dv.add(ws.cell(row=row, column=C_MANUAL))
        if res.severity:
            counts[{3: "threat", 2: "insult", 1: "pressure"}[res.severity]] += 1
            flagged_rows.append((row, turn, res))

    last = max(len(tr.turns) + 1, 1)
    ws.auto_filter.ref = f"A1:K{last}"  # K = hidden row key: it is sorted with its row
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "1:1"
    ws.print_area = f"A1:J{last}"

    _write_list(wb, tr, flagged_rows)
    _write_help(wb, tr, counts, lexicon_info)
    meta_ws = wb.create_sheet(SHEET_META)
    meta_ws.sheet_state = "hidden"
    meta = {"source_file": tr.meta.get("source_file"), "sha256": tr.meta.get("sha256"),
            "tool_version": __version__, "created": datetime.now().isoformat(timespec="seconds"),
            "speaker_names": tr.speaker_names, **lexicon_info}
    for i, (k, v) in enumerate(meta.items(), 1):
        meta_ws.cell(row=i, column=1, value=k)
        meta_ws.cell(row=i, column=2, value=json.dumps(v, ensure_ascii=False, default=str))

    for sheet in wb.worksheets:  # text from people or from the engine is never a formula
        for cells in sheet.iter_rows():
            for c in cells:
                if c.data_type == "f":
                    c.data_type = "s"
    try:
        if path.exists():
            if _readable(path):
                shutil.copy2(path, free_path(path.with_name(path.stem + " - previous version.xlsx")))
            else:  # keep the damaged file aside; the good previous version stays untouched
                shutil.copy2(path, free_path(path.with_name(path.stem + " - unreadable.xlsx")))
        atomic_save(path, wb.save)
    except PermissionError as e:
        raise HostilityFileError(
            f"Could not save '{path.name}'. It is probably open in Excel - close it and try again.") from e
    return counts


def _write_list(wb: Workbook, tr: Transcript, flagged: list[tuple[int, Turn, TurnResult]]) -> None:
    """Overview: only the turns where something was found, each with a link to its row."""
    ws = wb.create_sheet(SHEET_LIST)
    ws.sheet_view.rightToLeft = True
    ws.freeze_panes = "A2"
    _style_header(ws, ["#", "זמן", "דובר", "רמה", "ציטוט", "אמינות התמלול", "מעבר לשורה"],
                  [5, 9, 12, 15, 80, 24, 12])
    for r, (row, turn, res) in enumerate(flagged, 2):
        values = [row - 1, fmt_ts(turn.start), tr.display_name(turn.speaker), SEVERITY_LABELS[res.severity],
                  _clean(turn.text[:200]), res.reliability, "מעבר ←"]
        for col, v in enumerate(values, 1):
            c = ws.cell(row=r, column=col, value=v)
            c.border = _BORDER
            c.alignment = _CENTER if col in (1, 2, 7) else (
                _LTR if col == 5 and not is_hebrew_line(turn.text) else _RTL)
            if col in (4, 5):
                c.fill = PatternFill("solid", fgColor=FILLS[res.severity])
        link = ws.cell(row=r, column=7)
        link.hyperlink = Hyperlink(ref=link.coordinate, location=f"'{SHEET_REVIEW}'!A{row}",
                                   tooltip="מעבר לשורה בגיליון סקירה")
        link.font = Font(color="0563C1", underline="single")
    ws.auto_filter.ref = f"A1:G{max(len(flagged) + 1, 1)}"


def _write_help(wb: Workbook, tr: Transcript, counts: dict, lexicon_info: dict) -> None:
    ws = wb.create_sheet(SHEET_HELP)
    ws.sheet_view.rightToLeft = True
    ws.column_dimensions["A"].width = 120
    m = tr.meta
    # the name has a left-to-right cell of its own; the mark keeps date before time after a Hebrew word
    name = HEBREW_RUN.sub("\\1\u200e", str(m.get("source_file", "")))
    lines = [
        ("ניתוח עוינות — פרשנות, נפרדת מהתמליל", True),
        ("קובץ זה הוא ניתוח אוטומטי לפי רשימת מילים. הוא אינו חלק מהתמליל ואינו משנה אותו. "
         "הסימון מציין שנמצאה מילה או ביטוי מהרשימה, ואינו קביעה לגבי כוונת הדובר.", False),
        ("אותם כללים בדיוק הופעלו על כל הדוברים.", False),
        ("", False),
        ("קובץ מקור:", False),
        (name, False),
        (f"SHA-256: {m.get('sha256', '')}", False),
        (f"רשימת מילים: {lexicon_info.get('lexicon_file', '')} (SHA-256 {lexicon_info.get('lexicon_sha256', '')[:16]}...)", False),
        (f"נמצאו: איום {counts['threat']} · עלבון / השפלה {counts['insult']} · לחץ / עוינות {counts['pressure']} שורות", False),
        ("", False),
        ("איך לעבוד עם הקובץ", True),
        ("1. גיליון 'רשימה' מציג רק את השורות שבהן נמצא משהו. הקישור 'מעבר ←' קופץ לשורה בגיליון 'סקירה'.", False),
        ("2. גיליון 'סקירה' מציג את כל השיחה לפי הסדר, כדי שההקשר של כל שורה יהיה גלוי.", False),
        ("3. אם החומרה האוטומטית שגויה, בחרו ערך בעמודה 'חומרה ידנית'. אפשר לכתוב הערות בעמודה 'הערות'.", False),
        ("4. אין לשנות את נוסח הטקסט. תיקוני תמלול נרשמים בדוח האימות של מסמך ה-Word.", False),
        ("5. כשהקובץ נוצר מחדש (למשל אחרי שיוך שמות לדוברים), החומרה הידנית וההערות מועברות לשורות שלא "
         "השתנו. כל גרסה קודמת נשמרת בקובץ נפרד ששמו כולל 'previous version'; הערה לשורה שהשתנתה אינה "
         "מועברת, ויש להעתיק אותה משם.", False),
        ("", False),
        ("צבעים: אדום = איום · כתום = עלבון / השפלה · צהוב = לחץ / עוינות", True),
        ("מילים מהקשר משפטי (הסכם, בית משפט, מזונות...) מוצגות בעמודה 'מה זוהה' אך לעולם אינן צובעות שורה.", False),
        ("", False),
        ("אמינות התמלול", True),
        ("'לא מאומת' — המילה שזוהתה מסומנת בתמליל כלא ודאית (ביטחון נמוך, אי-התאמה בין המודלים או חשד לטקסט "
         "מומצא). ייתכן שהמילה כלל לא נאמרה: יש להאזין לפני שמסתמכים על השורה.", False),
        ("'שיוך הדובר אינו ודאי' — דיבור חופף, תור קצר מאוד או דובר לא מזוהה: יש לוודא בהאזנה מי אמר את הדברים.", False),
        ("'יש לבדוק את התמלול בשורה' — בביטוי שזוהה יש מילה דומה בצליל או שלילה (למשל לא/לו), "
         "או שבמקום אחר בשורה יש מילים לא ודאיות; יש להאזין לה.", False),
        ("משפטים רוסיים שנאמרו בתוך דיבור עברי עלולים להופיע באותיות עבריות ולא יזוהו ברשימה הרוסית.", False),
    ]
    for i, (text, bold) in enumerate(lines, 1):
        c = ws.cell(row=i, column=1, value=text)
        c.font = Font(bold=bold, size=12 if bold else 11)
        c.alignment = _LTR if text == name else _RTL
