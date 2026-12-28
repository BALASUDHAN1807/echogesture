"""The parts of the window that draw themselves."""
import time

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractButton, QComboBox, QSizePolicy, QWidget

from desktop.paint import GROUND, NAVY, TRAIL, draw_rings, draw_trace, draw_trail
from desktop.verdict import name

AQUA, YELLOW, LINE = "#0b7f7b", "#ffc93c", "#c9d4de"


def _painter(widget):
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    return painter


def _grow(widget, change, length):
    """Calls ``change`` with a number from 0 to 1 that grows."""
    animation = QVariantAnimation(widget, startValue=0.0, endValue=1.0, duration=length)
    animation.setEasingCurve(QEasingCurve.OutCubic)
    animation.valueChanged.connect(change)
    animation.start()
    return animation


class Picker(QComboBox):
    """A choice with an arrow that fits the rest of the window."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter, x, y = _painter(self), self.width() - 20, self.height() / 2
        painter.setPen(QPen(QColor(NAVY), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.drawPolyline([QPointF(x - 4.5, y - 2), QPointF(x, y + 2.5), QPointF(x + 4.5, y - 2)])


class Stage(QWidget):
    """The camera picture, or the logo when there is none."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(420, 315)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAccessibleName("Camera")
        self._image, self._trail, self._mirrored = None, [], True
        self.state, self.count = "idle", ""
        self._part = 0.0
        self._animation = _grow(self, self._rings, 1400)

    def _rings(self, part):
        self._part = part
        self.update()

    def show_picture(self, rgb, frame, mirrored):
        height, width = rgb.shape[:2]
        self._image = QImage(rgb.data, width, height, 3 * width, QImage.Format_RGB888).copy()
        now = time.perf_counter()
        self._mirrored = mirrored
        self._trail = [*(t for t in self._trail if not mirrored or now - t[0] < TRAIL), (now, frame)]
        self.update()

    def clear(self):
        self._image, self._trail, self.count, self.state = None, [], "", "idle"
        self.update()

    def set_state(self, state):
        self.state = state
        self.update()

    def set_count(self, text):
        self.count = text
        self.update()

    def paintEvent(self, _):
        painter, area = _painter(self), QRectF(self.rect())
        shape = QPainterPath()
        shape.addRoundedRect(area, 14, 14)
        painter.fillPath(shape, QColor(NAVY))
        painter.setClipPath(shape)
        if self._image is None:
            draw_rings(painter, QRectF(0, 0, area.width(), area.height() * 0.62), self._part)
            return
        size = QSize(self._image.width(), self._image.height()).scaled(self.size(), Qt.KeepAspectRatio)
        box = QRectF((area.width() - size.width()) / 2, (area.height() - size.height()) / 2, size.width(), size.height())
        painter.save()
        if self._mirrored:
            painter.translate(area.width(), 0)
            painter.scale(-1, 1)
        painter.drawImage(box, self._image)
        draw_trail(painter, self._trail, lambda p: (box.x() + float(p[0]) * box.height(), box.y() + float(p[1]) * box.height()))
        painter.restore()
        if self.state != "idle":
            painter.setPen(QPen(QColor(YELLOW if self.state == "signing" else "#19b5b0"), 12))
            painter.drawPath(shape)
        if self.count:
            painter.setPen(QColor("white"))
            painter.setFont(QFont(self.font().family(), 96, QFont.Bold))
            painter.drawText(area, Qt.AlignCenter, self.count)


class TraceView(QWidget):
    """The sign that was just made, drawn step by step."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(190)
        self._trace, self._part, self._animation = None, 1.0, None
        self.setAccessibleName("The path that your fingertips made")

    def play(self, trace):
        self._trace = trace
        self._animation = _grow(self, self._draw, 900)

    def _draw(self, part):
        self._part = part
        self.update()

    def paintEvent(self, _):
        painter, area = _painter(self), QRectF(self.rect())
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(*GROUND))
        painter.drawRoundedRect(area, 10, 10)
        if self._trace:
            draw_trace(painter, area, self._trace, self._part)


class GuessBars(QWidget):
    """The three most likely words with their chances."""

    def __init__(self):
        super().__init__()
        self._guesses = []

    def show_guesses(self, guesses):
        self._guesses = guesses[:3]
        self.setFixedHeight(30 * len(self._guesses))
        self.setAccessibleName("What the app thinks it saw: " + ", ".join(f"{name(w)} {c:.0%}" for w, c in self._guesses))
        self.update()

    def paintEvent(self, _):
        painter, width = _painter(self), self.width()
        words, percent = min(170, width * 0.42), 48
        for i, (word, chance) in enumerate(self._guesses):
            y = 30 * i
            painter.setPen(QColor(NAVY))
            text = painter.fontMetrics().elidedText(name(word), Qt.ElideRight, int(words) - 8)
            painter.drawText(QRectF(0, y, words, 30), Qt.AlignVCenter | Qt.AlignLeft, text)
            painter.drawText(QRectF(width - percent, y, percent, 30), Qt.AlignVCenter | Qt.AlignRight, f"{chance:.0%}")
            bar = QRectF(words, y + 11, width - words - percent - 8, 8)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(LINE))
            painter.drawRoundedRect(bar, 4, 4)
            if bar.width() * chance >= 1:
                bar.setWidth(max(bar.width() * chance, 8))
                painter.setBrush(QColor(AQUA))
                painter.drawRoundedRect(bar, 4, 4)


class WordCard(QAbstractButton):
    """One word on the words page, with the drawing of the sign when it was collected."""
    WIDTH, HEIGHT = 158, 152

    def __init__(self, word, trace):
        super().__init__()
        self.word, self.trace = word, trace
        self.setMinimumWidth(self.WIDTH)
        self.setFixedHeight(self.HEIGHT)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(name(word) + (", done" if trace else ""))
        self.setToolTip(name(word))

    def paintEvent(self, _):
        painter = _painter(self)
        area = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        shape = QPainterPath()
        shape.addRoundedRect(area, 9, 9)
        painter.fillPath(shape, QColor("white"))
        painter.save()
        painter.setClipPath(shape)
        top = QRectF(area.x(), area.y(), area.width(), area.height() - 38)
        painter.fillRect(top, QColor(*GROUND) if self.trace else QColor("#e3e9f0"))
        if self.trace:
            draw_trace(painter, top, self.trace)
        painter.restore()
        font = QFont(self.font())
        font.setWeight(QFont.DemiBold)
        painter.setFont(font)
        painter.setPen(QColor(NAVY))
        label = QRectF(area.x() + 11, top.bottom(), area.width() - 18, 38)
        painter.drawText(label, Qt.AlignVCenter | Qt.AlignLeft, painter.fontMetrics().elidedText(name(self.word), Qt.ElideRight, int(label.width())))
        focus = self.hasFocus()
        painter.setPen(QPen(QColor(AQUA if focus else NAVY if self.underMouse() else LINE), 3 if focus else 1.6))
        painter.drawPath(shape)

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)
