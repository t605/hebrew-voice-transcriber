"""Small reusable pieces of the window."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import (QBoxLayout, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from . import theme
from .logic import BADGE, State

STACK_BELOW = 1060  # narrower than this, the two top cards are shown one above the other


def label(text: str, name: str = "") -> QLabel:
    """A label that shows its text literally: never interpreted as rich text."""
    result = QLabel()
    result.setTextFormat(Qt.PlainText)
    result.setText(text)
    if name:
        result.setObjectName(name)
    return result


def hint(text: str) -> QLabel:
    result = label(text, "hint")
    result.setWordWrap(True)
    return result


def icon_label(name: str, colour: str = theme.TEXT2) -> QLabel:
    result = QLabel()
    result.setPixmap(theme.pixmap(name, colour))
    result.setFixedSize(20, 20)
    return result


class Card(QFrame):
    def __init__(self, title: str | None = None, icon: str | None = None):
        super().__init__()
        self.setObjectName("card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(16, 12, 16, 14)
        self.body.setSpacing(8)
        if title:
            row = QHBoxLayout()
            row.setSpacing(10)
            row.addWidget(icon_label(icon, "#8FB4FF"))
            row.addWidget(label(title, "cardTitle"))
            row.addStretch(1)
            self.body.addLayout(row)


class Badge(QLabel):
    """The status word with its dot: colour is never the only signal."""

    def __init__(self):
        super().__init__()
        self.setTextFormat(Qt.PlainText)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumWidth(120)
        self.setFixedHeight(36)
        self.kind = "ready"
        self.show_state(State.READY)

    def show_state(self, state: State) -> None:
        text, self.kind = BADGE[state]
        self.setText(text)
        self.setAccessibleName(f"Status: {text}")
        _, _, colour = theme.BADGE_COLOURS[self.kind]
        self.setStyleSheet(f"color: {colour}; font-weight: 600; padding: 0 16px 0 30px;")
        self.ensurePolished()
        self.setMinimumWidth(max(120, self.sizeHint().width()))  # the status word is never cut
        self.updateGeometry()
        self.update()

    def paintEvent(self, event):
        fill, edge, colour = theme.BADGE_COLOURS[self.kind]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor(edge), 1))
        painter.setBrush(QColor(fill))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 10, 10)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(colour))
        center = QPointF(17, self.height() / 2)
        if self.kind == "ready":
            painter.drawEllipse(center, 4.5, 4.5)
        elif self.kind == "busy":
            painter.drawPolygon([center + QPointF(-4, -6), center + QPointF(6, 0), center + QPointF(-4, 6)])
        elif self.kind == "warn":
            painter.drawRect(QRectF(center.x() - 5, center.y() - 5, 3.5, 10))
            painter.drawRect(QRectF(center.x() + 1.5, center.y() - 5, 3.5, 10))
        else:
            painter.drawPolygon([center + QPointF(0, -6), center + QPointF(6.5, 5), center + QPointF(-6.5, 5)])
        painter.end()
        super().paintEvent(event)


class PathEdit(QLineEdit):
    """A path field: a long path never widens the layout, and the tooltip shows all of it."""

    def __init__(self, placeholder: str = ""):
        super().__init__()
        self.setPlaceholderText(placeholder)
        self.setMinimumWidth(160)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.textChanged.connect(self.setToolTip)


class ComboBox(QComboBox):
    """Scrolling the page with the mouse wheel never changes a setting by accident."""

    def wheelEvent(self, event):
        event.ignore()

    def keyPressEvent(self, event):
        # Page Up / Down are for scrolling the page or the list of speakers, not for changing a choice
        if event.key() in (Qt.Key_PageUp, Qt.Key_PageDown) and not self.view().isVisible():
            event.ignore()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        colour = theme.TEXT if self.isEnabled() else theme.OFF_TEXT
        painter.setPen(QPen(QColor(colour), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        center = QPointF(self.width() - 16, self.height() / 2)
        painter.drawPolyline([center + QPointF(-4.5, -2), center + QPointF(0, 2.5), center + QPointF(4.5, -2)])
        painter.end()


class CheckBox(QCheckBox):
    """A check box with a clearly visible box and tick on the dark background."""

    BOX = 20

    def sizeHint(self):
        size = super().sizeHint()
        size.setWidth(size.width() + 12)
        size.setHeight(max(size.height(), self.BOX + 6))
        return size

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        on, enabled = self.isChecked(), self.isEnabled()
        box = QRectF(1, (self.height() - self.BOX) / 2, self.BOX, self.BOX)
        fill = theme.ACCENT if on and enabled else theme.OFF_BORDER if on else theme.FIELD
        edge = theme.TEXT if self.hasFocus() else theme.FIELD_BORDER
        painter.setPen(QPen(QColor(edge), 2 if self.hasFocus() else 1))
        painter.setBrush(QColor(fill))
        painter.drawRoundedRect(box, 5, 5)
        if on:
            tick = QPainterPath(box.topLeft() + QPointF(4.5, 10))
            tick.lineTo(box.topLeft() + QPointF(8.5, 14))
            tick.lineTo(box.topLeft() + QPointF(15.5, 6))
            painter.setPen(QPen(QColor(theme.MAIN), 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(tick)
        painter.setPen(QColor(theme.TEXT if enabled else theme.OFF_TEXT))
        font = self.font()
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(self.rect().adjusted(self.BOX + 12, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, self.text())
        painter.end()


class PageScroll(QScrollArea):
    def __init__(self, page: "Page"):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setWidget(page)

    def resizeEvent(self, event):
        self.widget().fit(self.viewport().width())
        super().resizeEvent(event)


class Page(QWidget):
    """The scrolling content: paints one static glow behind the header and stacks the top cards."""

    def __init__(self):
        super().__init__()
        self.responsive: list[QBoxLayout] = []  # side by side when wide, stacked when narrow
        self.narrow_hidden: list[QWidget] = []
        self.stacked = False
        self._wide_width = 0

    def fit(self, width: int) -> None:
        """Choose the arrangement for the visible width (never the page's own, which may be larger)."""
        if not self.stacked:  # what the side-by-side arrangement needs with this font and scaling
            self.ensurePolished()
            self._wide_width = self.layout().minimumSize().width()
        stacked = width < max(STACK_BELOW, self._wide_width)
        if stacked != self.stacked:
            self.stacked = stacked
            for layout in self.responsive:
                layout.setDirection(QBoxLayout.TopToBottom if stacked else QBoxLayout.LeftToRight)
            for widget in self.narrow_hidden:
                widget.setVisible(not stacked)
            self.layout().activate()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(theme.MAIN))
        for x, y, radius, colour, alpha in ((.62, 40, 520, theme.VIOLET, 55), (0.0, None, 620, theme.ACCENT, 34)):
            center = QPointF(self.width() * x, self.height() if y is None else y)
            glow = QRadialGradient(center, radius)
            near, far = QColor(colour), QColor(colour)
            near.setAlpha(alpha)
            far.setAlpha(0)
            glow.setColorAt(0, near)
            glow.setColorAt(1, far)
            painter.save()
            painter.translate(center)
            painter.scale(1.0, 0.3 if y is not None else 0.5)  # wide, flat glow
            painter.translate(-center)
            painter.fillRect(QRectF(center.x() - radius, center.y() - radius, 2 * radius, 2 * radius), glow)
            painter.restore()
        painter.end()
