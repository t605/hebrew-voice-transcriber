"""The two dialogs: the Hugging Face token and the manual naming of speakers."""

import re

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLineEdit,
                               QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from ..config import DIARIZATION_MODEL
from ..util import fmt_ts
from . import theme
from .logic import SHARING_NOTE, isolate
from .widgets import Card, ComboBox, label

HEBREW = re.compile("[\u0590-\u05ff]")
SELECTABLE = Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
SKIP = object()  # the token window's "Skip speaker model" answer


def _readable(widget):
    """A text a keyboard or screen-reader user must be able to reach."""
    widget.setTextInteractionFlags(SELECTABLE)
    widget.setFocusPolicy(Qt.StrongFocus)
    widget.setAccessibleName(widget.text())
    return widget


class _SelectAll(QObject):
    """A name box that gets the focus selects its text, so typing replaces the neutral label.
    Installed on the editable combo box: Qt gives the focus to it, not to the line inside it."""

    def eventFilter(self, watched, event):
        if event.type() == QEvent.FocusIn:
            line = watched.lineEdit()
            QTimer.singleShot(0, line, line.selectAll)  # not run if the window is gone by then
        return False


class _Dialog(QDialog):
    """Enter presses the button that has the focus. Without one it presses the main button only where
    that is harmless (enter_accepts); Qt's own "default button" rule would press it from anywhere."""

    enter_accepts = True

    def keyPressEvent(self, event):
        if event.key() not in (Qt.Key_Return, Qt.Key_Enter):
            super().keyPressEvent(event)
            return
        focused = self.focusWidget()
        if isinstance(focused, QPushButton):
            focused.click()
        elif self.enter_accepts:
            self.accept()
        event.accept()


def _buttons(dialog: QDialog, layout: QVBoxLayout, accept_text: str, enter: bool = True):
    box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    ok = box.button(QDialogButtonBox.Ok)
    ok.setText(accept_text)
    for button in box.buttons():
        button.setAutoDefault(enter and button is ok)
    ok.setDefault(enter)
    box.accepted.connect(dialog.accept)
    box.rejected.connect(dialog.reject)
    layout.addWidget(box)
    return box


class TokenDialog(_Dialog):
    """Three clear answers: download (with a token or the saved login), skip the speaker model, cancel."""

    def __init__(self, parent, saved_login: bool = False):
        super().__init__(parent)
        self.setWindowTitle("Hugging Face token")
        self.saved_login = saved_login
        self.skipped = False
        content = QWidget()
        self.body = QVBoxLayout(content)
        self.body.setContentsMargins(20, 16, 20, 8)
        self.body.setSpacing(12)
        note = _readable(label(SHARING_NOTE, "notice"))  # first: read before anything is agreed to
        note.setWordWrap(True)
        self.body.addWidget(note)
        steps = label(
            "Speaker separation needs a free Hugging Face READ token, once, for the download.\n\n"
            "1. Create a free account at huggingface.co, or sign in.\n"
            f"2. Open https://huggingface.co/{DIARIZATION_MODEL}\n"
            "    fill in the short form and click the button that starts with 'Agree'.\n"
            "3. Go to Settings → Access Tokens and create a token of type Read.\n"
            "4. Paste it below. It is used for the speaker model only and is not saved.\n\n"
            "Skip speaker model: downloads the other models only.\nCancel: downloads nothing.")
        steps.setWordWrap(True)
        self.body.addWidget(_readable(steps))  # the address can be selected and copied
        if saved_login:
            saved = label("A Hugging Face login is already saved on this PC. Leave the box empty "
                          "and press Download to use it, or type a new token to use that instead.")
            saved.setWordWrap(True)
            self.body.addWidget(_readable(saved))
        self.entry = QLineEdit()
        self.entry.setEchoMode(QLineEdit.Password)
        self.entry.setPlaceholderText("Paste the token here")
        self.entry.setAccessibleName("Hugging Face read token")
        self.body.addWidget(self.entry)
        self.body.addStretch(1)
        scroll = QScrollArea()  # on a short screen the text scrolls; the buttons stay visible
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        scroll.setFocusPolicy(Qt.NoFocus)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 12)
        layout.addWidget(scroll, 1)
        self._scroll = scroll
        self.problem = label("Paste the token first, or press 'Skip speaker model'.", "notice")
        self.problem.setWordWrap(True)
        self.problem.hide()
        below = QVBoxLayout()  # outside the scrolling part, so it is always seen
        below.setContentsMargins(20, 0, 20, 0)
        below.addWidget(self.problem)
        layout.addLayout(below)
        box = QDialogButtonBox()
        box.setContentsMargins(20, 0, 20, 0)
        download = box.addButton("Download", QDialogButtonBox.AcceptRole)
        skip = box.addButton("Skip speaker model", QDialogButtonBox.ActionRole)
        box.addButton(QDialogButtonBox.Cancel)
        download.setDefault(True)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        skip.clicked.connect(self._skip)
        layout.addWidget(box)
        self.setMinimumWidth(560)
        screen = QApplication.primaryScreen()
        room = screen.availableGeometry().height() - 60 if screen else 700
        width = 600
        content.ensurePolished()
        wanted = (max(content.layout().totalHeightForWidth(width), content.sizeHint().height())
                  + box.sizeHint().height() + 70)  # room for the warning line and the margins
        self.resize(width, min(wanted, room))
        self.entry.setFocus()
        theme.dark_title_bar(self)

    def value(self) -> str | None:
        return "".join(self.entry.text().split()) or None  # a pasted token may carry line breaks

    def accept(self):
        if not self.value() and not self.saved_login:
            self.problem.show()
            self.entry.setFocus()
            QTimer.singleShot(0, self._scroll, lambda: self._scroll.ensureWidgetVisible(self.entry))
            return
        super().accept()

    def _skip(self):
        self.skipped = True
        super().accept()

    def choice(self):
        """The typed token, "" to use the saved login, SKIP, or None for Cancel."""
        if self.result() != QDialog.Accepted:
            return None
        return SKIP if self.skipped else (self.value() or "")

    def token(self):
        self.exec()
        return self.choice()


class SpeakerDialog(_Dialog):
    """Shows the first lines of every detected speaker; the user decides who is who after listening."""

    enter_accepts = False  # exporting takes a deliberate click, or Enter on the Export button itself

    def __init__(self, parent, transcript, names: list[str], folder=None):
        super().__init__(parent)
        self.setWindowTitle("Assign speaker names")
        screen = QApplication.primaryScreen()
        area = screen.availableGeometry() if screen else None
        self.resize(*((min(820, area.width() - 40), min(660, area.height() - 80)) if area else (820, 480)))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        layout.addWidget(label("Listen to the recording at these timestamps, then type a name for each speaker "
                               "(or choose one from the list).\n"
                               "The document will state that names you change here were assigned manually.\n"
                               "A new Word file is written. Typed corrections in an earlier Word file are "
                               "not copied into it."))
        self.wants_another = False
        source = transcript.meta.get("source_file", "")
        where = f"Recording: {isolate(source)}"
        if folder:  # a long path may wrap after a separator, and never widens the window
            where += "\nResult folder: " + re.sub(r"([\\/])", "\\1\u200b", str(folder))
        place = label(where)
        place.setWordWrap(True)
        place.setMinimumWidth(1)
        place.setTextInteractionFlags(SELECTABLE)
        if folder:
            place.setToolTip(str(folder))
        layout.addWidget(place)
        body = QWidget()
        rows = QVBoxLayout(body)
        rows.setContentsMargins(0, 0, 0, 0)
        self._select_all = _SelectAll(self)
        self.boxes: dict[str, QComboBox] = {}
        self.neutral: dict[str, str] = {}
        for speaker in transcript.speakers_in_order():
            neutral = transcript.neutral_name(speaker)
            card = Card()
            head = QHBoxLayout()
            head.addWidget(label(neutral, "cardTitle"))
            head.addStretch(1)
            combo = ComboBox()
            combo.setEditable(True)
            combo.setInsertPolicy(QComboBox.NoInsert)
            combo.addItems([neutral] + [n for n in names if n != neutral])
            combo.setCompleter(None)  # a typed name is never completed to a different one
            combo.installEventFilter(self._select_all)
            combo.setCurrentText(transcript.speaker_names.get(speaker) or neutral)
            combo.setMinimumWidth(220)
            combo.setAccessibleName(f"Name for {neutral}")
            head.addWidget(combo)
            card.body.addLayout(head)
            samples = [t for t in transcript.turns
                       if t.speaker == speaker and not t.inaudible and len(t.words) >= 3][:3]
            for turn in samples:
                line = QHBoxLayout()
                text = turn.text if len(turn.text) <= 90 else turn.text[:90] + "…"
                # the mark keeps a Hebrew line right-to-left when it starts with an English word
                words = label("\u200f" + text if HEBREW.search(text) else text)
                words.setWordWrap(True)
                words.setLayoutDirection(Qt.RightToLeft)
                words.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
                words.setTextInteractionFlags(SELECTABLE)
                words.setFocusPolicy(Qt.StrongFocus)
                words.setAccessibleName(f"{neutral}, {fmt_ts(turn.start)}: {text}")
                line.addWidget(label(f"[{fmt_ts(turn.start)}]", "hint"), 0, Qt.AlignTop)
                line.addWidget(words, 1)
                card.body.addLayout(line)
            if not samples:
                card.body.addWidget(label("(no samples)", "hint"))
            rows.addWidget(card)
            self.boxes[speaker] = combo
            self.neutral[speaker] = neutral
        rows.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        scroll.setAccessibleName("Speakers and their first lines")
        layout.addWidget(scroll, 1)
        box = _buttons(self, layout, "Export", enter=False)  # exporting takes a deliberate click
        other = box.addButton("Choose another transcript...", QDialogButtonBox.ResetRole)
        other.setAutoDefault(False)
        other.clicked.connect(self._another)
        if self.boxes:
            next(iter(self.boxes.values())).setFocus()
        theme.dark_title_bar(self)

    def accept(self):
        names = list(self.mapping().values())
        twice = sorted({n for n in names if names.count(n) > 1})
        if twice and not self.confirm(
                f"Two speakers have the same name: {', '.join(isolate(n) for n in twice)}.\n"
                "In the documents they will look like one person. Export anyway?"):
            return
        super().accept()

    def confirm(self, text: str) -> bool:
        box = QMessageBox(QMessageBox.Question, "Same name twice", text, QMessageBox.Yes | QMessageBox.No, self)
        box.setTextFormat(Qt.PlainText)
        box.setDefaultButton(QMessageBox.No)
        theme.dark_title_bar(box)
        return box.exec() == QMessageBox.Yes

    def _another(self):
        self.wants_another = True
        self.reject()

    def mapping(self) -> dict[str, str]:
        chosen = {speaker: box.currentText().strip() for speaker, box in self.boxes.items()}
        return {s: name for s, name in chosen.items() if name and name != self.neutral[s]}

    def result_mapping(self) -> dict[str, str] | None:
        return self.mapping() if self.exec() == QDialog.Accepted else None
