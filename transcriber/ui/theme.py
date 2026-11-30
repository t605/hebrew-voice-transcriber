"""Colours, style sheet and icons of the dark "glass" look. Glass is emulated with opaque
gradients and thin borders: no blur and no animation, so nothing costs CPU during a transcription."""

import ctypes

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer

MAIN = "#0B1020"
SECONDARY = "#111A2E"
CARD = "#1B2940"
CARD_TOP = "#223252"
RAISED = "#24344E"
FIELD = "#0F1730"
LOG = "#090E1C"
ACCENT = "#6497FF"
VIOLET = "#A78BFA"
TEXT = "#F4F6FF"
TEXT2 = "#BFCBE0"
PLACEHOLDER = "#9AA9C4"
BORDER = "#43536B"          # decorative edges of cards
FIELD_BORDER = "#6B7F9F"    # edges of things you can click or type into
SUCCESS = "#39BD92"
DANGER = "#E86E7B"
DANGER_TEXT = "#FF9AA4"
DANGER_FILL = "#2C1D33"
OFF_FILL = "#172238"
OFF_TEXT = "#8493AE"
OFF_BORDER = "#4A5A76"

BADGE_COLOURS = {  # kind: (fill, border, text)
    "ready": ("#12332F", SUCCESS, "#5FE0B5"),
    "busy": ("#17274A", ACCENT, "#A9C6FF"),
    "warn": ("#33290F", "#E0B04A", "#F2CE7E"),
    "error": (DANGER_FILL, DANGER, DANGER_TEXT),
}

CONTRAST_PAIRS = [  # (text or edge, background, required ratio): 4.5 for text, 3.0 for field edges
    (TEXT, MAIN, 4.5), (TEXT, CARD, 4.5), (TEXT, CARD_TOP, 4.5), (TEXT, RAISED, 4.5), (TEXT, FIELD, 4.5),
    (TEXT2, CARD, 4.5), (TEXT2, CARD_TOP, 4.5), (TEXT2, MAIN, 4.5), (PLACEHOLDER, FIELD, 4.5),
    (TEXT, LOG, 4.5), (MAIN, SUCCESS, 4.5), (MAIN, VIOLET, 4.5), (MAIN, ACCENT, 4.5),
    (DANGER_TEXT, DANGER_FILL, 4.5), (OFF_TEXT, OFF_FILL, 4.5),
    (FIELD_BORDER, CARD, 3.0), (FIELD_BORDER, FIELD, 3.0), (DANGER, CARD, 3.0),
] + [(text, fill, 4.5) for fill, _, text in BADGE_COLOURS.values()]


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio of two #RRGGBB colours."""
    def luminance(colour):
        out = []
        for i in (1, 3, 5):
            c = int(colour[i:i + 2], 16) / 255
            out.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
        return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


# Our own simple line drawings (24 x 24), so no third-party icon licence is involved.
ICONS = {
    "folder": '<path d="M3 6h6l2 2h10v11H3z"/>',
    "music": '<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>',
    "download": '<path d="M12 3v12M7 11l5 5 5-5M4 20h16"/>',
    "page": '<path d="M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h7"/>',
    "sliders": '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/>'
               '<circle cx="8" cy="17" r="2"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/>',
    "list": '<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.6 2.2c-.8.4-1.1 1-1.1 1.8M12 17h.01"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5h.01"/>',
    "play": '<path d="M7 4l13 8-13 8z" fill="COLOUR"/>',
    "pause": '<path d="M8 5v14M16 5v14" stroke-width="3.5"/>',
    "stop": '<path d="M6 6h12v12H6z" fill="COLOUR"/>',
    "word": '<path d="M6 3h9l4 4v14H6zM14 3v5h5M9 12l1.5 5 1.5-4 1.5 4 1.5-5"/>',
}


def pixmap(name: str, colour: str, size: int = 18) -> QPixmap:
    body = ICONS[name].replace("COLOUR", colour)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{colour}" '
           f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')
    image = QPixmap(size * 3, size * 3)  # drawn large, so it stays sharp at 125-200 % scaling
    image.fill(Qt.transparent)
    painter = QPainter(image)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    image.setDevicePixelRatio(3)
    return image


def icon(name: str, colour: str = TEXT, size: int = 18) -> QIcon:
    result = QIcon(pixmap(name, colour, size))
    result.addPixmap(pixmap(name, OFF_TEXT, size), QIcon.Disabled)
    return result


STYLE = f"""
QWidget {{ color: {TEXT}; font-family: "Segoe UI"; font-size: 14px; }}
QMainWindow, QDialog, QMessageBox {{ background: {MAIN}; }}
QScrollArea {{ background: {MAIN}; border: none; }}
QToolTip {{ background: {RAISED}; color: {TEXT}; border: 1px solid {FIELD_BORDER}; padding: 5px; }}

QFrame#card {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {CARD_TOP}, stop:0.45 {CARD},
               stop:1 #152039); border: 1px solid {BORDER}; border-radius: 14px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-size: 28px; font-weight: 700; }}
QLabel#subtitle {{ color: {TEXT2}; border-left: 1px solid {BORDER}; padding-left: 14px; }}
QLabel#cardTitle {{ font-size: 16px; font-weight: 700; }}
QLabel#field {{ font-weight: 600; }}
QLabel#hint, QLabel#version, QLabel#progressText {{ color: {TEXT2}; font-size: 13px; }}
QLabel#footer {{ color: {TEXT2}; }}
QDialog QLabel {{ border: 2px solid transparent; border-radius: 4px; }}
QDialog QLabel:focus, QDialog QLabel#notice:focus, QDialog QLabel#hint:focus {{ border: 2px solid {TEXT}; }}
QLabel#notice {{ background: #33290F; border: 1px solid #E0B04A; border-radius: 6px; color: #F2CE7E;
    padding: 8px 10px; }}

QLineEdit {{ background: {FIELD}; border: 1px solid {FIELD_BORDER}; border-radius: 8px; padding: 0 10px;
             min-height: 32px; selection-background-color: {ACCENT}; selection-color: {MAIN}; }}
QComboBox {{ background: {RAISED}; border: 1px solid {FIELD_BORDER}; border-radius: 8px; padding: 0 10px;
             min-height: 32px; }}
QComboBox::drop-down {{ border: none; width: 30px; }}
QComboBox::down-arrow {{ image: none; }}
QComboBox QAbstractItemView {{ background: {RAISED}; border: 1px solid {FIELD_BORDER};
             selection-background-color: {ACCENT}; selection-color: {MAIN}; outline: none; }}
QLineEdit:focus, QComboBox:focus {{ border: 2px solid {TEXT}; }}

QPushButton {{ background: {RAISED}; border: 1px solid {FIELD_BORDER}; border-radius: 8px; padding: 0 14px;
               min-height: 32px; font-weight: 600; }}
QPushButton:hover {{ background: #2E4264; }}
QPushButton:pressed {{ background: #1C2A42; }}
QPushButton#browse {{ border-color: {ACCENT}; background: #1F3157; }}
QPushButton#browse:hover {{ background: #28406F; }}
QPushButton#big {{ min-height: 42px; border-radius: 10px; font-size: 15px; }}
QPushButton#start {{ min-height: 42px; border-radius: 10px; font-size: 16px; font-weight: 700; color: {MAIN};
        border: 1px solid #7BE8C4; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4FD6AA,
        stop:1 {SUCCESS}); }}
QPushButton#start:hover {{ background: #5CE0B6; }}
QPushButton#start:pressed {{ background: {SUCCESS}; }}
QPushButton#stop {{ min-height: 40px; border: 2px solid {DANGER}; border-radius: 10px; font-size: 15px;
                    color: {DANGER_TEXT}; background: {DANGER_FILL}; }}
QPushButton#stop:hover {{ background: #43243F; }}
QPushButton#export {{ min-height: 38px; color: {MAIN}; background: {VIOLET}; border: 1px solid #C9B8FF; }}
QPushButton#export:hover {{ background: #B9A2FC; }}
QPushButton#open {{ min-height: 38px; }}
QDialog QPushButton {{ min-width: 90px; }}
QDialog QPushButton:default {{ background: {ACCENT}; color: {MAIN}; border-color: #A9C6FF; }}
QPushButton:focus, QPushButton#start:focus, QPushButton#stop:focus, QPushButton#browse:focus,
QPushButton#big:focus, QPushButton#export:focus, QPushButton#open:focus {{ border: 3px solid {TEXT}; }}
QPushButton#start:focus, QPushButton#export:focus, QDialog QPushButton:default:focus {{
        border: 3px dashed {MAIN}; }}
QPushButton:disabled, QPushButton#start:disabled, QPushButton#stop:disabled, QPushButton#browse:disabled,
QPushButton#export:disabled, QPushButton#open:disabled, QPushButton#big:disabled {{
        background: {OFF_FILL}; border: 1px dashed {OFF_BORDER}; color: {OFF_TEXT}; }}
QLineEdit:disabled, QComboBox:disabled {{ background: {OFF_FILL}; border-color: {OFF_BORDER}; color: {OFF_TEXT}; }}

QProgressBar {{ background: {FIELD}; border: 1px solid {FIELD_BORDER}; border-radius: 6px; max-height: 10px; }}
QProgressBar::chunk {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {ACCENT}, stop:1 {VIOLET});
                       border-radius: 5px; }}

QTabWidget::pane {{ border: none; border-top: 1px solid {BORDER}; padding-top: 8px; }}
QTabBar::tab {{ background: #16223A; color: {TEXT2}; padding: 7px 16px; margin-right: 6px; font-weight: 600;
                border-top-left-radius: 9px; border-top-right-radius: 9px; border-bottom: 3px solid transparent; }}
QTabBar::tab:selected {{ background: #2B3C63; color: {TEXT}; border-bottom: 3px solid {VIOLET}; }}
QTabBar::tab:focus {{ text-decoration: underline; }}

QPlainTextEdit {{ background: {LOG}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px;
                  font-family: Consolas; font-size: 13px; selection-background-color: {ACCENT};
                  selection-color: {MAIN}; }}
QTreeWidget {{ background: {LOG}; border: 1px solid {BORDER}; border-radius: 8px; padding: 4px; outline: none; }}
QTreeWidget::item {{ padding: 4px; }}
QTreeWidget::item:selected {{ background: #2B3C63; color: {TEXT}; }}
QPlainTextEdit:focus, QTreeWidget:focus {{ border: 2px solid {TEXT}; }}
QHeaderView::section {{ background: {SECONDARY}; color: {TEXT2}; border: none; padding: 5px 8px; }}

QScrollBar:vertical {{ background: transparent; width: 12px; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; }}
QScrollBar::handle {{ background: {OFF_BORDER}; border-radius: 5px; min-height: 28px; min-width: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""


def stylesheet() -> str:
    return STYLE


def apply(app) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    for role, colour in ((QPalette.Window, MAIN), (QPalette.WindowText, TEXT), (QPalette.Base, FIELD),
                         (QPalette.AlternateBase, SECONDARY), (QPalette.Text, TEXT), (QPalette.Button, RAISED),
                         (QPalette.ButtonText, TEXT), (QPalette.Highlight, ACCENT),
                         (QPalette.HighlightedText, MAIN), (QPalette.PlaceholderText, PLACEHOLDER),
                         (QPalette.ToolTipBase, RAISED), (QPalette.ToolTipText, TEXT)):
        palette.setColor(role, QColor(colour))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(OFF_TEXT))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(OFF_TEXT))
    app.setPalette(palette)
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLE)


def dark_title_bar(widget) -> None:
    """Ask Windows to draw its own title bar dark (snap layouts and screen readers keep working)."""
    try:
        hwnd = int(widget.winId())
        for attribute, value in ((20, 1), (35, 0x0020100B)):  # dark mode; caption colour as 0x00BBGGRR
            data = ctypes.c_int(value)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(data), 4)
    except Exception:
        pass
