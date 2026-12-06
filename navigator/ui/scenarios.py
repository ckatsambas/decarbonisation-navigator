"""IMO NZF scenarios in pictures (decision 0027): the fan of the cost of doing nothing across scenarios
(step 2) and the options × scenarios grid for ranking and regret (step 5)."""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from . import theme
from .charts import AnimatedChart, Morph, glow, money_tick, nice_range, smooth, with_alpha
from .maps import ramp

LEGEND_W = 210


class ScenarioFan(AnimatedChart):
    """Annual cost of doing nothing in every scenario: the band from the lowest to the highest each year,
    one line per scenario, the chosen one drawn strong. A click on a line or a legend row picks it."""

    picked = Signal(str)

    def __init__(self):
        super().__init__(260)
        self.years: list[int] = []
        self.ids: list[str] = []
        self.names: list[str] = []
        self.totals: list[str] = []
        self.selected: str | None = None
        self._v = Morph()
        self._scale = Morph()
        self._ticks: list[float] = []
        self._hover_id: str | None = None
        self._rows: list[tuple[QRectF, str]] = []
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_data(self, years: list[int], series: list[tuple[str, str, list[float], str]], selected: str) -> None:
        """series: (id, name, annual € per year, total text)."""
        if list(years) != self.years or [s[0] for s in series] != self.ids:
            self._v.new = None
        self.years = list(years)
        self.ids = [s[0] for s in series]
        self.names = [s[1] for s in series]
        self.totals = [s[3] for s in series]
        self.selected = selected
        v = np.array([s[2] for s in series], float) if series else np.zeros((0, len(years)))
        self._v.set(v, self._t)
        if v.size:
            lo, hi, self._ticks = nice_range(min(0.0, float(v.min())), max(float(v.max()), 1.0))
            self._scale.set([lo, hi], self._t, start=[lo, hi])
        self._start()

    def set_selected(self, sid: str) -> None:
        self.selected = sid
        self.update()

    def _rect(self) -> QRectF:
        return QRectF(58, 14, self.width() - 70 - LEGEND_W, self.height() - 40)

    def _xy(self, r: QRectF, i: int, v: float, lo: float, span: float) -> QPointF:
        n = max(len(self.years) - 1, 1)
        return QPointF(r.left() + r.width() * i / n, r.bottom() - (v - lo) / span * r.height())

    def paintEvent(self, _e) -> None:  # noqa: N802 - Qt API
        v = self._v.at(self._t)
        if v is None or not len(self.years) or not len(v):
            return
        g = self.painter()
        p = theme.current()
        r = self._rect()
        lo, hi = self._scale.at(self._t)
        span = (hi - lo) or 1.0
        top_abs = max(abs(self._ticks[0]), abs(self._ticks[-1])) if self._ticks else hi
        g.setFont(theme.ui_font(8))
        for tv in self._ticks:
            y = r.bottom() - (tv - lo) / span * r.height()
            g.setPen(QPen(theme.c("grid"), 1, Qt.PenStyle.DotLine))
            g.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            g.setPen(theme.c("faint"))
            g.drawText(QRectF(0, y - 8, r.left() - 8, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       money_tick(tv, top_abs))
        n = len(self.years)
        every = max(1, math.ceil(n / max(r.width() / 48, 1)))
        for i, yr in enumerate(self.years):
            if i % every == 0 or i == n - 1:
                x = self._xy(r, i, lo, lo, span).x()
                g.drawText(QRectF(x - 20, r.bottom() + 5, 40, 16), Qt.AlignmentFlag.AlignCenter, str(yr))
        # the band: lowest to highest scenario each year
        lo_pts = [self._xy(r, i, float(v[:, i].min()), lo, span) for i in range(n)]
        hi_pts = [self._xy(r, i, float(v[:, i].max()), lo, span) for i in range(n)]
        band = smooth(hi_pts)
        low = smooth(list(reversed(lo_pts)))
        band.connectPath(low)
        band.closeSubpath()
        g.setPen(Qt.PenStyle.NoPen)
        g.setBrush(with_alpha(p.accent, 0.10))
        g.drawPath(band)
        # one line per scenario; the chosen one last and strong
        order = [k for k in range(len(self.ids)) if self.ids[k] != self.selected]
        order += [k for k in range(len(self.ids)) if self.ids[k] == self.selected]
        for k in order:
            path = smooth([self._xy(r, i, float(v[k, i]), lo, span) for i in range(n)])
            g.setBrush(Qt.BrushStyle.NoBrush)
            if self.ids[k] == self.selected:
                glow(g, path, p.accent, 2.4)
            else:
                hot = self.ids[k] == self._hover_id
                g.setPen(QPen(theme.c("text" if hot else "muted"), 1.8 if hot else 1.2))
                if not hot:
                    g.setOpacity(0.6)
                g.drawPath(path)
                g.setOpacity(1.0)
        # legend: one row per scenario with its total, highest first; rows are clickable
        self._rows = []
        x0 = r.right() + 22
        rank = sorted(range(len(self.ids)), key=lambda k: -float(self._v.new[k].sum()) if self._v.new is not None else 0)
        y = r.top() + 2
        fm_name = theme.ui_font(8.8)
        for k in rank:
            sid = self.ids[k]
            row = QRectF(x0 - 8, y - 4, LEGEND_W - 6, 38)
            self._rows.append((row, sid))
            chosen = sid == self.selected
            if chosen or sid == self._hover_id:
                g.setPen(Qt.PenStyle.NoPen)
                g.setBrush(with_alpha(p.accent, 0.12 if chosen else 0.06))
                g.drawRoundedRect(row, 6, 6)
            g.setPen(Qt.PenStyle.NoPen)
            g.setBrush(theme.c("accent") if chosen else with_alpha(p.muted, 0.7))
            g.drawRoundedRect(QRectF(x0, y + 7, 12, 3 if not chosen else 4), 1.5, 1.5)
            f = QFont(fm_name)
            f.setWeight(QFont.Weight.DemiBold if chosen else QFont.Weight.Normal)
            g.setFont(f)
            g.setPen(theme.c("text"))
            fm = QFontMetricsF(f)
            g.drawText(QPointF(x0 + 20, y + 12), fm.elidedText(self.names[k], Qt.TextElideMode.ElideRight, LEGEND_W - 40))
            g.setFont(theme.ui_font(8))
            g.setPen(theme.c("faint"))
            g.drawText(QPointF(x0 + 20, y + 27), self.totals[k])
            y += 42
        g.end()

    def _nearest(self, pos: QPointF) -> str | None:
        for row, sid in self._rows:
            if row.contains(pos):
                return sid
        v = self._v.new
        r = self._rect()
        if v is None or not r.adjusted(0, -8, 0, 8).contains(pos) or not len(self.years):
            return None
        lo, hi = self._scale.at(1.0)
        span = (hi - lo) or 1.0
        n = len(self.years)
        i = int(round((pos.x() - r.left()) / r.width() * max(n - 1, 1)))
        i = min(max(i, 0), n - 1)
        ys = [self._xy(r, i, float(v[k, i]), lo, span).y() for k in range(len(self.ids))]
        k = int(np.argmin([abs(y - pos.y()) for y in ys]))
        return self.ids[k] if abs(ys[k] - pos.y()) < 18 else None

    def mouseMoveEvent(self, e) -> None:  # noqa: N802 - Qt API
        sid = self._nearest(e.position())
        if sid != self._hover_id:
            self._hover_id = sid
            self.update()
        r = self._rect()
        v = self._v.new
        if v is not None and r.contains(e.position()) and self.years:
            n = len(self.years)
            i = min(max(int(round((e.position().x() - r.left()) / r.width() * max(n - 1, 1))), 0), n - 1)
            top = max(abs(self._ticks[0]), abs(self._ticks[-1])) if self._ticks else 1
            lines = "".join(f"<br>{self.names[k]}: {money_tick(float(v[k, i]), top)}" for k in range(len(self.ids)))
            QToolTip.showText(e.globalPosition().toPoint(), f"<b>{self.years[i]}</b>{lines}", self)

    def mousePressEvent(self, e) -> None:  # noqa: N802 - Qt API
        sid = self._nearest(e.position())
        if sid is not None:
            self.picked.emit(sid)

    def leaveEvent(self, _e) -> None:  # noqa: N802 - Qt API
        self._hover_id = None
        self.update()


class ScenarioGrid(QWidget):
    """Options (rows) × scenarios (columns). Each cell is shaded by its value on one hue, strongest for
    the cell that matters most (rank 1, or the largest regret), with its figure inside."""

    CELL_H = 34

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self.rows: list[str] = []
        self.cols: list[str] = []
        self.values = np.zeros((0, 0))
        self.texts: list[list[str]] = []
        self.tips: list[list[str]] = []
        self.strong_high = True
        self.mark_row: int | None = None
        self.side: list[str] = []
        self.side_title = ""

    def set_data(self, rows, cols, values, texts, tips, strong_high: bool, mark_row: int | None = None,
                 side: list[str] | None = None, side_title: str = "") -> None:
        self.rows, self.cols = list(rows), list(cols)
        self.values = np.asarray(values, float)
        self.texts, self.tips = texts, tips
        self.strong_high, self.mark_row = strong_high, mark_row
        self.side, self.side_title = list(side or []), side_title
        self.setFixedHeight(self._head() + self.CELL_H * len(self.rows) + 6)
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(640, self.height())

    def _head(self) -> int:
        return 44

    def _geom(self) -> tuple[float, float, float]:
        label_w = min(max(self.width() * 0.28, 150), 260)
        side_w = 120 if self.side else 0
        cell_w = (self.width() - label_w - side_w - 8) / max(len(self.cols), 1)
        return label_w, cell_w, side_w

    def paintEvent(self, _e) -> None:  # noqa: N802 - Qt API
        if not self.rows or not self.cols:
            return
        from PySide6.QtGui import QPainter
        g = QPainter(self)
        g.setRenderHint(QPainter.RenderHint.Antialiasing)
        g.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p = theme.current()
        label_w, cell_w, side_w = self._geom()
        head = self._head()
        shades = ramp(6)                                     # [0] stands out most … [5] softest
        v = self.values
        lo, hi = float(np.nanmin(v)), float(np.nanmax(v))
        span = (hi - lo) or 1.0
        g.setFont(theme.ui_font(8.3, QFont.Weight.DemiBold))
        g.setPen(theme.c("muted"))
        for j, c in enumerate(self.cols):
            g.drawText(QRectF(label_w + j * cell_w + 2, 0, cell_w - 4, head - 6),
                       Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom | Qt.TextFlag.TextWordWrap, c)
        if self.side:
            g.drawText(QRectF(label_w + len(self.cols) * cell_w + 8, 0, side_w - 8, head - 6),
                       Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom | Qt.TextFlag.TextWordWrap,
                       self.side_title)
        for i, name in enumerate(self.rows):
            y = head + i * self.CELL_H
            marked = i == self.mark_row
            f = theme.ui_font(8.8, QFont.Weight.DemiBold if marked else QFont.Weight.Normal)
            g.setFont(f)
            g.setPen(theme.c("text"))
            fm = QFontMetricsF(f)
            g.drawText(QRectF(10, y, label_w - 18, self.CELL_H), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                       fm.elidedText(name, Qt.TextElideMode.ElideRight, label_w - 22))
            for j in range(len(self.cols)):
                t = (v[i, j] - lo) / span
                strength = t if self.strong_high else 1 - t
                col = QColor(shades[int(round((1 - strength) * 5))])
                cell = QRectF(label_w + j * cell_w + 2, y + 2, cell_w - 4, self.CELL_H - 4)
                g.setPen(Qt.PenStyle.NoPen)
                g.setBrush(col)
                g.drawRoundedRect(cell, 4, 4)
                dark = col.lightnessF() < 0.55
                g.setPen(QColor("#FFFFFF") if dark else QColor("#14181B"))      # readable on any shade
                g.setFont(theme.ui_font(8.5))
                g.drawText(cell, Qt.AlignmentFlag.AlignCenter, self.texts[i][j])
            if self.side:
                g.setPen(theme.c("text"))
                g.setFont(f)
                g.drawText(QRectF(label_w + len(self.cols) * cell_w + 8, y, side_w - 8, self.CELL_H),
                           Qt.AlignmentFlag.AlignCenter, self.side[i])
            if marked:
                g.setPen(QPen(QColor(p.alert), 1.6))
                g.setBrush(Qt.BrushStyle.NoBrush)
                g.drawRoundedRect(QRectF(1, y + 1, self.width() - 2, self.CELL_H - 2), 6, 6)
        g.end()

    def mouseMoveEvent(self, e) -> None:  # noqa: N802 - Qt API
        if not self.rows:
            return
        label_w, cell_w, _ = self._geom()
        i = int((e.position().y() - self._head()) // self.CELL_H)
        j = int((e.position().x() - label_w) // cell_w)
        if 0 <= i < len(self.rows) and 0 <= j < len(self.cols) and self.tips:
            QToolTip.showText(e.globalPosition().toPoint(), self.tips[i][j], self)
