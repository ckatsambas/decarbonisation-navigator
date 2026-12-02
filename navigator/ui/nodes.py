"""A flow of nodes: how the analysis carries the vessel from emissions to a decision (decision 0021).

The same widget draws the project map (one column per step) and the detail inside a step (for example
the vessel's emissions splitting into the cost of each regulation). Links are as thick as the share
of the money or emissions they carry, and small particles run along the active ones, so the
direction of the analysis is visible. Hovering a node lights its links and dims the rest; clicking it
emits `picked`.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from . import anim, theme
from .charts import with_alpha


@dataclass
class Node:
    id: str
    col: int
    title: str
    value: str = ""
    sub: str = ""
    state: str = "done"          # done · current · open · locked
    color: str | None = None     # a mark on the left edge (a regulation's colour, for example)
    alert: bool = False          # the value is a limit or a warning
    target: int | None = None    # the step a click opens
    big: bool = False            # a node that carries the screen's main figure


@dataclass
class Link:
    a: str
    b: str
    weight: float = 0.35         # 0..1, the share it carries
    color: str | None = None


@dataclass
class Graph:
    nodes: list[Node] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)
    heads: list[str] = field(default_factory=list)       # a heading above each column


class NodeFlow(QWidget):
    picked = Signal(object)                              # the clicked node's target (or id)

    def __init__(self, min_h: int = 320, node_w: int = 200):
        super().__init__()
        self.setMinimumHeight(min_h)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.node_w = node_w
        self.g = Graph()
        self._rects: dict[str, QRectF] = {}
        self._hover: str | None = None
        self._phase = 0.0
        self._reveal = 1.0
        self._clock = QTimer(self, interval=33)
        self._clock.timeout.connect(self._step)
        self._in = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=700)
        self._in.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._in.valueChanged.connect(self._revealing)

    def sizeHint(self) -> QSize:
        return QSize(900, self.minimumHeight())

    # ------------------------------------------------------------------ data
    def set_graph(self, g: Graph, replay: bool = False) -> None:
        same = [n.id for n in g.nodes] == [n.id for n in self.g.nodes]
        self.g = g
        self._layout()
        if anim.enabled() and self.isVisible() and (replay or not same):
            self._in.stop()
            self._reveal = 0.0
            self._in.start()
        self.update()

    def showEvent(self, e) -> None:  # noqa: N802 - Qt API
        super().showEvent(e)
        if anim.enabled():
            self._clock.start()
            self._in.stop()
            self._reveal = 0.0
            self._in.start()

    def hideEvent(self, e) -> None:  # noqa: N802 - Qt API
        super().hideEvent(e)
        self._clock.stop()

    def _revealing(self, v) -> None:
        self._reveal = float(v)
        self.update()

    def _step(self) -> None:
        self._phase = (self._phase + 0.006) % 1.0
        self.update()

    def resizeEvent(self, e) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(e)
        self._layout()

    def _node_h(self, n: Node) -> float:
        return (86 if n.sub else 66) + (14 if n.big else 0)

    def _layout(self) -> None:
        self._rects = {}
        if not self.g.nodes:
            return
        cols = max(n.col for n in self.g.nodes) + 1
        top = 34 if self.g.heads else 10
        w, h = self.width(), self.height() - top - 10
        slot = w / cols
        nw = min(self.node_w, slot - 34)
        gap = 14

        def height(c: int) -> float:
            ns = [n for n in self.g.nodes if n.col == c]
            return sum(self._node_h(n) for n in ns) + gap * (len(ns) - 1)

        tallest = max(height(c) for c in range(cols))
        block = top + min(max(0.0, (h - tallest) / 2), 36)       # the block sits near the headings
        for c in range(cols):
            ns = [n for n in self.g.nodes if n.col == c]
            y = block + (tallest - height(c)) / 2
            x = slot * c + (slot - nw) / 2
            for n in ns:
                self._rects[n.id] = QRectF(x, y, nw, self._node_h(n))
                y += self._node_h(n) + gap

    # ------------------------------------------------------------------ painting
    def _visible(self, col: int, cols: int) -> float:
        """How far a column has appeared (columns come in one after another)."""
        span = 1.0 / max(cols, 1)
        return max(0.0, min(1.0, (self._reveal - col * span * 0.7) / (span * 1.3)))

    def _path(self, a: QRectF, b: QRectF) -> QPainterPath:
        p0 = QPointF(a.right(), a.center().y())
        p1 = QPointF(b.left(), b.center().y())
        dx = (p1.x() - p0.x()) * 0.62
        path = QPainterPath(p0)
        path.cubicTo(QPointF(p0.x() + dx, p0.y()), QPointF(p1.x() - dx, p1.y()), p1)
        return path

    def _lit(self, link: Link) -> bool | None:
        if self._hover is None:
            return None
        return self._hover in (link.a, link.b)

    def paintEvent(self, _e) -> None:  # noqa: N802 - Qt API
        if not self.g.nodes:
            return
        p = theme.current()
        g = QPainter(self)
        g.setRenderHint(QPainter.RenderHint.Antialiasing)
        g.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        cols = max(n.col for n in self.g.nodes) + 1
        by_id = {n.id: n for n in self.g.nodes}
        if self.g.heads:                                              # column headings
            g.setFont(theme.ui_font(8.5, QFont.Weight.DemiBold))
            slot = self.width() / cols
            for c, head in enumerate(self.g.heads[:cols]):
                g.setPen(with_alpha(p.muted, self._visible(c, cols)))
                g.drawText(QRectF(slot * c, 4, slot, 20), Qt.AlignmentFlag.AlignHCenter, head)
        # links first, under the nodes
        for link in self.g.links:
            if link.a not in self._rects or link.b not in self._rects:
                continue
            na, nb = by_id[link.a], by_id[link.b]
            vis = self._visible(nb.col, cols)
            if vis <= 0:
                continue
            path = self._path(self._rects[link.a], self._rects[link.b])
            g.setBrush(Qt.BrushStyle.NoBrush)
            live = nb.state != "locked" and na.state != "locked"
            lit = self._lit(link)
            col = QColor(link.color or (p.accent if live else p.border))
            alpha = (0.95 if lit else 0.12 if lit is False else 0.55 if live else 0.5) * vis
            width = 1.1 + 5 * max(0.0, min(1.0, link.weight))
            if live and link.weight > 0.05:
                g.setPen(QPen(with_alpha(col, alpha * 0.16), width + 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                g.drawPath(path)
            pen = QPen(with_alpha(col, alpha), width, Qt.PenStyle.SolidLine if live else Qt.PenStyle.DashLine,
                       Qt.PenCapStyle.FlatCap)
            g.setPen(pen)
            g.drawPath(path)
            if live and vis >= 1 and lit is not False and link.weight > 0.05:   # particles: the flow's direction
                g.setPen(Qt.PenStyle.NoPen)
                g.setBrush(with_alpha("#FFFFFF" if p.name == "dark" else p.accent, 0.85 if lit else 0.6))
                for k in range(3):
                    t = (self._phase * (1.6 + link.weight) + k / 3) % 1.0
                    g.drawEllipse(path.pointAtPercent(t), 2.2 + link.weight * 1.6, 2.2 + link.weight * 1.6)
        for n in self.g.nodes:
            r = self._rects.get(n.id)
            if r is None:
                continue
            vis = self._visible(n.col, cols)
            if vis <= 0:
                continue
            self._draw_node(g, n, r.translated(0, (1 - vis) * 14), vis)
        g.end()

    def _draw_node(self, g: QPainter, n: Node, r: QRectF, vis: float) -> None:
        p = theme.current()
        locked = n.state == "locked"
        dim = 0.42 if locked else 1.0
        if self._hover is not None and self._hover != n.id and not self._linked(n.id):
            dim *= 0.45
        a = vis * dim
        hot = n.state == "current" or self._hover == n.id
        if hot:                                                       # a soft halo round the active node
            for grow, al in ((10, 0.06), (5, 0.12)):
                g.setPen(Qt.PenStyle.NoPen)
                g.setBrush(with_alpha(p.accent, al * a))
                g.drawRoundedRect(r.adjusted(-grow, -grow, grow, grow), 14 + grow, 14 + grow)
        g.setBrush(with_alpha(p.panel_alt if hot else p.panel, max(a, 0.6 * vis)))
        g.setPen(QPen(with_alpha(p.accent if hot else (p.border if not locked else p.faint), a), 1.4 if hot else 1,
                      Qt.PenStyle.DashLine if locked else Qt.PenStyle.SolidLine))
        g.drawRoundedRect(r, 14, 14)
        if n.color:                                                   # the regulation's (or kind's) mark
            g.setPen(Qt.PenStyle.NoPen)
            g.setBrush(with_alpha(n.color, a))
            g.drawRoundedRect(QRectF(r.left() + 10, r.top() + 14, 3.5, r.height() - 28), 1.7, 1.7)
        x = r.left() + (22 if n.color else 16)
        w = r.right() - x - 12
        g.setFont(theme.ui_font(8.5))
        fm = QFontMetricsF(g.font())
        g.setPen(with_alpha(p.muted, a))
        g.drawText(QRectF(x, r.top() + 10, w, 16), Qt.AlignmentFlag.AlignLeft,
                   fm.elidedText(n.title, Qt.TextElideMode.ElideRight, w))
        size = 17 if n.big else 13.5
        g.setFont(theme.ui_font(size, QFont.Weight.DemiBold))
        fm = QFontMetricsF(g.font())
        while size > 10 and fm.horizontalAdvance(n.value or "–") > w:     # long names shrink before they elide
            size -= 0.5
            g.setFont(theme.ui_font(size, QFont.Weight.DemiBold))
            fm = QFontMetricsF(g.font())
        g.setPen(with_alpha(p.bad if n.alert else p.text, a))
        g.drawText(QRectF(x, r.top() + 27, w, size * 2), Qt.AlignmentFlag.AlignLeft,
                   fm.elidedText(n.value or "–", Qt.TextElideMode.ElideRight, w))
        if n.sub:
            g.setFont(theme.ui_font(8))
            fm = QFontMetricsF(g.font())
            g.setPen(with_alpha(p.faint, a))
            g.drawText(QRectF(x, r.bottom() - 26, w, 16), Qt.AlignmentFlag.AlignLeft,
                       fm.elidedText(n.sub, Qt.TextElideMode.ElideRight, w))
        # ports
        g.setPen(Qt.PenStyle.NoPen)
        g.setBrush(with_alpha(p.accent if not locked else p.faint, a))
        ins = any(lk.b == n.id for lk in self.g.links)
        outs = any(lk.a == n.id for lk in self.g.links)
        for pt, on in ((QPointF(r.left(), r.center().y()), ins), (QPointF(r.right(), r.center().y()), outs)):
            if on:
                g.drawEllipse(pt, 3, 3)

    def _linked(self, nid: str) -> bool:
        return any(self._hover in (lk.a, lk.b) and nid in (lk.a, lk.b) for lk in self.g.links)

    # ------------------------------------------------------------------ interaction
    def _at(self, pos) -> str | None:
        for nid, r in self._rects.items():
            if r.contains(pos):
                return nid
        return None

    def mouseMoveEvent(self, e) -> None:  # noqa: N802 - Qt API
        nid = self._at(e.position())
        node = next((n for n in self.g.nodes if n.id == nid), None)
        clickable = node is not None and node.target is not None and node.state != "locked"
        self.setCursor(Qt.CursorShape.PointingHandCursor if clickable else Qt.CursorShape.ArrowCursor)
        if nid != self._hover:
            self._hover = nid
            self.update()

    def leaveEvent(self, _e) -> None:  # noqa: N802 - Qt API
        self._hover = None
        self.update()

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802 - Qt API
        nid = self._at(e.position())
        node = next((n for n in self.g.nodes if n.id == nid), None)
        if node is not None and node.state != "locked" and e.button() == Qt.MouseButton.LeftButton:
            self.picked.emit(node.target if node.target is not None else node.id)
