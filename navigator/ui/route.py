"""The decarbonisation route: the visual anchor of step 03 (decision 0019).

The ticked measures drawn as a voyage on chart paper: from the baseline, through operational measures,
technical measures and alternative fuels, to the destination. Each waypoint sits at the emissions left
after the measures of that leg (cuts combined one after the other, so overlaps are not counted twice).
The FuelEU Maritime reductions for 2030, 2040 and 2050 are the limits, drawn in red.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy

from ..i18n import pct, tr
from . import theme
from .charts import AnimatedChart, Morph
from .maps import RED, mix

LEGS = (("operational", ("operation",)), ("technical", ("hull", "machinery", "wind", "propulsion", "capture")),
        ("fuels", ("fuel",)))


def legs(rows, shortlist) -> list[tuple[float, int]]:
    """Emissions left after each leg (share of the baseline) and how many measures it holds."""
    left, out = 1.0, []
    for _key, groups in LEGS:
        picked = [r for r in rows if r.ok and r.m.key in shortlist and r.m.group in groups]
        for r in picked:
            left *= max(0.0, 1.0 - float(r.cut[1]))
        out.append((left, len(picked)))
    return out


class DecarbRoute(AnimatedChart):
    def __init__(self):
        super().__init__(270)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._v = Morph()
        self.counts = [0, 0, 0]
        self.limits: dict[int, float] = {}

    def sizeHint(self) -> QSize:
        return QSize(820, 270)

    def set_data(self, steps: list[tuple[float, int]], limits: dict[int, float]) -> None:
        self.counts = [n for _v, n in steps]
        self.limits = limits
        self._v.set([1.0, *[v for v, _n in steps], steps[-1][0]], self._t)
        self._start()

    def paintEvent(self, _e) -> None:  # noqa: N802 - Qt API
        vals = self._v.at(self._t)
        if vals is None:
            return
        p = theme.current()
        g = self.painter()
        w, h = self.width(), self.height()
        left, right, top, bottom = 24, w - 150, 40, h - 46
        g.setPen(QPen(mix(p.grid, p.panel, 0.45), 1))          # chart grid
        for x in range(0, w, 24):
            g.drawLine(x, 0, x, h)
        for y in range(0, h, 24):
            g.drawLine(0, y, w, y)

        def y_of(share: float) -> float:
            return top + (1.0 - share) * (bottom - top)

        for year, red in sorted(self.limits.items()):            # the limits
            y = y_of(1.0 - red)
            g.setPen(QPen(QColor(RED), 1.4, Qt.PenStyle.DashLine))
            g.drawLine(QPointF(left, y), QPointF(right + 8, y))
            g.setFont(theme.ui_font(8.5, QFont.Weight.DemiBold))
            g.drawText(QRectF(right + 14, y - 10, 140, 20), Qt.AlignmentFlag.AlignVCenter,
                       tr("route.limit", year=year, r=pct(red, 0 if red * 100 % 1 == 0 else 1)))
        n = len(vals)
        xs = [left + (right - left) * i / (n - 1) for i in range(n)]
        pts = [QPointF(x, y_of(float(v))) for x, v in zip(xs, vals, strict=True)]
        track = QPainterPath(pts[0])
        for a, b in zip(pts, pts[1:], strict=False):                 # legs bend like a course change
            mid = QPointF((a.x() + b.x()) / 2, a.y())
            track.quadTo(mid, QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2))
            track.quadTo(QPointF((a.x() + b.x()) / 2, b.y()), b)
        g.setPen(QPen(QColor(p.accent), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        g.setBrush(Qt.BrushStyle.NoBrush)
        g.drawPath(track)
        names = ["start", "operational", "technical", "fuels", "target"]
        for i, (pt, key) in enumerate(zip(pts, names, strict=True)):
            last = i == n - 1
            g.setPen(QPen(QColor(p.accent), 2))
            g.setBrush(theme.c("panel"))
            g.drawEllipse(pt, 9 if last else 7, 9 if last else 7)
            if last:
                g.setBrush(QColor(p.accent))
                g.drawEllipse(pt, 4, 4)
            g.setPen(theme.c("text"))
            g.setFont(theme.ui_font(9.5, QFont.Weight.DemiBold))
            lx = min(max(pt.x() - 70, 4), w - 144)                 # keep the end labels inside
            g.drawText(QRectF(lx, 6, 140, 18), Qt.AlignmentFlag.AlignHCenter, tr(f"route.{key}"))
            g.setFont(theme.ui_font(8.5))
            g.setPen(theme.c("muted"))
            if 1 <= i <= 3:
                g.drawText(QRectF(pt.x() - 70, h - 40, 140, 16), Qt.AlignmentFlag.AlignHCenter,
                           tr("route.count", n=self.counts[i - 1]))
            cut = 1.0 - float(self._v.new[i])
            g.setFont(theme.ui_font(11 if last else 9.5, QFont.Weight.Bold if last else QFont.Weight.DemiBold))
            g.setPen(theme.c("text"))
            g.drawText(QRectF(pt.x() - 60, pt.y() + 12, 120, 20), Qt.AlignmentFlag.AlignHCenter,
                       "0%" if cut < 0.005 else f"−{pct(cut, 0)}")
        g.setPen(theme.c("faint"))
        g.setFont(theme.ui_font(8))
        g.drawText(QRectF(left, h - 20, w - left - 8, 16), Qt.AlignmentFlag.AlignLeft, tr("route.note"))
        g.end()
