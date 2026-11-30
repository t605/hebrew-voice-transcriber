"""The main window. All heavy work runs in one worker thread; the window only reads its queue."""

import ctypes
import json
import os
import queue
import sys
import threading
import time
import traceback
import webbrowser
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QBoxLayout, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QSizePolicy, QStackedWidget, QTabBar, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from .. import __version__, paths
from ..config import AUDIO_EXTENSIONS, DIARIZATION_MODEL
from ..control import RunControl
from ..util import list_audio, safe_folder_name
from . import jobs, logic, theme
from .dialogs import SKIP, SpeakerDialog, TokenDialog
from .logic import APP_TITLE, HIGHLIGHTS, MODES, SPEAKERS, State
from .widgets import Badge, Card, CheckBox, ComboBox, Page, PageScroll, PathEdit, hint, icon_label, label

ASSETS = paths.resource_dir() / "assets"
README = paths.app_dir() / "README.txt"
ANOTHER = object()  # the naming dialog's "choose another transcript" answer
MUTEX = "HebrewVoiceTranscriber.Running"  # also AppMutex in the Setup script
EMPTY_FILES = "No result yet. Files appear here after a transcription finishes."
ACTIVITY_LIMIT = 2_000_000  # bytes; then activity.log becomes activity.old.log


def needs_maximise(width: int, height: int) -> bool:
    """A small screen (or large Windows scaling) gets the whole screen, so the buttons start visible."""
    return width < 1280 or height < 778


def _button(text: str, name: str = "", icon: str = "", colour: str = theme.TEXT) -> QPushButton:
    button = QPushButton((" " if icon else "") + text)  # a little air between icon and word
    button.setAccessibleName(text)
    if name:
        button.setObjectName(name)
    if icon:
        button.setIcon(theme.icon(icon, colour))
    button.setAutoDefault(True)  # Enter presses the focused button, not only Space
    button.setCursor(Qt.PointingHandCursor)
    return button


def _field(text: str, buddy: QWidget) -> QLabel:
    result = label(text, "field")
    result.setBuddy(buddy)
    buddy.setAccessibleName(text)
    return result


class MainWindow(QMainWindow):
    def __init__(self, prefs_path: Path | None = None, old_prefs: Path | None = None):
        super().__init__()
        self.prefs_path = prefs_path or logic.PREFS
        self.old_prefs = old_prefs or logic.OLD_APP_DIR / "settings.json"
        self.activity_log = self.prefs_path.parent / "activity.log"  # the Activity Log, kept after closing
        self.q: queue.Queue = queue.Queue()
        self.control: RunControl | None = None
        self.worker: threading.Thread | None = None
        self.last_output: Path | None = None
        self.shown_folder: Path | None = None
        self.state = State.READY
        self.file_no, self.file_count = 0, 0
        self.speaker_skipped = False
        self.export_worker: threading.Thread | None = None

        self.setWindowTitle(APP_TITLE)
        ico = ASSETS / "logo.ico"
        if ico.is_file():
            self.setWindowIcon(QIcon(str(ico)))
        self._build()
        self._show_prefs(logic.load_prefs(self.prefs_path, self.old_prefs))
        self._fit_to_screen()
        self.set_state(State.READY)
        self.show_files(None)
        self.log(f"{time.strftime('%H:%M:%S')}  Ready. Choose recordings and press Start Transcription.")
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(100)

    # ------------------------------------------------------------------ layout
    def _build(self):
        self.page = Page()
        root = QVBoxLayout(self.page)
        root.setContentsMargins(16, 6, 16, 16)
        root.setSpacing(12)
        root.addLayout(self._header())
        top = QBoxLayout(QBoxLayout.LeftToRight)
        top.setSpacing(12)
        top.addWidget(self._sources_card(), 112)
        top.addWidget(self._settings_card(), 100)
        self.page.responsive.append(top)
        root.addLayout(top)
        root.addWidget(self._control_card())
        results = self._results_card()
        # Qt would squeeze this card in a low window and draw its buttons over the log: the page scrolls instead
        results.ensurePolished()
        results.setMinimumHeight(results.minimumSizeHint().height())
        root.addWidget(results, 1)
        self.setCentralWidget(PageScroll(self.page))
        self._set_tab_order()

    def _header(self):
        row = QHBoxLayout()
        row.setSpacing(16)
        logo = QLabel()
        picture = QPixmap(str(ASSETS / "logo.png"))
        if not picture.isNull():
            # the original artwork at its own size; only sharpened for the screen's scaling
            ratio = self.devicePixelRatioF()
            scaled = picture.scaled(picture.size() * ratio, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            scaled.setDevicePixelRatio(ratio)
            logo.setPixmap(scaled)
            logo.setFixedSize(picture.size())
            logo.setAccessibleName("Logo")
            row.addWidget(logo)
        names = QBoxLayout(QBoxLayout.LeftToRight)
        names.setSpacing(14)
        names.addWidget(label(APP_TITLE, "title"), 0, Qt.AlignVCenter)
        names.addWidget(label(logic.SUBTITLE, "subtitle"), 0, Qt.AlignVCenter)
        self.page.responsive.append(names)
        row.addLayout(names)
        row.addStretch(1)
        row.addWidget(label(f"version {__version__}", "version"))
        self.badge = Badge()
        row.addWidget(self.badge)
        self.btn_help = _button("Help", icon="help")
        self.btn_help.setToolTip("Open the user guide (README.txt)")
        self.btn_help.clicked.connect(lambda *_: self.open_help())
        row.addWidget(self.btn_help)
        return row

    def _sources_card(self):
        card = Card("1. Recording Sources", "folder")
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(2, 1)
        self.src_edit = PathEdit("Audio file, or folder of recordings")
        self.out_edit = PathEdit("Folder for the results")
        self.gloss_edit = PathEdit("Optional: text file, one term per line")
        self.btn_file = _button("File...", "browse")
        self.btn_folder = _button("Folder...", "browse")
        self.btn_out = _button("Browse...", "browse")
        self.btn_gloss = _button("Browse...", "browse")
        self.btn_file.setAccessibleName("Choose a recording file")
        self.btn_folder.setAccessibleName("Choose a folder of recordings")
        self.btn_out.setAccessibleName("Choose the output folder")
        self.btn_gloss.setAccessibleName("Choose the names and terms list")
        pair = QHBoxLayout()
        pair.setSpacing(8)
        pair.addWidget(self.btn_file)
        pair.addWidget(self.btn_folder)
        for r, (icon, text, edit, buttons) in enumerate((
                ("music", "Recording(s)", self.src_edit, pair),
                ("download", "Output folder", self.out_edit, self.btn_out),
                ("page", "Names / terms list", self.gloss_edit, self.btn_gloss))):
            grid.addWidget(icon_label(icon), r, 0)
            grid.addWidget(_field(text, edit), r, 1)
            grid.addWidget(edit, r, 2)
            if buttons is pair:
                grid.addLayout(pair, r, 3)
            else:
                grid.addWidget(buttons, r, 3)
        card.body.addLayout(grid)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {theme.BORDER};")
        card.body.addWidget(line)
        card.body.addWidget(hint("Keep the output folder separate from the recordings.\n"
                                 "Originals are only read, never changed. Audio never leaves this PC.\n"
                                 "Hover over a long path to see it in full."))
        card.body.addStretch(1)
        self.btn_file.clicked.connect(lambda *_: self._pick_file())
        self.btn_folder.clicked.connect(lambda *_: self._pick_folder(self.src_edit, "Folder with recordings"))
        self.btn_out.clicked.connect(lambda *_: self._pick_folder(self.out_edit, "Output folder"))
        self.btn_gloss.clicked.connect(lambda *_: self._pick_glossary())
        self.out_edit.textChanged.connect(lambda *_: self._refresh_open())
        return card

    def _settings_card(self):
        card = Card("2. Transcription Settings", "sliders")
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(1, 1)
        self.mode_box = ComboBox()
        self.mode_box.addItems(list(MODES))
        self.speakers_box = ComboBox()
        self.speakers_box.addItems(list(SPEAKERS))
        self.speakers_box.setMinimumWidth(100)
        self.names_edit = QLineEdit()
        self.names_edit.setPlaceholderText("Comma-separated names")
        self.names_edit.textChanged.connect(self.names_edit.setToolTip)
        self.highlight_box = ComboBox()
        self.highlight_box.addItems(list(HIGHLIGHTS))
        self.host_check = CheckBox("Hostility analysis (separate Excel file)")
        grid.addWidget(_field("Recording type", self.mode_box), 0, 0)
        grid.addWidget(self.mode_box, 0, 1)
        grid.addWidget(_field("Speakers in recording", self.speakers_box), 1, 0)
        grid.addWidget(self.speakers_box, 1, 1, Qt.AlignLeft)
        grid.addWidget(_field("Speaker names", self.names_edit), 2, 0)
        grid.addWidget(self.names_edit, 2, 1)
        grid.addWidget(hint("1 speaker: no separation; one typed name labels the whole text.\n"
                            "2 or more: choose names after listening (Export Word with Names)."), 3, 1)
        grid.addWidget(_field("Highlighting", self.highlight_box), 4, 0)
        grid.addWidget(self.highlight_box, 4, 1)
        grid.addWidget(self.host_check, 5, 0, 1, 2)
        note = hint("Interpretation only: the transcript is never changed.\nWord list: hostility_keywords.txt")
        note.setContentsMargins(CheckBox.BOX + 12, 0, 0, 0)
        grid.addWidget(note, 6, 0, 1, 2)
        card.body.addLayout(grid)
        card.body.addStretch(1)
        return card

    def _control_card(self):
        card = Card("3. Processing Control", "target")
        row = QHBoxLayout()
        row.setSpacing(14)
        self.btn_start = _button("Start Transcription", "start", "play", theme.MAIN)
        self.btn_pause = _button("Pause / Resume", "big", "pause")
        self.btn_stop = _button("Stop", "stop", "stop", theme.DANGER_TEXT)
        self.btn_download = _button("Download Models", "big", "download")
        row.addWidget(self.btn_start, 36)
        row.addWidget(self.btn_pause, 21)
        row.addWidget(self.btn_stop, 18)
        line = QFrame()
        line.setFixedSize(1, 34)
        line.setStyleSheet(f"background: {theme.BORDER};")
        row.addSpacing(12)
        row.addWidget(line)
        row.addSpacing(12)
        row.addWidget(self.btn_download, 21)
        card.body.addLayout(row)
        self.btn_start.clicked.connect(lambda *_: self.start())
        self.btn_pause.clicked.connect(lambda *_: self.toggle_pause())
        self.btn_stop.clicked.connect(lambda *_: self.stop())
        self.btn_download.clicked.connect(lambda *_: self.download_models())
        return card

    def _results_card(self):
        card = Card()
        head = QHBoxLayout()
        head.setSpacing(12)
        self.tabs = QTabBar()
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.addTab(theme.icon("list"), "Activity Log")
        self.tabs.addTab(theme.icon("folder"), "Output Files")
        self.tabs.setAccessibleName("Results")
        head.addWidget(self.tabs, 0, Qt.AlignBottom)
        self.progress_label = label("", "progressText")
        self.progress_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.progress_label.setMinimumWidth(1)
        head.addWidget(self.progress_label, 1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(280)
        self.progress.setAccessibleName("Progress of the current recording")
        head.addWidget(self.progress)
        card.body.addLayout(head)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setTabChangesFocus(True)
        self.log_view.setAccessibleName("Activity log")
        self.files_view = QTreeWidget()
        self.files_view.setHeaderLabels(["Name", "Size", "Last changed"])
        self.files_view.setRootIsDecorated(False)
        self.files_view.setAccessibleName("Output files")
        header = self.files_view.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.files_view.itemActivated.connect(self._open_item)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.log_view)
        self.stack.addWidget(self.files_view)
        self.stack.setMinimumHeight(80)
        # takes whatever height is left; its preferred height must not force the page to scroll
        self.stack.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        self.tabs.currentChanged.connect(self.stack.setCurrentIndex)
        card.body.addWidget(self.stack, 1)
        foot = QHBoxLayout()
        foot.setSpacing(12)
        foot.addWidget(icon_label("info", theme.ACCENT))
        self.footer = label("", "footer")
        self.footer.setWordWrap(True)
        foot.addWidget(self.footer, 1)
        self.btn_export = _button("Export Word with Names", "export", "word", theme.MAIN)
        self.btn_open = _button("Open Output Folder", "open", "folder")
        self.btn_export.setMinimumWidth(240)
        self.btn_open.setMinimumWidth(200)
        foot.addWidget(self.btn_export)
        foot.addWidget(self.btn_open)
        card.body.addLayout(foot)
        self.btn_export.clicked.connect(lambda *_: self.export_named())
        self.btn_open.clicked.connect(lambda *_: self.open_output())
        return card

    def _set_tab_order(self):
        order = [self.btn_help, self.src_edit, self.btn_file, self.btn_folder, self.out_edit, self.btn_out,
                 self.gloss_edit, self.btn_gloss, self.mode_box, self.speakers_box, self.names_edit,
                 self.highlight_box, self.host_check, self.btn_start, self.btn_pause, self.btn_stop,
                 self.btn_download, self.tabs, self.log_view, self.files_view, self.btn_export, self.btn_open]
        self.tabs.setFocusPolicy(Qt.StrongFocus)
        for first, second in zip(order, order[1:]):
            QWidget.setTabOrder(first, second)

    def _fit_to_screen(self):
        screen = QApplication.primaryScreen()
        area = screen.availableGeometry() if screen else None
        width, height = (area.width(), area.height() - 40) if area else (1280, 778)
        self.setMinimumSize(min(960, width), min(560, height))
        self.resize(min(1280, width), min(778, height))

    # ------------------------------------------------------------------ preferences
    def _show_prefs(self, p: logic.Prefs):
        self.out_edit.setText(p.output)
        self.gloss_edit.setText(p.glossary)
        self.names_edit.setText(p.names)
        self.mode_box.setCurrentText(logic._label_for(MODES, p.mode))
        self.speakers_box.setCurrentText(p.speakers)
        self.highlight_box.setCurrentText(logic._label_for(HIGHLIGHTS, p.highlight))
        self.host_check.setChecked(p.hostility)

    def current_prefs(self) -> logic.Prefs:
        return logic.Prefs(output=self.out_edit.text(), glossary=self.gloss_edit.text(),
                           names=self.names_edit.text(), mode=MODES[self.mode_box.currentText()],
                           speakers=self.speakers_box.currentText(),
                           highlight=HIGHLIGHTS[self.highlight_box.currentText()],
                           hostility=self.host_check.isChecked())

    def save_prefs(self):
        logic.save_prefs(self.current_prefs(), self.prefs_path)

    # ------------------------------------------------------------------ state and messages
    def set_state(self, state: State):
        self.state = state
        self.badge.show_state(state)
        if isinstance(self.centralWidget(), PageScroll):  # a longer status word may need the narrow layout
            self.page.fit(self.centralWidget().viewport().width())
        allowed = logic.availability(state)
        buttons = ((self.btn_start, allowed.start), (self.btn_pause, allowed.pause),
                   (self.btn_stop, allowed.stop), (self.btn_download, allowed.download))
        # enable before disabling: the keyboard focus then moves to the next button (Start to Pause)
        for button, enabled in sorted(buttons, key=lambda pair: not pair[1]):
            button.setEnabled(enabled)
        for widget in (self.src_edit, self.out_edit, self.gloss_edit, self.names_edit, self.mode_box,
                       self.speakers_box, self.highlight_box, self.host_check, self.btn_file,
                       self.btn_folder, self.btn_out, self.btn_gloss):
            widget.setEnabled(allowed.inputs)
        self.footer.setText(logic.footer_text(state))
        self._refresh_open()
        self._announce(f"Status: {self.badge.text()}")

    def _announce(self, text: str):
        """Tell a screen reader that the status changed."""
        try:
            from PySide6.QtGui import QAccessible, QAccessibleAnnouncementEvent
            QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(self, text))
        except (ImportError, AttributeError, TypeError, RuntimeError):
            pass

    def _refresh_open(self):
        if hasattr(self, "btn_open"):
            target = logic.open_target(self.last_output, self.out_edit.text())
            self.btn_open.setEnabled(target is not None)
            self.btn_open.setToolTip(str(target) if target else "The output folder does not exist yet")

    def log(self, text: str):
        """Window thread only; the worker posts ("log", text) instead."""
        self.log_view.appendPlainText(text)
        try:
            self.activity_log.parent.mkdir(parents=True, exist_ok=True)
            if self.activity_log.is_file() and self.activity_log.stat().st_size > ACTIVITY_LIMIT:
                os.replace(self.activity_log, self.activity_log.with_name("activity.old.log"))
            with open(self.activity_log, "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except OSError:
            pass  # the window must work even if the file cannot be written

    def handle(self, message: tuple):
        kind, *args = message
        if kind == "log":
            self.log(args[0])
        elif kind == "file":
            self.file_no, self.file_count = args[0], args[1]
            self.progress.setValue(0)
            name = logic.isolate(logic.short_name(args[2]))
            self.progress_label.setText(logic.progress_text(self.file_no, self.file_count, name, 0))
        elif kind == "progress":
            fraction, text = args
            self.progress.setValue(int(fraction * 100))
            self.progress_label.setText(logic.progress_text(self.file_no, self.file_count, text, fraction))
        elif kind == "download":
            repo, number, total = args
            self.progress_label.setText(f"Downloading model {number} of {total}: {repo.split('/')[-1]}")
        elif kind == "output":
            self.last_output = Path(args[0])
            self.show_files(self.last_output)
            self._refresh_open()
        elif kind == "gated":
            QTimer.singleShot(0, lambda repo=args[0]: self._offer_terms_page(repo))
        elif kind == "end":
            self._ended(args[0])
        elif kind == "exported":
            self._exported(*args)

    def _show_result(self):
        """In a low window the footer and the result buttons are below the edge: bring them into view."""
        self.page.layout().activate()
        self.centralWidget().ensureWidgetVisible(self.btn_export, 0, 24)

    def _ended(self, state: State):
        self.control = None
        self.progress.setRange(0, 100)  # after a download the bar was a moving "busy" bar
        self.set_state(state)
        QTimer.singleShot(0, self, self._show_result)  # not run if the window is gone
        if state == State.FINISHED:
            self.progress.setValue(100)
        self.progress_label.setText(logic.ended_text(state, self.file_no, self.file_count))
        if state == State.DOWNLOADED and self.speaker_skipped:
            self.footer.setText(logic.NO_SPEAKER_MODEL)
        if self.last_output:
            self.show_files(self.last_output)

    def poll(self):
        try:
            while True:
                self.handle(self.q.get_nowait())
        except queue.Empty:
            pass
        # a worker that died without reporting must not leave the window "busy" for ever
        if (self.state in logic.BUSY_STATES and self.worker is not None and not self.worker.is_alive()
                and self.q.empty()):
            self.worker = None
            failed = State.DOWNLOAD_FAILED if self.state == State.DOWNLOADING else State.FINISHED_ERRORS
            self.log("The job ended unexpectedly. See console.log in %APPDATA%\\HebrewVoiceTranscriber.")
            self._ended(failed)

    def busy(self) -> bool:
        return self.worker is not None and self.worker.is_alive()

    # ------------------------------------------------------------------ output files
    def show_files(self, folder: Path | None):
        self.shown_folder = folder
        self.files_view.clear()
        for path, size, modified in logic.list_output_files(folder):
            item = QTreeWidgetItem([path.name, f"{max(1, round(size / 1024)):,} KB",
                                    datetime.fromtimestamp(modified).strftime("%Y-%m-%d %H:%M")])
            item.setData(0, Qt.UserRole, str(path))
            item.setToolTip(0, str(path))
            self.files_view.addTopLevelItem(item)
        if self.files_view.topLevelItemCount():
            self.files_view.setCurrentItem(self.files_view.topLevelItem(0))  # shows what Enter opens
        else:
            item = QTreeWidgetItem([EMPTY_FILES])
            self.files_view.addTopLevelItem(item)
            item.setFirstColumnSpanned(True)

    def _open_item(self, item, _column=0):
        path = item.data(0, Qt.UserRole)
        if path:
            self.open_path(Path(path))

    # ------------------------------------------------------------------ dialogs (replaced in tests)
    def tell(self, title: str, text: str):
        box = QMessageBox(QMessageBox.Information, title, text, QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        theme.dark_title_bar(box)
        box.exec()

    def ask(self, title: str, text: str) -> bool:
        box = QMessageBox(QMessageBox.Question, title, text, QMessageBox.Yes | QMessageBox.No, self)
        box.setTextFormat(Qt.PlainText)
        box.setDefaultButton(QMessageBox.No)
        theme.dark_title_bar(box)
        return box.exec() == QMessageBox.Yes

    def ask_token(self, saved: bool = False):
        return TokenDialog(self, saved).token()

    def ask_speakers(self, transcript, names: list[str], folder: Path):
        dialog = SpeakerDialog(self, transcript, names, folder)
        mapping = dialog.result_mapping()
        return ANOTHER if dialog.wants_another else mapping

    def choose_transcript(self) -> Path | None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose transcript.json", self.out_edit.text(),
                                              "Transcript (transcript*.json)")
        return Path(path) if path else None

    def open_path(self, path: Path):
        try:
            os.startfile(path)
        except OSError as e:
            self.tell("Cannot open", f"{path}\n\n{e}")

    # ------------------------------------------------------------------ pickers
    def _pick_file(self):
        patterns = " ".join(f"*{e}" for e in AUDIO_EXTENSIONS)
        path, _ = QFileDialog.getOpenFileName(self, "Choose a recording", self.src_edit.text(),
                                              f"Audio ({patterns});;All files (*.*)")
        if path:
            self.src_edit.setText(str(Path(path)))

    def _pick_folder(self, edit: QLineEdit, title: str):
        path = QFileDialog.getExistingDirectory(self, title, edit.text())
        if path:
            edit.setText(str(Path(path)))

    def _pick_glossary(self):
        path, _ = QFileDialog.getOpenFileName(self, "Names / terms list", self.gloss_edit.text(),
                                              "Text (*.txt);;All files (*.*)")
        if path:
            self.gloss_edit.setText(str(Path(path)))

    # ------------------------------------------------------------------ actions
    def _run_worker(self, state: State, target, *args):
        self.set_state(state)
        self.worker = threading.Thread(target=target, args=args, daemon=True)
        self.worker.start()

    def _new_control(self) -> RunControl:
        return RunControl(on_progress=lambda f, text: self.q.put(("progress", f, text)),
                          on_log=lambda m: self.q.put(("log", m)))

    def start(self):
        if self.busy():
            self.tell("Busy", "Another job is still running.")
            return
        if self.exporting():
            self.tell("Busy", "The Word and Excel files are still being written. Press Start Transcription "
                              "again when Export is no longer greyed out.")
            return
        source = logic.clean_path(self.src_edit.text())
        files = list_audio(source) if source else []
        if not files:
            self.tell("No recordings", "Choose an audio file, or a folder that contains audio files.")
            return
        settings = logic.make_settings(self.current_prefs())
        if logic.output_inside_source(files, settings.output_root):
            if not self.ask("Output folder", "The output folder is inside the recordings folder.\n"
                                             "It is safer to keep them apart. Continue anyway?"):
                return
        problem = self._list_problem(settings)
        if problem:
            self.tell(*problem)
            return
        from ..modelstore import missing_models
        missing = missing_models(settings)
        if missing:
            self.tell("Models missing", "Download these models first ('Download Models'):\n\n"
                      + "\n".join(missing))
            return
        warnings = logic.start_warnings(settings, len(files))
        if warnings and not self.ask("Check before starting", "\n\n".join(warnings) + "\n\nStart now?"):
            return
        self.save_prefs()
        self.last_output = None  # "Export" must never quietly use an earlier recording
        self.show_files(None)
        self.file_no, self.file_count = 0, len(files)
        self.progress.setValue(0)
        self.progress_label.setText("Starting ...")
        self.tabs.setCurrentIndex(0)
        self.control = self._new_control()
        self._run_worker(State.TRANSCRIBING, jobs.transcribe, files, settings, self.control, self.q.put)
        self.log(f"Recording type: {self.mode_box.currentText()}. Speakers in recording: "
                 f"{self.speakers_box.currentText()}.")
        self.log_view.setFocus()  # not on Pause: a second Enter must not pause the run

    @staticmethod
    def _list_problem(settings) -> tuple[str, str] | None:
        """Check the user's word lists now, not after hours of processing."""
        if settings.glossary_path:
            path = Path(settings.glossary_path)
            if not path.is_file():
                return "Names / terms list", f"The file was not found:\n{path}"
            try:
                path.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError:
                return "Names / terms list", f"Save the file as UTF-8 in Notepad:\n{path}"
            except OSError as e:
                return "Names / terms list", f"{path}\n\n{e}"
        if settings.hostility:
            from .. import hostility
            try:
                hostility.load_lexicon(settings.hostility_lexicon or hostility.DEFAULT_LEXICON)
            except hostility.LexiconError as e:
                return "Hostility word list", f"{e}\n\nFix the file, or untick Hostility analysis."
        return None

    def stop(self):
        if not (self.control and self.busy()):
            return
        if not self.ask("Stop", "Stop the transcription?\n\n" + logic.LOST_STEP):
            return
        if self.control and self.busy():  # the run may have ended while the question was open
            self.set_state(State.STOPPING)
            self.control.stop()
            self.log("Stopping after the current segment ...")

    def toggle_pause(self):
        if not (self.control and self.busy()) or self.control.stopped:
            return
        if self.control.paused:
            self.control.resume()
            self.set_state(State.TRANSCRIBING)
        else:
            self.control.pause()
            self.set_state(State.PAUSED)

    def download_models(self):
        if self.busy():
            self.tell("Busy", "Another job is still running.")
            return
        self.save_prefs()  # a chosen number of speakers is not lost if the window is closed afterwards
        settings = logic.make_settings(self.current_prefs())
        from ..modelstore import hf_token, missing_models
        missing = missing_models(settings)
        if not missing:
            self.tell("Models", "All required models are already installed.")
            return
        token = None
        self.speaker_skipped = False
        missing.sort(key=lambda repo: repo != DIARIZATION_MODEL)  # a token problem shows up first
        if DIARIZATION_MODEL in missing:
            saved = bool(hf_token())
            typed = self.ask_token(saved)
            if typed is None:
                self.log("Download cancelled. Nothing was downloaded.")
                return
            if typed is SKIP or (not typed and not saved):
                missing.remove(DIARIZATION_MODEL)
                self.speaker_skipped = True
                self.log("Speaker-separation model skipped (no token). Recordings with 2 or more speakers "
                         "cannot be processed until it is downloaded.")
            else:
                token = typed or None
        if not missing:
            self.footer.setText(logic.NO_SPEAKER_MODEL)
            return
        need, free = logic.download_gb(missing), logic.free_gb()
        if free is not None and free < need + 1 and not self.ask(
                "Low disk space", f"About {need:.1f} GB must be downloaded, and {free:.1f} GB is free on the disk "
                "where the models are stored. That is not enough, or leaves less than 1 GB to spare.\n\n"
                "Download anyway?"):
            self.log("Download cancelled: low disk space. Nothing was downloaded.")
            return
        self.log(f"About {need:.1f} GB to download" + (f" (free disk space: {free:.0f} GB)" if free else "")
                 + ". It can take a long time. The moving bar does not show how much is done. A download cannot "
                   "be paused.")
        self.progress.setRange(0, 0)
        self.tabs.setCurrentIndex(0)
        self.control = None
        self._run_worker(State.DOWNLOADING, jobs.download_models, missing, token,
                         lambda m: self.q.put(("log", m)), self.q.put)

    def _offer_terms_page(self, repo: str):
        if self.ask("Terms not accepted yet",
                    logic.SHARING_NOTE + "\n\nHugging Face refused the download because the terms of\n"
                    f"{repo}\nare not accepted for the account that made the token.\n\nOpen the page now? Sign "
                    "in, fill in the short form and click the button that starts with 'Agree'. If you already did "
                    "that, make a new token of the type Read.\n\nWait until this download has ended (Download "
                    "Models is grey until then), then press Download Models again."):
            webbrowser.open(f"https://huggingface.co/{repo}")

    def exporting(self) -> bool:
        return self.export_worker is not None and self.export_worker.is_alive()

    def export_named(self):
        if self.exporting():
            self.tell("Busy", "The previous export is still being written.")
            return
        self._export_from(self.last_output)

    def _export_from(self, folder: Path | None):
        source = folder / "transcript.json" if folder else None
        if source is None or not source.is_file():
            source = self.choose_transcript()
            if not source:
                return
        folder = source.parent
        from ..model import Transcript
        try:
            loaded = source.read_bytes()
            transcript = Transcript.from_dict(json.loads(loaded.decode("utf-8")))
            transcript.meta["source_file"]  # needed to name the document
        except Exception as e:
            self.tell("Cannot read the transcript", f"{source}\n\n{logic.friendly_error(e)}")
            return
        mapping = self.ask_speakers(transcript, logic.split_names(self.names_edit.text()), folder)
        if mapping is ANOTHER:
            self._export_from(None)
            return
        if mapping is None:
            return
        try:
            unchanged = source.read_bytes() == loaded
        except OSError:
            unchanged = False
        if not unchanged:
            self.tell("Nothing was exported", "The transcript changed while the naming window was open, for "
                      "example because a new run finished.\nPress Export Word with Names again.")
            return
        if mapping != transcript.speaker_names:  # a person chose them now: the document must say so
            transcript.meta["speaker_names_source"] = "manual"
        transcript.speaker_names = mapping
        try:
            from ..pipeline import _write_json
            if source.name == "transcript.json":  # a kept copy is only read
                _write_json(source, transcript.to_dict())
        except Exception as e:
            self.log(traceback.format_exc())
            self.tell("Export failed", logic.friendly_error(e))
            return
        self.btn_export.setEnabled(False)
        self.footer.setText(logic.EXPORTING)
        self.export_worker = threading.Thread(
            target=jobs.export_files, daemon=True,
            args=(transcript, folder, HIGHLIGHTS[self.highlight_box.currentText()],
                  self.host_check.isChecked(), self.q.put))
        self.export_worker.start()

    def _exported(self, folder: Path, out: Path | None, problem: tuple[str, str] | None):
        self.btn_export.setEnabled(True)
        self.footer.setText(logic.footer_text(self.state))
        if problem:
            self.tell(*problem)
        if out:
            self.show_files(folder)
            self.open_path(out)

    def open_output(self):
        target = logic.open_target(self.last_output, self.out_edit.text())
        if target:
            self.open_path(target)

    def open_help(self):
        if README.is_file():
            self.open_path(README)
        else:
            self.tell("Help", f"The user guide was not found:\n{README}")

    def _mark_interrupted(self):
        """The window closes during a long step: the run's record must not stay at "running"."""
        record = getattr(self.control, "record", None)
        if record is None:
            return
        try:
            data = json.loads(Path(record).read_text(encoding="utf-8"))
            if data.get("status") == "running":
                from ..pipeline import _write_json
                _write_json(Path(record), {**data, "status": "stopped",
                                           "finished": datetime.now().isoformat(timespec="seconds")})
        except (OSError, ValueError):
            pass

    def closeEvent(self, event):
        if self.busy() and not self.ask("Quit", logic.QUIT_DOWNLOAD if self.state == State.DOWNLOADING
                                        else "A job is running. Stop it and quit?\n\n" + logic.LOST_STEP):
            event.ignore()
            return
        if self.exporting() and not self.ask("Quit", "The Word and Excel files are still being written. "
                                             "Quit anyway?"):
            event.ignore()
            return
        if self.control:
            self.control.stop()
        if isinstance(self.worker, threading.Thread):
            self.worker.join(3)  # let a file that is being saved be finished
        if self.exporting():
            self.export_worker.join(3)
        self._mark_interrupted()
        logic.keep_awake(False)
        self.save_prefs()
        event.accept()


def run() -> None:
    try:
        # our own taskbar icon instead of Python's
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MY.HebrewVoiceTranscriber")
    except Exception:
        pass
    app = QApplication.instance() or QApplication(sys.argv)
    theme.apply(app)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    mutex = kernel.CreateMutexW(None, False, MUTEX)  # kept until the process ends
    if mutex and ctypes.get_last_error() == 183:  # already exists
        QMessageBox.information(None, APP_TITLE, "The program is already open. Use the window that is "
                                                 "on the taskbar.")
        return
    window = MainWindow()
    screen = QApplication.primaryScreen()
    area = screen.availableGeometry() if screen else None
    if area and needs_maximise(area.width(), area.height()):
        window.showMaximized()
    else:
        window.show()
    theme.dark_title_bar(window)
    app.exec()
