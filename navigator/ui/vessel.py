"""The technical vessel profile: the visual anchor of step 01 (decision 0019).

A side elevation drawn like a general-arrangement sketch on chart paper: the hull to the waterline, the
cargo arrangement of its type (hatch covers, tank deck, container bays, gas domes or passenger decks),
the superstructure and funnel aft, the engine room dashed. Callouts on the drawing carry the particulars
the analysis uses. It is a schematic of the type, not of the individual ship.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..i18n import num, tr
from . import theme
from .maps import mix


def arrangement(cls_type: str) -> str:
    t = (cls_type or "").lower()
    for key, words in (("container", ("container",)), ("gas", ("gas", "lng", "lpg")),
                       ("tanker", ("tanker", "chemical", "oil")), ("passenger", ("passenger", "cruise", "ro_pax", "ferry")),
                       ("roro", ("ro_ro", "vehicle", "roro")), ("bulk", ("bulk",))):
        if any(w in t for w in words):
            return key
    return "general"


class VesselProfile(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(330)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.kind = "bulk"
        self.facts: dict[str, str] = {}
        self.title = ""

    def sizeHint(self) -> QSize:
        return QSize(820, 330)

    def set_model(self, model, name: str = "") -> None:
        """Particulars from the calibrated ship model (options step)."""
        if model is None:
            self.facts = {}
            self.update()
            return
        prof, pw, cls = model.profile, model.power, model.cls
        self.kind = arrangement(cls.type)
        unit = cls.unit.upper() if cls.unit != "cbm" else "m³"
        cap = prof.capacity or 0
        self.facts = {
            "engine": tr("vp.engine", kw=num(pw.mcr_kw)),
            "cargo": tr("vp.cargo", v=num(cap), unit=unit) if cap else tr("vp.cargo.class", c=cls.label),
            "speed": tr("vp.speed", kn=num(pw.speed, 1), d=num(pw.hours_sea / 24)),
            "co2": tr("vp.co2", t=num(prof.emissions.co2.total)),
            "distance": tr("vp.distance", nm=num(pw.distance_nm)),
        }
        self.title = name
        self.update()

    # ------------------------------------------------------------------ drawing
    def paintEvent(self, _e) -> None:  # noqa: N802 - Qt API
        p = theme.current()
        g = QPainter(self)
        g.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        g.setPen(QPen(mix(p.grid, p.panel, 0.45), 1))           # drawing grid
        for x in range(0, w, 24):
            g.drawLine(x, 0, x, h)
        for y in range(0, h, 24):
            g.drawLine(0, y, w, y)
        ink = QColor(p.text)
        sea = QColor(p.ets)
        hull = QRectF(w * 0.08, h * 0.22, w * 0.84, h * 0.5)
        deck = hull.top() + hull.height() * 0.42
        keel = hull.bottom()
        wl = deck + (keel - deck) * 0.48
        # sea and waterline
        g.setPen(Qt.PenStyle.NoPen)
        g.setBrush(mix(p.ets, p.bg, 0.86))
        g.drawRect(QRectF(0, wl, w, h - wl))
        # hull
        x0, x1 = hull.left(), hull.right()
        shape = QPainterPath(QPointF(x0, deck))
        shape.lineTo(x1 - hull.width() * 0.06, deck - 6)
        shape.lineTo(x1, deck - 18)
        shape.lineTo(x1 - hull.width() * 0.07, keel)
        shape.lineTo(x0 + hull.width() * 0.07, keel)
        shape.quadTo(x0 - 6, keel - 14, x0, deck)
        shape.closeSubpath()
        g.setBrush(theme.c("panel"))
        g.setPen(QPen(ink, 1.8))
        g.drawPath(shape)
        under = QPainterPath()
        under.addRect(QRectF(0, wl, w, h))
        g.setPen(Qt.PenStyle.NoPen)
        g.setBrush(mix(p.ets, p.panel, 0.55))
        g.drawPath(shape.intersected(under))
        g.setBrush(Qt.BrushStyle.NoBrush)
        g.setPen(QPen(ink, 1.8))
        g.drawPath(shape)
        g.setPen(QPen(sea, 1.6))
        g.drawLine(QPointF(0, wl), QPointF(w, wl))
        # engine room (dashed) and superstructure aft
        er = QRectF(x0 + hull.width() * 0.07, deck + 8, hull.width() * 0.14, keel - deck - 16)
        g.setPen(QPen(ink, 1.1, Qt.PenStyle.DashLine))
        g.drawRect(er)
        sx = x0 + hull.width() * 0.05
        sw = hull.width() * (0.5 if self.kind == "passenger" else 0.13)
        sup_top = hull.top() - hull.height() * (0.12 if self.kind != "passenger" else 0.05)
        sup = QRectF(sx, sup_top, sw, deck - sup_top)
        g.setPen(QPen(ink, 1.6))
        g.setBrush(theme.c("panel"))
        g.drawRect(sup)
        g.drawRect(QRectF(sx - 8, sup_top, sw + 16, 7))               # bridge wings
        funnel = QRectF(sx + sw * 0.25, sup_top - hull.height() * 0.22, sw * (0.3 if self.kind != "passenger" else 0.08),
                        hull.height() * 0.22)
        g.drawRect(funnel)
        g.setPen(QPen(ink, 1))
        rows = 6 if self.kind == "passenger" else 3
        for k in range(1, rows):                                     # deck lines on the accommodation
            yy = sup_top + (deck - sup_top) * k / rows
            g.drawLine(QPointF(sx + 4, yy), QPointF(sx + sw - 4, yy))
        cargo = QRectF(sx + sw + hull.width() * 0.03, deck, x1 - hull.width() * 0.12 - (sx + sw + hull.width() * 0.03), 0)
        self._cargo(g, ink, cargo, deck, hull.height())
        # callouts
        g.setFont(theme.ui_font(9))
        anchors = {"funnel": QPointF(funnel.center().x(), funnel.top()),
                   "cargo": QPointF(cargo.center().x(), deck - hull.height() * 0.12),
                   "bridge": QPointF(sup.right(), sup.top() + 4),
                   "engine": QPointF(er.center().x(), er.bottom() - 4),
                   "bow": QPointF(x1 - hull.width() * 0.05, keel - 4)}
        if self.facts:
            self._callout(g, anchors["funnel"], QPointF(funnel.center().x() + 40, 26), self.facts["co2"])
            self._callout(g, anchors["cargo"], QPointF(cargo.center().x() - 60, 26), self.facts["cargo"])
            self._callout(g, anchors["bridge"], QPointF(w * 0.62, 26 + 34), self.facts["speed"], right=True)
            self._callout(g, anchors["engine"], QPointF(er.left(), h - 26), self.facts["engine"])
            self._callout(g, anchors["bow"], QPointF(w * 0.62, h - 26), self.facts["distance"])
        g.setPen(theme.c("faint"))
        g.setFont(theme.ui_font(8))
        g.drawText(QRectF(8, 4, w - 16, 16), Qt.AlignmentFlag.AlignRight, tr("vp.note"))
        g.end()

    def _cargo(self, g: QPainter, ink: QColor, area: QRectF, deck: float, hh: float) -> None:
        g.setPen(QPen(ink, 1.4))
        g.setBrush(theme.c("panel"))
        left, width = area.left(), area.width()
        if self.kind == "bulk" or self.kind == "general":
            n = 7 if self.kind == "bulk" else 4
            gap = width / n
            for k in range(n):
                g.drawRoundedRect(QRectF(left + k * gap + gap * 0.12, deck - hh * 0.09, gap * 0.76, hh * 0.09), 3, 3)
            if self.kind == "general":
                for k in range(1, n):
                    x = left + k * gap
                    g.drawLine(QPointF(x, deck), QPointF(x, deck - hh * 0.38))
                    g.drawLine(QPointF(x, deck - hh * 0.38), QPointF(x + gap * 0.45, deck - hh * 0.16))
        elif self.kind == "tanker":
            g.drawLine(QPointF(left, deck - hh * 0.06), QPointF(left + width, deck - hh * 0.06))
            g.drawLine(QPointF(left, deck - hh * 0.1), QPointF(left + width, deck - hh * 0.1))
            mid = left + width * 0.5
            g.drawRect(QRectF(mid - 14, deck - hh * 0.2, 28, hh * 0.2))
            for k in range(8):
                x = left + width * (k + 0.5) / 8
                g.drawLine(QPointF(x, deck), QPointF(x, deck - hh * 0.06))
        elif self.kind == "container":
            bays = 9
            gap = width / bays
            for k in range(bays):
                tiers = 3 + (k % 3 == 1) - (k == bays - 1)
                for t in range(tiers):
                    g.drawRect(QRectF(left + k * gap + 2, deck - (t + 1) * hh * 0.09, gap - 4, hh * 0.09))
        elif self.kind == "gas":
            n = 4
            gap = width / n
            for k in range(n):
                cx = left + gap * (k + 0.5)
                r = min(gap * 0.42, hh * 0.32)
                g.drawChord(QRectF(cx - r, deck - r, 2 * r, 2 * r), 0, 180 * 16)
        elif self.kind == "roro":
            g.drawRect(QRectF(left, deck - hh * 0.36, width, hh * 0.36))
            g.setPen(QPen(ink, 1))
            for k in range(1, 3):
                yy = deck - hh * 0.36 * k / 3
                g.drawLine(QPointF(left + 4, yy), QPointF(left + width - 4, yy))
        elif self.kind == "passenger":
            g.drawRect(QRectF(left, deck - hh * 0.22, width * 0.7, hh * 0.22))

    def _callout(self, g: QPainter, at: QPointF, box_at: QPointF, text: str, right: bool = False) -> None:
        p = theme.current()
        fm = QFontMetricsF(g.font())
        tw = fm.horizontalAdvance(text) + 18
        box = QRectF(box_at.x() - (tw if right else 0), box_at.y(), tw, 24)
        box.moveLeft(max(4, min(box.left(), self.width() - tw - 4)))
        end = QPointF(box.center().x(), box.bottom() if box.center().y() < at.y() else box.top())
        g.setPen(QPen(theme.c("muted"), 1))
        g.drawLine(at, end)
        g.setBrush(theme.c("text"))
        g.drawEllipse(at, 2.6, 2.6)
        g.setBrush(theme.c("panel"))
        g.setPen(QPen(mix(p.text, p.panel, 0.6), 1))
        g.drawRoundedRect(box, 6, 6)
        g.setPen(theme.c("text"))
        g.setFont(theme.ui_font(9, QFont.Weight.Medium))
        g.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
