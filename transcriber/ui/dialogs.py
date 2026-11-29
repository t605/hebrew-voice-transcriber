"""The two dialogs: the Hugging Face token and the manual naming of speakers."""

import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QDialogButtonBox, QLineEdit, QPushButton,
                               QScrollArea, QVBoxLayout, QHBoxLayout, QWidget)

from ..config import DIARIZATION_MODEL
from ..util import fmt_ts
from . import theme
from .logic import SHARING_NOTE, isolate
from .widgets import Card, ComboBox, label

HEBREW = re.compile("[\u0590-\u05ff]")
SELECTABLE = Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard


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
    def __init__(self, parent, saved_login: bool = False):
        super().__init__(parent)
        self.setWindowTitle("Hugging Face token")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        self.setMinimumWidth(560)
        steps = label(
            "Speaker separation needs a free Hugging Face READ token, once, for the download.\n\n"
            "1. Create a free account at huggingface.co, or sign in.\n"
            f"2. Open https://huggingface.co/{DIARIZATION_MODEL}\n"
            "    fill in the short form and click 'Agree and access repository'.\n"
            "3. Go to Settings → Access Tokens and create a token of type Read.\n"
            "4. Paste it below. It is used for this download only and is not saved.\n\n"
            "Cancel downloads the other models and skips the speaker model.")
        steps.setWordWrap(True)
        steps.setTextInteractionFlags(SELECTABLE)  # the address can be selected and copied
        layout.addWidget(steps)
        note = label(SHARING_NOTE, "notice")
        note.setWordWrap(True)
        note.setTextInteractionFlags(SELECTABLE)
        layout.addWidget(note)
        if saved_login:
            saved = label("A Hugging Face login is already saved on this PC. Leave the box empty "
                          "and press OK to use it, or type a new token to use that instead.")
            saved.setWordWrap(True)
            layout.addWidget(saved)
        self.entry = QLineEdit()
        self.entry.setEchoMode(QLineEdit.Password)
        self.entry.setPlaceholderText("Paste the token here")
        self.entry.setAccessibleName("Hugging Face read token")
        layout.addWidget(self.entry)
        _buttons(self, layout, "OK")
        self.entry.setFocus()
        theme.dark_title_bar(self)

    def value(self) -> str | None:
        return "".join(self.entry.text().split()) or None  # a pasted token may carry line breaks

    def token(self) -> str | None:
        """The typed token, "" for OK with nothing typed, None for Cancel."""
        return (self.value() or "") if self.exec() == QDialog.Accepted else None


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
                               "The document will state that the names were assigned manually.\n"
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
                words.setTextInteractionFlags(Qt.TextSelectableByMouse)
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
        scroll.setFocusPolicy(Qt.NoFocus)
        layout.addWidget(scroll, 1)
        box = _buttons(self, layout, "Export", enter=False)  # exporting takes a deliberate click
        other = box.addButton("Choose another transcript...", QDialogButtonBox.ResetRole)
        other.setAutoDefault(False)
        other.clicked.connect(self._another)
        if self.boxes:
            next(iter(self.boxes.values())).setFocus()
        theme.dark_title_bar(self)

    def _another(self):
        self.wants_another = True
        self.reject()

    def mapping(self) -> dict[str, str]:
        chosen = {speaker: box.currentText().strip() for speaker, box in self.boxes.items()}
        return {s: name for s, name in chosen.items() if name and name != self.neutral[s]}

    def result_mapping(self) -> dict[str, str] | None:
        return self.mapping() if self.exec() == QDialog.Accepted else None
