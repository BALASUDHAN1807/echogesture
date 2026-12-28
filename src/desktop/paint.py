"""Drawings: the trail of the fingertips, the kept signs and the logo."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF

from desktop.detector import HANDS
from desktop.trace import BONES

NAVY, GROUND = "#0e1b3d", (9, 18, 41)
LEFT, RIGHT = (25, 181, 176), (255, 201, 60)        # the colours of the two hands
COLORS = (LEFT, RIGHT)
TRAIL = 0.9             # seconds that a trail stays


def _faded(color, strength):
    """The colour at a given strength over the dark ground. Solid, so that crossing lines do not make spots."""
    return QColor(*(round(g + (c - g) * strength) for c, g in zip(color, GROUND)))


def _line(painter, points, color, width):
    painter.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.drawPolyline(QPolygonF([QPointF(*p) for p in points]))


def draw_trail(painter, trail, place):
    """``trail`` holds the last (time, frame). ``place`` turns a point of a frame into a place on the screen."""
    for start, color in zip(HANDS, COLORS):
        for tip in (4, 8, 12, 16, 20):
            for i in range(1, len(trail)):
                a, b = trail[i - 1][1][start + tip], trail[i][1][start + tip]
                if a[2] and b[2]:
                    _line(painter, [place(a), place(b)], QColor(*color), (6 if tip == 8 else 3) * i / len(trail) + 0.5)


def draw_trace(painter, area, trace, up_to=1.0):
    """A kept sign, mirrored like people see themselves. ``up_to`` below 1 draws only the first part."""
    points = [p for hand in trace for p in hand["path"] + [q for e in hand["echoes"] for q in e["points"]] if p]
    if not points:
        return
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    w, h = area.width(), area.height()
    pad = min(w, h) * 0.12
    scale = min((w - 2 * pad) / max(max(xs) - min(xs), 60), (h - 2 * pad) / max(max(ys) - min(ys), 60))
    middle = area.center()

    def place(p):
        return (middle.x() - (p[0] - (min(xs) + max(xs)) / 2) * scale, middle.y() + (p[1] - (min(ys) + max(ys)) / 2) * scale)

    thick = max(min(w, h) / 75, 1.0)
    steps = len(trace[0]["path"])
    last = int(up_to * (steps - 1))
    for hand, color in zip(trace, COLORS):
        path = hand["path"]
        for s in range(1, min(last + 1, len(path))):
            if path[s] and path[s - 1]:
                _line(painter, [place(path[s - 1]), place(path[s])], _faded(color, 0.2 + 0.35 * s / steps), thick * 2.6)
    for hand, color in zip(trace, COLORS):
        echoes = hand["echoes"]
        for i, echo in enumerate(echoes):
            if echo["step"] <= last and all(echo["points"]):
                for bone in BONES:
                    _line(painter, [place(echo["points"][p]) for p in bone], _faded(color, 0.25 + 0.75 * (i + 1) / len(echoes)),
                          thick * (1.5 if i == len(echoes) - 1 else 1))


def draw_rings(painter, area, up_to=1.0):
    """The logo: two hands that open."""
    size, middle, parts = min(area.width() / 2.6, area.height() / 2.3), area.center(), 40
    for side, color in zip((-1, 1), COLORS):
        for ring, radius in enumerate((0.38, 0.55, 0.72, 0.87, 1)):
            main = ring == 3
            for i in range(int(parts * up_to)):
                ends = [math.pi * (0.08 + 0.84 * k / parts) for k in (i, i + 1)]
                _line(painter, [(middle.x() + side * size * (0.12 + radius * math.sin(a)), middle.y() - size * radius * math.cos(a)) for a in ends],
                      _faded(color, (1 if main else 0.5) * (0.3 + 0.7 * i / parts)), size * (0.1 if main else 0.035))


def logo(size):
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(NAVY))
    painter.drawRoundedRect(QRectF(0, 0, size, size), size * 0.2, size * 0.2)
    middle = size / 2
    for side, color in zip((-1, 1), COLORS):
        for radius in (0.17, 0.33):
            box = QRectF(middle - radius * size, middle - radius * size, 2 * radius * size, 2 * radius * size)
            painter.setPen(QPen(QColor(*color), size * 0.075, Qt.SolidLine, Qt.RoundCap))
            painter.setBrush(Qt.NoBrush)
            painter.drawArc(box, (270 if side > 0 else 180) * 16 + (8 if side > 0 else -8) * 16, 82 * 16)
    painter.end()
    return pixmap


def icon():
    return QIcon(logo(256))
