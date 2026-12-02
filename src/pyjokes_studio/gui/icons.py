"""Resolution-independent icons drawn with QPainter (no image assets, any theme colour)."""

from __future__ import annotations

import math
from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

Drawer = Callable[[QPainter, QColor], None]


def _star(p: QPainter, c: QColor, filled: bool) -> None:
    pts = []
    for i in range(10):
        r = 10.0 if i % 2 == 0 else 4.4
        a = -math.pi / 2 + i * math.pi / 5
        pts.append(QPointF(12 + r * math.cos(a), 12.8 + r * math.sin(a)))
    p.setBrush(c if filled else Qt.BrushStyle.NoBrush)
    p.drawPolygon(QPolygonF(pts))


def _spark(p: QPainter, c: QColor) -> None:
    path = QPainterPath()
    path.moveTo(12, 2.5)
    path.quadTo(13.5, 10.5, 21.5, 12)
    path.quadTo(13.5, 13.5, 12, 21.5)
    path.quadTo(10.5, 13.5, 2.5, 12)
    path.quadTo(10.5, 10.5, 12, 2.5)
    p.setBrush(c)
    p.drawPath(path)


def _refresh(p: QPainter, _c: QColor) -> None:
    p.drawArc(QRectF(4, 4, 16, 16), 40 * 16, 270 * 16)
    p.drawPolyline(QPolygonF([QPointF(15.5, 3.5), QPointF(19.5, 7.5), QPointF(14.5, 9)]))


def _copy(p: QPainter, _c: QColor) -> None:
    p.drawRoundedRect(QRectF(8.5, 8.5, 11, 11), 2, 2)
    p.drawPolyline(
        QPolygonF(
            [
                QPointF(15.5, 5.5),
                QPointF(15.5, 4.5),
                QPointF(5.5, 4.5),
                QPointF(4.5, 5.5),
                QPointF(4.5, 15.5),
                QPointF(5.5, 15.5),
            ]
        )
    )


def _code(p: QPainter, _c: QColor) -> None:
    p.drawPolyline(QPolygonF([QPointF(8, 6.5), QPointF(2.5, 12), QPointF(8, 17.5)]))
    p.drawPolyline(QPolygonF([QPointF(16, 6.5), QPointF(21.5, 12), QPointF(16, 17.5)]))
    p.drawLine(QPointF(13.5, 5), QPointF(10.5, 19))


def _calendar(p: QPainter, _c: QColor) -> None:
    p.drawRoundedRect(QRectF(3.5, 5, 17, 15.5), 3, 3)
    p.drawLine(QPointF(3.5, 10), QPointF(20.5, 10))
    p.drawLine(QPointF(8, 3), QPointF(8, 7))
    p.drawLine(QPointF(16, 3), QPointF(16, 7))


def _grid(p: QPainter, _c: QColor) -> None:
    for x in (4, 13.5):
        for y in (4, 13.5):
            p.drawRoundedRect(QRectF(x, y, 6.5, 6.5), 1.8, 1.8)


def _clock(p: QPainter, _c: QColor) -> None:
    p.drawEllipse(QRectF(3, 3, 18, 18))
    p.drawPolyline(QPolygonF([QPointF(12, 7), QPointF(12, 12), QPointF(15.5, 14)]))


def _sliders(p: QPainter, _c: QColor) -> None:
    for y, x in ((6, 8), (12, 16), (18, 10)):
        p.drawLine(QPointF(3, y), QPointF(21, y))
        p.setBrush(p.pen().color())
        p.drawEllipse(QPointF(x, y), 2.4, 2.4)
        p.setBrush(Qt.BrushStyle.NoBrush)


def _download(p: QPainter, _c: QColor) -> None:
    p.drawLine(QPointF(12, 3.5), QPointF(12, 15))
    p.drawPolyline(QPolygonF([QPointF(7, 10.5), QPointF(12, 15.5), QPointF(17, 10.5)]))
    p.drawPolyline(QPolygonF([QPointF(4, 16), QPointF(4, 20), QPointF(20, 20), QPointF(20, 16)]))


def _trash(p: QPainter, _c: QColor) -> None:
    p.drawLine(QPointF(4, 6.5), QPointF(20, 6.5))
    p.drawPolyline(
        QPolygonF([QPointF(9, 6.5), QPointF(9, 3.8), QPointF(15, 3.8), QPointF(15, 6.5)])
    )
    p.drawPolyline(
        QPolygonF([QPointF(6, 6.5), QPointF(7, 20.5), QPointF(17, 20.5), QPointF(18, 6.5)])
    )


def _search(p: QPainter, _c: QColor) -> None:
    p.drawEllipse(QRectF(3.5, 3.5, 12.5, 12.5))
    p.drawLine(QPointF(14.5, 14.5), QPointF(20.5, 20.5))


def _left(p: QPainter, _c: QColor) -> None:
    p.drawLine(QPointF(20, 12), QPointF(5, 12))
    p.drawPolyline(QPolygonF([QPointF(11, 6), QPointF(5, 12), QPointF(11, 18)]))


def _folder(p: QPainter, _c: QColor) -> None:
    p.drawPolygon(
        QPolygonF(
            [
                QPointF(3, 6.5),
                QPointF(9.5, 6.5),
                QPointF(11.5, 9),
                QPointF(21, 9),
                QPointF(21, 19.5),
                QPointF(3, 19.5),
            ]
        )
    )


def _external(p: QPainter, _c: QColor) -> None:
    p.drawPolyline(
        QPolygonF([QPointF(10, 5), QPointF(5, 5), QPointF(5, 19), QPointF(19, 19), QPointF(19, 14)])
    )
    p.drawLine(QPointF(12, 12), QPointF(20, 4))
    p.drawPolyline(QPolygonF([QPointF(14, 4), QPointF(20, 4), QPointF(20, 10)]))


_DRAWERS: dict[str, Drawer] = {
    "star": lambda p, c: _star(p, c, False),
    "star_filled": lambda p, c: _star(p, c, True),
    "spark": _spark,
    "refresh": _refresh,
    "copy": _copy,
    "code": _code,
    "calendar": _calendar,
    "grid": _grid,
    "clock": _clock,
    "sliders": _sliders,
    "download": _download,
    "trash": _trash,
    "search": _search,
    "left": _left,
    "folder": _folder,
    "external": _external,
}
ICON_NAMES = tuple(sorted(_DRAWERS))


def make_icon(name: str, color: str | QColor, size: int = 20) -> QIcon:
    """Render ``name`` in ``color``. Unknown names raise :class:`KeyError`."""
    drawer = _DRAWERS[name]
    qcolor = QColor(color)
    icon = QIcon()
    for scale in (1, 2):
        px = QPixmap(size * scale, size * scale)
        px.fill(Qt.GlobalColor.transparent)
        painter = QPainter(px)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(size * scale / 24, size * scale / 24)
        pen = QPen(qcolor, 1.9)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        drawer(painter, qcolor)
        painter.end()
        px.setDevicePixelRatio(scale)
        icon.addPixmap(px)
    return icon
