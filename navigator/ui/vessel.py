"""The technical vessel profile: the visual anchor of step 01 (decisions 0019, 0022).

A three-dimensional model of the ship's type, seen from above the starboard bow and drawn with flat
shading: the hull in its bands (antifouling below the waterline, boot-top, topsides), the deck with the
cargo arrangement of its type (hatch covers, container stacks, tank-deck piping, gas spheres, or the
enclosed decks of ro-ro and passenger ships), the superstructure and funnel aft, the engine room shown
dashed through the side. The sea is a translucent plane with a chart grid, so the submerged hull shows
through; small waves move along it. Callouts carry the particulars the analysis uses. It is a schematic
of the type, not of the individual ship.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..i18n import num, tr
from . import anim, theme
from .maps import mix


def arrangement(cls_type: str) -> str:
    t = (cls_type or "").lower()
    for key, words in (("container", ("container",)), ("gas", ("gas", "lng", "lpg")),
                       ("tanker", ("tanker", "chemical", "oil")), ("passenger", ("passenger", "cruise", "ro_pax", "ferry")),
                       ("roro", ("ro_ro", "vehicle", "roro")), ("bulk", ("bulk",))):
        if any(w in t for w in words):
            return key
    return "general"


def shade(c: str | QColor, k: float) -> QColor:
    """The same colour, lit (k > 1) or in shadow (k < 1)."""
    q = QColor(c)
    return q.lighter(int(100 * k)) if k >= 1 else q.darker(int(100 / k))


# the ship's own colours, per theme: real ships are painted, so these are not the interface's tokens
SHIP = {
    "dark": {"sea": "#0D2420", "sea_line": "#3DDCAA", "hull": "#26312C", "boot": "#0E1311", "anti": "#6A3A2D",
             "deck": "#3A4842", "super": "#D7E0DB", "funnel": "#1A221F", "band": "#3DDCAA", "hatch": "#4B5C54",
             "edge": "#0A0D0C", "boxes": ["#2A7D66", "#3E4C46", "#7E8F87", "#1E5C4B", "#B86D2E", "#4FAE8E", "#55635C"],
             "foam": "#CFEFE3"},
    "light": {"sea": "#B4C4CF", "sea_line": "#2F3F4B", "hull": "#2F3F4B", "boot": "#1F2328", "anti": "#8C8A84",
              "deck": "#8FA3B1", "super": "#F7F9FA", "funnel": "#1F2328", "band": "#9FB9CA", "hatch": "#5E7486",
              "edge": "#1F2328", "boxes": ["#2F3F4B", "#6F8EA3", "#B3C7D4", "#8C8A84", "#46677F", "#B5ADA0"],
              "foam": "#F7F9FA"},
}


class VesselProfile(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(380)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.kind = "bulk"
        self.facts: dict[str, str] = {}
        self.title = ""
        self._phase = 0.0
        self._clock = QTimer(self, interval=50)
        self._clock.timeout.connect(self._tick)

    def sizeHint(self) -> QSize:
        return QSize(860, 380)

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

    # ------------------------------------------------------------------ motion
    def showEvent(self, e) -> None:  # noqa: N802 - Qt API
        super().showEvent(e)
        if anim.enabled():
            self._clock.start()

    def hideEvent(self, e) -> None:  # noqa: N802 - Qt API
        super().hideEvent(e)
        self._clock.stop()

    def _tick(self) -> None:
        self._phase = (self._phase + 0.01) % 1.0
        self.update()

    # ------------------------------------------------------------------ geometry
    def _setup(self) -> None:
        w, h = self.width(), self.height()
        self.L = min(w * 0.6, (h - 112) / 0.39)           # ship length on screen: it fits the funnel and keel
        self.B = self.L * 0.17                             # beam
        self.Z = self.L * 0.06                             # one unit of height = the hull's depth
        self.D, self.T = 1.0, 0.58                         # depth and draught (in hull depths)
        self.ox = (w - self.L * 0.98) / 2 + self.B * 0.3
        self.oy = 54 + 4.5 * self.Z

    def P(self, x: float, y: float, z: float) -> QPointF:  # noqa: N802 - a projection, named like one
        """Ship coordinates (x 0 = stern … 1 = bow, y −0.5 port … +0.5 starboard, z in hull depths) to
        the screen, seen from above the starboard bow."""
        return QPointF(self.ox + x * self.L * 0.98 - y * self.B * 0.95, self.oy + x * self.L * 0.07 + y * self.B * 0.62
                       - z * self.Z)

    @staticmethod
    def half_breadth(x: float, z: float) -> float:
        """Half the beam at length x and height z: full in the midbody, fining to the bow and a little to
        the transom, narrower towards the keel."""
        if x < 0.14:
            deck = 0.42 + 0.08 * (x / 0.14) ** 0.6
        elif x > 0.72:
            t = (x - 0.72) / 0.28
            deck = 0.5 * math.sqrt(max(0.0, 1 - t * t))
        else:
            deck = 0.5
        keel = deck * (0.86 if 0.16 < x < 0.7 else 0.6)
        return keel + (deck - keel) * min(max(z, 0.0), 1.0)

    def ends(self, z: float) -> tuple[float, float]:
        """Where the hull starts and ends at height z (raked bow, overhanging stern)."""
        return 0.035 * (1 - z), 0.955 + 0.045 * z

    def band(self, z1: float, z2: float, side: float = 1.0) -> QPolygonF:
        """The hull's side between two heights."""
        top, bottom = [], []
        a2, b2 = self.ends(z2)
        a1, b1 = self.ends(z1)
        n = 40
        for i in range(n + 1):
            x = a2 + (b2 - a2) * i / n
            top.append(self.P(x, side * self.half_breadth(x, z2), z2))
        for i in range(n, -1, -1):
            x = a1 + (b1 - a1) * i / n
            bottom.append(self.P(x, side * self.half_breadth(x, z1), z1))
        return QPolygonF(top + bottom)

    def deck_outline(self, z: float) -> QPolygonF:
        a, b = self.ends(z)
        n = 40
        pts = [self.P(a + (b - a) * i / n, self.half_breadth(a + (b - a) * i / n, z), z) for i in range(n + 1)]
        pts += [self.P(a + (b - a) * i / n, -self.half_breadth(a + (b - a) * i / n, z), z) for i in range(n, -1, -1)]
        return QPolygonF(pts)

    def box(self, g: QPainter, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, col,
            edge: QColor, top_k: float = 1.22, side_k: float = 1.0, front_k: float = 0.8) -> None:
        """A flat-shaded box: lit top, the starboard side, the forward face in shadow."""
        P = self.P  # noqa: N806
        g.setPen(QPen(edge, 0.8))
        g.setBrush(shade(col, side_k))
        g.drawPolygon(QPolygonF([P(x0, y1, z0), P(x1, y1, z0), P(x1, y1, z1), P(x0, y1, z1)]))
        g.setBrush(shade(col, front_k))
        g.drawPolygon(QPolygonF([P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1), P(x1, y0, z1)]))
        g.setBrush(shade(col, top_k))
        g.drawPolygon(QPolygonF([P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)]))

    # ------------------------------------------------------------------ drawing
    def paintEvent(self, _e) -> None:  # noqa: N802 - Qt API
        p = theme.current()
        c = SHIP["dark" if p.name == "dark" else "light"]
        g = QPainter(self)
        g.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._setup()
        edge = QColor(c["edge"])
        edge.setAlphaF(0.55)
        T, D = self.T, self.D  # noqa: N806
        # the sea: a plane at the waterline with a chart grid and slow waves
        g.fillRect(self.rect(), QColor(c["sea"]))
        line = QColor(c["sea_line"])
        line.setAlphaF(0.16)
        g.setPen(QPen(line, 1))
        for k in range(-12, 26):
            x = k * 0.1
            g.drawLine(self.P(x, -9, T), self.P(x, 9, T))
        for k in range(-18, 18):
            y = k * 0.5
            g.drawLine(self.P(-1.2, y, T), self.P(2.4, y, T))
        # the submerged hull, seen through the water
        under = QColor(c["anti"])
        under.setAlphaF(0.55)
        g.setPen(Qt.PenStyle.NoPen)
        g.setBrush(under)
        g.drawPolygon(self.band(0.0, T))
        # shadow and waves on the water
        shadow = QColor(c["edge"])
        shadow.setAlphaF(0.18)
        g.setBrush(shadow)
        g.drawPolygon(QPolygonF([self.P(x, y, T) for x, y in
                                 ((0.02, 0.62), (0.95, 0.62), (1.02, 0.9), (0.0, 0.9))]))
        foam = QColor(c["foam"])
        for k in range(4):                                         # bow wave and wake, moving aft
            t = (self._phase + k / 4) % 1.0
            a = 0.55 * (1 - t)
            foam.setAlphaF(a)
            g.setPen(QPen(foam, 1.4))
            path = QPainterPath(self.P(0.97 - t * 0.25, 0.04, T))
            path.quadTo(self.P(0.9 - t * 0.3, 0.5 + t * 0.4, T), self.P(0.8 - t * 0.35, 0.75 + t * 0.9, T))
            g.drawPath(path)
            path = QPainterPath(self.P(0.02, 0.4, T))
            path.quadTo(self.P(-0.06 - t * 0.12, 0.55 + t * 0.6, T), self.P(-0.18 - t * 0.1, 0.8 + t * 1.2, T))
            g.drawPath(path)
        # the hull above the water: boot-top, topsides, deck
        g.setPen(QPen(edge, 0.8))
        g.setBrush(QColor(c["boot"]))
        g.drawPolygon(self.band(T, T + 0.07))
        g.setBrush(QColor(c["hull"]))
        g.drawPolygon(self.band(T + 0.07, D))
        g.setBrush(QColor(c["deck"]))
        g.drawPolygon(self.deck_outline(D))
        sheer = QColor(c["super"])
        sheer.setAlphaF(0.55)
        g.setPen(QPen(sheer, 1.1))                                 # the sheer line catches the light
        a, b = self.ends(D)
        g.drawPolyline(QPolygonF([self.P(a + (b - a) * i / 40, self.half_breadth(a + (b - a) * i / 40, D), D)
                                  for i in range(41)]))
        # the engine room, dashed through the side
        er = QColor(c["super"])
        er.setAlphaF(0.6)
        g.setPen(QPen(er, 1, Qt.PenStyle.DashLine))
        g.setBrush(Qt.BrushStyle.NoBrush)
        ex0, ex1 = 0.05, 0.2
        g.drawPolygon(QPolygonF([self.P(ex0, self.half_breadth(ex0, 0.85), 0.85), self.P(ex1, self.half_breadth(ex1, 0.85), 0.85),
                                 self.P(ex1, self.half_breadth(ex1, 0.15), 0.15), self.P(ex0, self.half_breadth(ex0, 0.15), 0.15)]))
        # superstructure aft, then the cargo arrangement forward (drawn aft to fore: the bow is nearer)
        passenger = self.kind == "passenger"
        sx0, sx1 = 0.035, (0.62 if passenger else 0.15)
        sh = 1.6 if passenger else 1.9
        self.box(g, sx0, sx1, -0.4, 0.4, D, D + sh, c["super"], edge, top_k=1.04, front_k=0.86)
        win = QColor(c["edge"])
        win.setAlphaF(0.45)
        g.setPen(QPen(win, 1.1))
        decks = 5 if passenger else 4
        for k in range(1, decks):                                  # rows of windows on the side
            z = D + sh * k / decks
            g.drawLine(self.P(sx0 + 0.008, 0.4, z - 0.12), self.P(sx1 - 0.008, 0.4, z - 0.12))
        self.box(g, sx0 + 0.01, sx1 - (0.0 if passenger else 0.02), -0.5, 0.5, D + sh, D + sh + 0.22, c["super"], edge,
                 top_k=1.04, front_k=0.86)                         # the bridge deck, with wings
        fx0, fx1 = (0.06, 0.09) if not passenger else (0.3, 0.36)
        base = D + sh + 0.22                                       # the funnel, with the company band near the top
        self.box(g, fx0, fx1, -0.12, 0.12, base, base + 0.73, c["funnel"], edge, top_k=1.3)
        self.box(g, fx0, fx1, -0.12, 0.12, base + 0.73, base + 0.88, c["band"], edge, top_k=1.1)
        self.box(g, fx0, fx1, -0.12, 0.12, base + 0.88, base + 1.03, c["funnel"], edge, top_k=1.3)
        cargo = self._cargo(g, c, edge, sx1)
        # callouts
        if self.facts:
            w, h = self.width(), self.height()
            funnel_top = self.P((fx0 + fx1) / 2, 0.0, D + sh + 1.25)
            side = self.P(0.55, self.half_breadth(0.55, T + 0.04), T + 0.04)
            engine = self.P((ex0 + ex1) / 2, self.half_breadth(0.12, 0.5), 0.5)
            bow = self.P(0.97, self.half_breadth(0.97, T), T)
            g.setFont(theme.ui_font(9))
            self._callout(g, funnel_top, QPointF(funnel_top.x() + 40, 12), self.facts["co2"])
            self._callout(g, cargo, QPointF(cargo.x() + 60, 12), self.facts["cargo"])
            self._callout(g, engine, QPointF(engine.x() - 20, h - 36), self.facts["engine"])
            self._callout(g, side, QPointF(w * 0.5, h - 36), self.facts["speed"])
            self._callout(g, bow, QPointF(w * 0.8, h - 36), self.facts["distance"])
        g.setPen(theme.c("faint"))
        g.setFont(theme.ui_font(8))
        g.drawText(QRectF(10, 6, self.width() * 0.3, 16), Qt.AlignmentFlag.AlignLeft, tr("vp.note"))
        g.end()

    def _cargo(self, g: QPainter, c: dict, edge: QColor, start: float) -> QPointF:
        """The deck arrangement of the type; returns the point the cargo callout points at."""
        D = self.D  # noqa: N806
        x0, x1 = start + 0.04, 0.86
        kind = self.kind
        if kind in ("bulk", "general"):
            n = 7 if kind == "bulk" else 5
            gap = (x1 - x0) / n
            for k in range(n):
                a = x0 + k * gap + gap * 0.12
                self.box(g, a, a + gap * 0.76, -0.34, 0.34, D, D + 0.32, c["hatch"], edge)
                if kind == "general" and k < n - 1:                  # cranes between the holds
                    q = QColor(c["super"])
                    g.setPen(QPen(q, 2))
                    base = self.P(a + gap * 0.88, 0.0, D)
                    top = self.P(a + gap * 0.88, 0.0, D + 2.2)
                    g.drawLine(base, top)
                    g.drawLine(top, self.P(a + gap * 1.5, 0.15, D + 1.0))
            return self.P((x0 + x1) / 2, 0.0, D + 0.32)
        if kind == "container":
            bays = 11
            gap = (x1 - x0) / bays
            top = 0.0
            for k in range(bays):
                tiers = 3 + (k % 3 == 1) + (2 < k < 8) - (k == bays - 1)
                a = x0 + k * gap + gap * 0.06
                for t in range(tiers):                               # each tier its own box, colours mixed
                    col = c["boxes"][(k * 3 + t * 5) % len(c["boxes"])]
                    self.box(g, a, a + gap * 0.88, -0.42, 0.42, D + t * 0.45, D + (t + 1) * 0.45, col, edge)
                top = max(top, tiers)
            return self.P((x0 + x1) / 2, 0.0, D + top * 0.45)
        if kind == "tanker":
            pipe = QColor(c["super"])
            pipe.setAlphaF(0.85)
            for y in (-0.08, 0.0, 0.08):                              # cargo piping along the deck
                g.setPen(QPen(pipe, 1.6))
                g.drawLine(self.P(x0, y, D + 0.12), self.P(x1, y, D + 0.12))
            g.setPen(QPen(pipe, 1))
            g.drawLine(self.P(x0, 0.2, D + 0.3), self.P(x1, 0.2, D + 0.3))      # the catwalk
            mid = (x0 + x1) / 2
            self.box(g, mid - 0.03, mid + 0.03, -0.3, 0.3, D, D + 0.35, c["hatch"], edge)      # the manifold
            for k in range(6):
                xx = x0 + (x1 - x0) * (k + 0.5) / 6
                self.box(g, xx - 0.008, xx + 0.008, -0.04, 0.04, D, D + 0.25, c["super"], edge)
            return self.P(mid, 0.0, D + 0.35)
        if kind == "gas":
            n = 4
            gap = (x1 - x0) / n
            for k in range(n):                                       # Moss spheres, lit from above
                ctr = self.P(x0 + gap * (k + 0.5), 0.0, D + 0.25)
                r = min(gap * self.L * 0.4, self.B * 0.48)
                g.setPen(QPen(edge, 0.8))
                g.setBrush(shade(c["super"], 0.92))
                g.drawEllipse(ctr, r, r)
                g.setPen(Qt.PenStyle.NoPen)
                g.setBrush(shade(c["super"], 1.06))
                g.drawPie(QRectF(ctr.x() - r, ctr.y() - r, 2 * r, 2 * r), 30 * 16, 150 * 16)
            return self.P((x0 + x1) / 2, 0.0, D + 1.3)
        # ro-ro and passenger: the enclosed decks run most of the length
        end = 0.9 if kind == "roro" else 0.8
        self.box(g, start, end, -0.48, 0.48, D, D + (1.6 if kind == "roro" else 1.0), c["hatch"] if kind == "roro" else c["super"],
                 edge, top_k=1.15)
        return self.P((start + end) / 2, 0.0, D + 1.6)

    def _callout(self, g: QPainter, at: QPointF, box_at: QPointF, text: str) -> None:
        p = theme.current()
        g.setFont(theme.ui_font(9, QFont.Weight.Medium))
        fm = QFontMetricsF(g.font())
        tw = fm.horizontalAdvance(text) + 20
        box = QRectF(box_at.x() - tw / 2, box_at.y(), tw, 24)
        box.moveLeft(max(4, min(box.left(), self.width() - tw - 4)))
        end = QPointF(box.center().x(), box.bottom() if box.center().y() < at.y() else box.top())
        g.setPen(QPen(theme.c("muted"), 1))
        g.drawLine(at, end)
        g.setPen(Qt.PenStyle.NoPen)
        g.setBrush(theme.c("accent"))
        g.drawEllipse(at, 3, 3)
        g.setBrush(theme.c("panel"))
        g.setPen(QPen(mix(p.text, p.panel, 0.7), 1))
        g.drawRoundedRect(box, 8, 8)
        g.setPen(theme.c("text"))
        g.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
