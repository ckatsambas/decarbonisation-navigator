"""The vessel workbench (decision 0019): the app icon and the intelligence panel.

The steps stay on the horizontal route line above the workspace. On the right, the intelligence panel
says what the step means for this vessel, as a few cards that tell whether a figure is an input, a
calculated result or a recommendation. It folds away when the window is narrow.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..i18n import tr
from . import theme
from .widgets import label

ROUTE = "#6FB7B0"          # sea-glass: the planned route


def ship_path(r: QRectF) -> QPainterPath:
    """A cargo ship in side elevation, bow to the right: hull with sheer and a raked bow, the
    superstructure and funnel aft."""
    x, y, w, h = r.x(), r.y(), r.width(), r.height()
    deck = y + h * 0.48
    keel = y + h * 0.9
    p = QPainterPath(QPointF(x + w * 0.02, deck))
    p.lineTo(x + w * 0.9, deck - h * 0.03)                    # main deck with a little sheer
    p.lineTo(x + w * 0.99, deck - h * 0.08)                   # raked bow
    p.lineTo(x + w * 0.93, keel)
    p.lineTo(x + w * 0.08, keel)
    p.quadTo(x + w * 0.0, keel - h * 0.05, x + w * 0.02, deck)   # stern
    p.closeSubpath()
    p.addRect(QRectF(x + w * 0.07, y + h * 0.2, w * 0.15, deck - (y + h * 0.2)))     # superstructure
    p.addRect(QRectF(x + w * 0.1, y + h * 0.06, w * 0.05, h * 0.16))                 # funnel
    return p


def draw_compass(g: QPainter, size: int) -> None:
    """The compass rose of the lobby, on ocean blue: the app's icon (decision 0026)."""
    import math
    g.setRenderHint(QPainter.RenderHint.Antialiasing)
    g.setPen(Qt.PenStyle.NoPen)
    g.setBrush(QColor("#2F3F4B"))                                   # Glacier: ocean
    g.drawRoundedRect(QRectF(0, 0, size, size), size * 0.22, size * 0.22)
    small = size < 40
    cx, cy = size / 2, size * (0.5 if small else 0.54)
    r = size * (0.34 if small else 0.29)
    ring = QColor("#A3B5C2")                                        # ice-grey, as on the lobby
    pen = QPen(ring, max(size / 64 * (1.6 if small else 1.4), 1.0))
    g.setPen(pen)
    g.setBrush(Qt.BrushStyle.NoBrush)
    g.drawEllipse(QPointF(cx, cy), r, r)
    if not small:
        g.drawEllipse(QPointF(cx, cy), r * 0.62, r * 0.62)
    for i in range(16 if not small else 4):
        a = i * math.pi / (8 if not small else 2)
        major = small or i % 4 == 0
        ln = r * (1.2 if major else 1.07)
        g.drawLine(QPointF(cx + r * math.cos(a), cy + r * math.sin(a)), QPointF(cx + ln * math.cos(a), cy + ln * math.sin(a)))
    half = r * 0.2
    g.setPen(Qt.PenStyle.NoPen)
    north = QPainterPath(QPointF(cx, cy - r * 0.95))
    north.lineTo(cx - half, cy)
    north.lineTo(cx + half, cy)
    north.closeSubpath()
    g.setBrush(QColor("#C9DCE7"))                                   # ice: the needle north
    g.drawPath(north)
    south = QPainterPath(QPointF(cx, cy + r * 0.95))
    south.lineTo(cx - half, cy)
    south.lineTo(cx + half, cy)
    south.closeSubpath()
    g.setBrush(QColor("#7E93A3"))
    g.drawPath(south)
    if size >= 48:
        g.setPen(QColor("#C9DCE7"))
        g.setFont(theme.ui_font(size * 0.075, QFont.Weight.DemiBold))
        g.drawText(QRectF(cx - size * 0.1, cy - r * 1.2 - size * 0.13, size * 0.2, size * 0.11),
                   Qt.AlignmentFlag.AlignCenter, "N")


def app_icon() -> QIcon:
    """The window and taskbar icon: the lobby's compass rose."""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256, 512):
        pm = QPixmap(size, size)
        pm.fill(Qt.GlobalColor.transparent)
        g = QPainter(pm)
        draw_compass(g, size)
        g.end()
        icon.addPixmap(pm)
    return icon


@dataclass
class Insight:
    kind: str                 # input | calc | advice
    title: str
    value: str = ""
    text: str = ""


class InsightCard(QFrame):
    def __init__(self, it: Insight):
        super().__init__()
        self.setObjectName({"input": "InsightInput", "calc": "InsightCalc", "advice": "InsightAdvice"}[it.kind])
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 12, 16, 14)
        v.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(8)
        tag = label(tr(f"wb.kind.{it.kind}"), f"Tag{it.kind.capitalize()}")
        top.addWidget(tag)
        top.addStretch(1)
        v.addLayout(top)
        v.addWidget(label(it.title, "InsightTitle", wrap=True))
        if it.value:
            v.addWidget(label(it.value, "InsightValue", wrap=True))
        if it.text:
            v.addWidget(label(it.text, "InsightText", wrap=True))


WIDE = 1560                             # window width from which the panel opens by itself


class IntelPanel(QFrame):
    """The right zone: what the step means for this vessel. Collapses to a thin strip."""

    toggled = Signal(bool)

    def __init__(self):
        super().__init__()
        self.setObjectName("Intel")
        self.open = True
        self.manual = False                 # once the user toggles it, the width no longer decides
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.toggle = QToolButton()
        self.toggle.setObjectName("IntelToggle")
        self.toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle.clicked.connect(self._clicked)
        outer.addWidget(self.toggle, 0, Qt.AlignmentFlag.AlignTop)
        self.body = QWidget()
        bv = QVBoxLayout(self.body)
        bv.setContentsMargins(6, 22, 22, 18)
        bv.setSpacing(4)
        self.kicker = label("", "IntelKicker")
        bv.addWidget(self.kicker)
        self.heading = label("", "IntelHeading", wrap=True)
        bv.addWidget(self.heading)
        self.sub = label("", "IntelSub", wrap=True)
        bv.addWidget(self.sub)
        bv.addSpacing(12)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list = QWidget()
        self.list.setObjectName("IntelList")
        self.items = QVBoxLayout(self.list)
        self.items.setContentsMargins(0, 0, 0, 0)
        self.items.setSpacing(12)
        self.items.addStretch(1)
        scroll.setWidget(self.list)
        bv.addWidget(scroll, 1)
        outer.addWidget(self.body, 1)
        self.set_open(True)

    def sizeHint(self) -> QSize:
        return QSize(330 if self.open else 30, 600)

    def _clicked(self) -> None:
        self.manual = True
        self.set_open(not self.open)

    def fit(self, width: int) -> None:
        """Open only when the window leaves the workspace room for it, until the user decides."""
        on = width >= WIDE
        if not self.manual and on != self.open:
            self.set_open(on)

    def set_open(self, on: bool) -> None:
        self.open = on
        self.body.setVisible(on)
        self.setFixedWidth(330 if on else 30)
        self.toggle.setText("›" if on else "‹")
        self.toggle.setToolTip(tr("wb.hide") if on else tr("wb.show"))
        self.toggled.emit(on)

    def show_insights(self, heading: str, sub: str, items: list[Insight]) -> None:
        self.kicker.setText(tr("wb.intel"))
        self.heading.setText(heading)
        self.sub.setText(sub)
        while self.items.count() > 1:
            w = self.items.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        for k, it in enumerate(items):
            self.items.insertWidget(k, InsightCard(it))
