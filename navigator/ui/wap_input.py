"""Inputs for WAP, the simple weighting method of step 4 (decision 0016).

One movement only: the items are cards on a ladder and are moved up or down (dragged, or with the small
arrows on each card). Higher = more important; cards on the same row are equally important; every empty
row between two cards makes the difference bigger (none: a little more, one: clearly, two: much, three
or more: very much more). Each word is a WAP range of "z times as important" (`engine.mcda.wap.from_rows`).

The page around it (decision 0016-8) asks one question at a time (`Stepper`), answers every move with a
donut of the shares (`ShareDonut`) and one plain sentence (`compare_sentence`), and keeps the technical
measures (ranges, ASI) for the last step.
"""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QSizePolicy, QToolTip, QVBoxLayout, QWidget

from ..engine.mcda import wap as WAP
from ..i18n import num, pct, tr
from . import theme
from .charts import AnimatedChart, Morph
from .maps import mix, ramp
from .widgets import label

LEVEL_OF = {"wap": "beginner", "bwm": "intermediate", "ahp": "advanced"}
GAP_TONE = {"little": 0.86, "clearly": 0.78, "much": 0.68, "very": 0.56}   # chip fill: mix(accent, panel, t)
MIN_CARD_W, MAX_CARD_W, CARD_GAP = 250, 320, 10


def rank_colors(res: WAP.WapResult | None, n: int) -> list[str]:
    """One hue for one picture, a distinct shade per item: the heaviest darkest (light theme) or brightest
    (dark theme); tied items take neighbouring shades so every slice stays visible."""
    shades = ramp(n)
    if res is None or len(res.weights) != n:
        return shades
    out = [shades[0]] * n
    for j, i in enumerate(np.argsort(-np.asarray(res.weights), kind="stable")):
        out[int(i)] = shades[j]
    return out


def ink(color: str) -> QColor:
    """A shade dark enough to read on the light theme, light enough on the dark one."""
    col = QColor(color)
    if theme.c("panel").lightness() < 128:
        h, s_, v, _a = col.getHsvF()
        return QColor.fromHsvF(h, min(s_, 0.45), max(v, 0.9))
    h, s_, v, _a = col.getHsvF()
    return QColor.fromHsvF(h, max(s_, 0.55), min(v, 0.5))


def compare_sentence(items: list[str], res: WAP.WapResult, name_of) -> str:
    """One plain sentence on what the answers mean: the top item against the next class."""
    if len(res.classes) <= 1:
        return tr("pri.wap.say.same")
    top, nxt = res.classes[0], res.classes[1]
    r = float(res.weights[top[0]] / max(res.weights[nxt[0]], 1e-9))
    names = lambda cls: " & ".join(name_of(items[i]) for i in cls)  # noqa: E731
    return tr("pri.wap.say", top=names(top), other=names(nxt), x=num(r, 1))


class Ladder(AnimatedChart):
    """Cards on rows; drag a card (or click its arrows) to another row."""

    changed = Signal()
    GUTTER, ROW_H, CARD_H, PAD, ARROWS = 168, 64, 52, 10, 18

    def __init__(self, items: list[str], name_of):
        self.items, self.name_of = items, name_of
        self.n_rows = max(len(items) + 2, 5)
        super().__init__(self.PAD * 2 + self.n_rows * self.ROW_H)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self.rows = {k: 0 for k in items}
        self.res: WAP.WapResult | None = None
        self.colors: list[str] = ramp(1) * len(items)
        self.tips: dict[str, str] = {}
        self._tops: list[float] = []
        self._pos = Morph()
        self._drag: tuple[str, float] | None = None          # item, grab offset in y
        self._drag_y = 0.0
        self._hover: str | None = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def sizeHint(self) -> QSize:
        return QSize(640, self.minimumHeight())

    # ---------------------------------------------------------------- geometry
    def _geometry(self) -> tuple[list[float], np.ndarray]:
        """Row tops (n_rows + 1) and card rectangles (x, y, w, h). Cards are never narrower than
        MIN_CARD_W, so names stay whole: a row with more tied cards than fit wraps onto a second line
        and grows taller."""
        out = np.zeros((len(self.items), 4))
        avail = max(self.width() - self.GUTTER - 6, MIN_CARD_W)
        per_line = max(1, int((avail + CARD_GAP) // (MIN_CARD_W + CARD_GAP)))
        w = min(MAX_CARD_W, (avail - CARD_GAP * (per_line - 1)) / per_line)
        tops, y = [], float(self.PAD)
        for r in range(self.n_rows):
            here = [k for k in self.items if self.rows[k] == r]
            lines = max(1, -(-len(here) // per_line))
            tops.append(y)
            for j, k in enumerate(here):
                line, col = divmod(j, per_line)
                out[self.items.index(k)] = (self.GUTTER + col * (w + CARD_GAP),
                                            y + (self.ROW_H - self.CARD_H) / 2 + line * (self.CARD_H + 8),
                                            w, self.CARD_H)
            y += self.ROW_H + (lines - 1) * (self.CARD_H + 8)
        tops.append(y)
        return tops, out

    def _fit_height(self) -> None:
        tops, _ = self._geometry()
        self._tops = tops
        h = int(tops[-1] + self.PAD)
        if self.minimumHeight() != h:
            self.setMinimumHeight(h)
            self.setMaximumHeight(h)

    def row_top(self, r: int) -> float:
        tops = self._tops or self._geometry()[0]
        return tops[min(r, len(tops) - 1)]

    def row_h(self, r: int) -> float:
        return self.row_top(r + 1) - self.row_top(r)

    def row_at(self, y: float) -> int:
        tops = self._tops or self._geometry()[0]
        for r in range(self.n_rows):
            if y < tops[r + 1]:
                return r
        return self.n_rows - 1

    def targets(self) -> np.ndarray:
        return self._geometry()[1]

    def _rects(self) -> np.ndarray:
        cur = self._pos.at(self._t)
        return self.targets() if cur is None or cur.shape != (len(self.items), 4) else cur

    def _snap(self) -> None:
        self._fit_height()
        t = self.targets()
        self._pos.old, self._pos.new = t, t.copy()
        self._t = 1.0
        self.update()

    def resizeEvent(self, e) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(e)
        self._snap()

    # ---------------------------------------------------------------- model
    def place(self, k: str, row: int, emit: bool = True) -> None:
        row = int(min(max(row, 0), self.n_rows - 1))
        if self.rows[k] == row:
            return
        old = self._rects().copy()
        self.rows[k] = row
        self._fit_height()
        self._pos.old, self._pos.new = old, self.targets()
        self._start()
        if emit:
            self.changed.emit()

    def move(self, k: str, d: int) -> None:
        self.place(k, self.rows[k] + d)

    def set_rows(self, rows: dict[str, int]) -> None:
        self.rows = {k: int(min(max(int(rows.get(k, 0)), 0), self.n_rows - 1)) for k in self.items}
        self._snap()

    def set_result(self, res: WAP.WapResult) -> None:
        self.res = res
        self.colors = rank_colors(res, len(self.items))
        self.update()

    # ---------------------------------------------------------------- painting
    def paintEvent(self, _e) -> None:  # noqa: N802 - Qt API
        p = theme.current()
        g = self.painter()
        w = self.width()
        target_row = self.row_at(self._drag_y + self.CARD_H / 2) if self._drag else None
        used = set(self.rows.values())
        for r in range(self.n_rows):                         # soft lanes; the drop lane lights up
            y = self.row_top(r)
            lane = QRectF(self.GUTTER - 8, y + 3, w - self.GUTTER + 6, self.row_h(r) - 6)
            g.setPen(Qt.PenStyle.NoPen)
            if r == target_row:
                g.setBrush(mix(p.accent, p.panel, 0.85))
                g.setPen(QPen(mix(p.accent, p.panel, 0.45), 1.2, Qt.PenStyle.DashLine))
            else:
                g.setBrush(mix(p.panel_alt, p.panel, 0.25 if r % 2 else 0.6))
            g.drawRoundedRect(lane, 10, 10)
            if r not in used and r != target_row and self._drag is None:
                g.setPen(theme.c("grid"))
                g.setFont(theme.ui_font(7.5))
                g.drawText(lane.adjusted(14, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, "· · ·")
        ax = self.GUTTER - 22                                 # the axis: more important at the top
        grad = QLinearGradient(0, self.PAD, 0, self.row_top(self.n_rows))
        grad.setColorAt(0, QColor(p.accent))
        grad.setColorAt(1, mix(p.accent, p.panel, 0.8))
        g.setPen(Qt.PenStyle.NoPen)
        g.setBrush(grad)
        g.drawRoundedRect(QRectF(ax - 2, self.PAD + 14, 4, self.row_top(self.n_rows) - self.PAD - 28), 2, 2)
        head = QPainterPath(QPointF(ax, self.PAD + 2))
        head.lineTo(ax - 6, self.PAD + 13)
        head.lineTo(ax + 6, self.PAD + 13)
        head.closeSubpath()
        g.fillPath(head, QColor(p.accent))
        right = Qt.AlignmentFlag.AlignRight
        g.setFont(theme.ui_font(7.5, QFont.Weight.Bold))
        g.setPen(QColor(p.accent))
        g.drawText(QRectF(0, self.PAD, ax - 12, 16), right | Qt.AlignmentFlag.AlignVCenter,
                   tr("pri.wap.more"))
        g.setPen(theme.c("faint"))
        g.drawText(QRectF(0, self.row_top(self.n_rows) - 18, ax - 12, 16), right | Qt.AlignmentFlag.AlignVCenter,
                   tr("pri.wap.less"))
        rows_used = sorted(used)                             # each step between two classes, as a word
        for a, b in zip(rows_used, rows_used[1:], strict=False):
            word = WAP.GAP_LEVELS[min(b - a - 1, len(WAP.GAP_LEVELS) - 1)]
            mid = (self.row_top(a) + self.row_h(a) / 2 + self.row_top(b) + self.row_h(b) / 2) / 2
            text = tr(f"pri.wap.gap.{word}")
            g.setFont(theme.ui_font(8, QFont.Weight.DemiBold))
            tw = QFontMetricsF(g.font()).horizontalAdvance(text) + 18
            chip = QRectF(max(ax - 10 - tw, 2), mid - 11, min(tw, ax - 12), 22)
            g.setPen(Qt.PenStyle.NoPen)
            g.setBrush(mix(p.accent, p.panel, GAP_TONE[word]))
            g.drawRoundedRect(chip, 11, 11)
            g.setPen(QColor(p.accent).darker(115) if GAP_TONE[word] > 0.6 else QColor(p.accent_text))
            g.drawText(chip, Qt.AlignmentFlag.AlignCenter, text)
            g.setPen(QPen(QColor(p.accent), 1.4))
            g.drawLine(QPointF(chip.right(), mid), QPointF(ax - 3, mid))
        rects = self._rects()
        dragged = self._drag[0] if self._drag else None
        best = int(np.argmax(self.res.weights)) if self.res is not None and len(self.res.classes) > 1 else -1
        for k in [k for k in self.items if k != dragged] + ([dragged] if dragged else []):
            i = self.items.index(k)
            x, y, cw, ch = rects[i]
            if k == dragged:
                y = self._drag_y
            self._card(g, k, i, QRectF(x, y, cw, ch), i == best, k == dragged)
        g.end()

    def _card(self, g, k: str, i: int, r: QRectF, emph: bool, lifted: bool) -> None:
        p = theme.current()
        col = QColor(self.colors[i])
        hot = lifted or k == self._hover
        g.setPen(Qt.PenStyle.NoPen)                           # shadow
        g.setBrush(QColor(0, 0, 0, 46 if lifted else 16))
        g.drawRoundedRect(r.translated(0, 4 if lifted else 1.5), 11, 11)
        g.setBrush(theme.c("panel"))
        g.setPen(QPen(col if hot else theme.c("border"), 1.6 if hot else 1))
        g.drawRoundedRect(r, 11, 11)
        g.setPen(Qt.PenStyle.NoPen)                           # the shade of its class, as a side bar
        g.setBrush(col)
        g.drawRoundedRect(QRectF(r.left() + 1, r.top() + 1, 6, r.height() - 2), 3, 3)
        g.fillRect(QRectF(r.left() + 4, r.top() + 1, 3, r.height() - 2), col)
        inner = r.adjusted(18, 4, -self.ARROWS - 10, -4)
        value = pct(float(self.res.weights[i]), 0) if self.res is not None else ""
        g.setFont(theme.ui_font(13, QFont.Weight.Bold))
        vw = QFontMetricsF(g.font()).horizontalAdvance(value) + 10
        g.setPen(ink(col.name()))
        g.drawText(QRectF(inner.right() - vw, inner.top(), vw, inner.height()),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, value)
        g.setFont(theme.ui_font(10, QFont.Weight.DemiBold if emph else QFont.Weight.Normal))
        g.setPen(theme.c("text"))
        box = QRectF(inner.left(), inner.top(), inner.width() - vw, inner.height())
        fm = QFontMetricsF(g.font())
        name = self.name_of(k)
        flags = Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap
        if fm.boundingRect(box, int(flags), name).height() > box.height() + 1:   # never expected; safety
            name = fm.elidedText(name, Qt.TextElideMode.ElideRight, box.width() * 1.9)
        g.drawText(box, int(flags), name)
        del p
        ar = QRectF(r.right() - self.ARROWS - 5, r.top() + 4, self.ARROWS, r.height() - 8)
        for up in (True, False):                              # ▲ ▼, strong when the card is hovered
            ok = self.rows[k] > 0 if up else self.rows[k] < self.n_rows - 1
            c = QPointF(ar.center().x(), ar.top() + ar.height() * (0.27 if up else 0.73))
            s = -1 if up else 1
            tri = QPainterPath(QPointF(c.x(), c.y() + 3.5 * s))
            tri.lineTo(c.x() - 4.5, c.y() - 2.5 * s)
            tri.lineTo(c.x() + 4.5, c.y() - 2.5 * s)
            tri.closeSubpath()
            g.fillPath(tri, (ink(col.name()) if hot else theme.c("faint")) if ok else theme.c("grid"))

    # ---------------------------------------------------------------- mouse
    def _hit(self, pos: QPointF) -> tuple[str | None, int]:
        """The card under the mouse and −1 / +1 for its up / down arrow (0 = the card itself)."""
        rects = self._rects()
        for i in range(len(self.items) - 1, -1, -1):
            x, y, w, h = rects[i]
            if QRectF(x, y, w, h).contains(pos):
                if pos.x() >= x + w - self.ARROWS - 8:
                    return self.items[i], (-1 if pos.y() < y + h / 2 else 1)
                return self.items[i], 0
        return None, 0

    def mousePressEvent(self, e) -> None:  # noqa: N802 - Qt API
        k, arrow = self._hit(e.position())
        if k is None:
            return
        if arrow:
            self.move(k, arrow)
            return
        y = float(self._rects()[self.items.index(k)][1])
        self._drag = (k, e.position().y() - y)
        self._drag_y = y
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.update()

    def mouseMoveEvent(self, e) -> None:  # noqa: N802 - Qt API
        if self._drag is not None:
            self._drag_y = min(max(e.position().y() - self._drag[1], 0), self.height() - self.CARD_H)
            self.update()
            return
        k, arrow = self._hit(e.position())
        if k != self._hover:
            self._hover = k
            self.update()
        self.setCursor(Qt.CursorShape.PointingHandCursor if arrow else Qt.CursorShape.OpenHandCursor)
        if k is not None and self.tips.get(k):
            QToolTip.showText(e.globalPosition().toPoint(), f"<b>{self.name_of(k)}</b><br>{self.tips[k]}", self)

    def mouseReleaseEvent(self, _e) -> None:  # noqa: N802 - Qt API
        if self._drag is None:
            return
        k = self._drag[0]
        row = self.row_at(self._drag_y + self.CARD_H / 2)
        old = self._rects().copy()
        old[self.items.index(k), 1] = self._drag_y           # ease on from where the card was dropped
        self._drag = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        moved = row != self.rows[k]
        self.rows[k] = row
        self._pos.old, self._pos.new = old, self.targets()
        self._start()
        if moved:
            self.changed.emit()

    def leaveEvent(self, _e) -> None:  # noqa: N802 - Qt API
        self._hover = None
        self.update()


class ShareDonut(AnimatedChart):
    """How the weight is shared out, redrawn (eased) on every move; the heaviest item in the middle."""

    def __init__(self):
        super().__init__(250)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._v = Morph()
        self.names: list[str] = []
        self.colors: list[str] = []

    def sizeHint(self) -> QSize:
        return QSize(300, 250)

    def set_data(self, names: list[str], values, colors: list[str]) -> None:
        if names != self.names:
            self._v = Morph()
        self.names, self.colors = list(names), list(colors)
        self._v.set(np.asarray(values, float), self._t, start=np.full(len(values), 1 / max(len(values), 1)))
        self._start()

    def paintEvent(self, _e) -> None:  # noqa: N802 - Qt API
        v = self._v.at(self._t)
        if v is None or not len(v):
            return
        p = theme.current()
        g = self.painter()
        size = min(self.height() - 10, self.width() - 10)
        outer = QRectF((self.width() - size) / 2, 5, size, size)
        ring = size * 0.17
        total = float(v.sum()) or 1.0
        start = 90.0
        for val, col in zip(v, self.colors, strict=True):
            span = 360.0 * float(val) / total
            pen = QPen(QColor(col), ring, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
            g.setPen(pen)
            rr = outer.adjusted(ring / 2, ring / 2, -ring / 2, -ring / 2)
            g.drawArc(rr, int(start * 16), int(-max(span - 1.2, 0.1) * 16))   # small gap between slices
            start -= span
        i = int(np.argmax(self._v.new))
        inner = outer.adjusted(ring + 8, ring + 8, -ring - 8, -ring - 8)
        g.setPen(ink(self.colors[i]))
        g.setFont(theme.ui_font(22, QFont.Weight.Bold))
        g.drawText(QRectF(inner.left(), inner.top() + inner.height() * 0.14, inner.width(), inner.height() * 0.45),
                   Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom, pct(float(self._v.new[i]), 0))
        g.setPen(theme.c("muted"))
        g.setFont(theme.ui_font(8.5))
        g.drawText(QRectF(inner.left() + 6, inner.top() + inner.height() * 0.6, inner.width() - 12, 34),
                   int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap),
                   self.names[i])
        del p
        g.end()


class TopTiles(AnimatedChart):
    """The three heaviest criteria as tiles: a large share and the name, in shades of one hue."""

    def __init__(self):
        super().__init__(104)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.items: list[tuple[str, str]] = []
        self.colors: list[str] = []
        self._v = Morph()

    def set_data(self, items: list[tuple[str, str, float]], colors: list[str]) -> None:
        if [k for k, _n, _v in items] != [k for k, _n in self.items]:
            self._v = Morph()
        self.items = [(k, n) for k, n, _v in items]
        self.colors = list(colors)
        self._v.set([v for _k, _n, v in items], self._t)
        self._start()

    def paintEvent(self, _e) -> None:  # noqa: N802 - Qt API
        v = self._v.at(self._t)
        if v is None or not self.items:
            return
        p = theme.current()
        g = self.painter()
        n, gap = len(self.items), 14
        w = (self.width() - gap * (n - 1)) / n
        for j, ((_k, name), val) in enumerate(zip(self.items, v, strict=True)):
            r = QRectF(j * (w + gap), 4, w, self.height() - 10)
            col = QColor(self.colors[j] if j < len(self.colors) else p.accent)
            g.setPen(Qt.PenStyle.NoPen)
            g.setBrush(QColor(0, 0, 0, 16))
            g.drawRoundedRect(r.translated(0, 2), 12, 12)
            g.setBrush(mix(col.name(), p.panel, 0.88))
            g.setPen(QPen(mix(col.name(), p.panel, 0.6), 1))
            g.drawRoundedRect(r, 12, 12)
            g.setPen(Qt.PenStyle.NoPen)
            g.setBrush(col)
            g.drawRoundedRect(QRectF(r.left() + 1, r.top() + 1, 6, r.height() - 2), 3, 3)
            g.fillRect(QRectF(r.left() + 4, r.top() + 1, 3, r.height() - 2), col)
            g.setPen(ink(col.name()))
            g.setFont(theme.ui_font(21, QFont.Weight.Bold))
            g.drawText(QRectF(r.left() + 20, r.top() + 8, r.width() - 30, 36),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, pct(float(val), 0))
            g.setFont(theme.ui_font(9.5))
            g.setPen(theme.c("text"))
            g.drawText(QRectF(r.left() + 20, r.top() + 46, r.width() - 30, r.height() - 50),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap), name)
        g.end()


class Stepper(QWidget):
    """Numbered steps in a row; done ones get a tick, the current one is filled. Click to go back/forth."""

    go = Signal(int)

    def __init__(self, keys: list[str]):
        super().__init__()
        self.keys = keys
        self.current, self.done = 0, set()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        self.buttons: list[QPushButton] = []
        for i in range(len(keys)):
            if i:
                line = QWidget()
                line.setObjectName("StepLine")
                line.setFixedHeight(2)
                line.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                h.addWidget(line, 1, Qt.AlignmentFlag.AlignVCenter)
            b = QPushButton()
            b.setObjectName("StepPill")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, i=i: self.go.emit(i))
            h.addWidget(b)
            self.buttons.append(b)
        self.retranslate()

    def set_state(self, current: int, done: set[int]) -> None:
        self.current, self.done = current, set(done)
        self.retranslate()

    def retranslate(self) -> None:
        for i, (b, k) in enumerate(zip(self.buttons, self.keys, strict=True)):
            mark = "✓" if i in self.done and i != self.current else str(i + 1)
            b.setText(f"{mark}  {tr(k)}")
            b.setProperty("state", "current" if i == self.current else "done" if i in self.done else "todo")
            b.style().unpolish(b)
            b.style().polish(b)


class WapBlock(QWidget):
    """The ladder with one line of instructions; same interface as the BWM and AHP blocks."""

    changed = Signal()

    def __init__(self, items: list[str], name_of):
        super().__init__()
        self.items = items
        self.name_of = name_of
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 30, 0, 0)                   # clear of the panel's reset button
        v.setSpacing(8)
        self.how = label("", "Faint", wrap=True)              # shown as the ⓘ tooltip of the page
        self.how.hide()
        v.addWidget(self.how)
        self.ladder = Ladder(items, name_of)
        self.ladder.changed.connect(self.changed)
        v.addWidget(self.ladder)
        self.retranslate()

    @property
    def rows(self) -> dict[str, int]:
        return self.ladder.rows

    def place(self, k: str, row: int) -> None:
        self.ladder.place(k, row)

    def move(self, k: str, d: int) -> None:
        self.ladder.move(k, d)

    def result(self) -> WAP.WapResult:
        classes, z = WAP.from_rows([self.ladder.rows[k] for k in self.items])
        return WAP.wap(len(self.items), classes, z)

    def set_weights(self, res: WAP.WapResult) -> None:
        self.ladder.set_result(res)

    def set_tips(self, tips: dict[str, str]) -> None:
        self.ladder.tips = dict(tips)

    def reset(self, emit: bool = True) -> None:
        """Back to the start: every item on the top row, all equally important."""
        self.ladder.set_rows({})
        if emit:
            self.changed.emit()

    def snapshot(self) -> dict:
        return {"rows": dict(self.ladder.rows)}

    def restore(self, d: dict | None) -> None:
        self.ladder.set_rows((d or {}).get("rows", {}))

    def retranslate(self) -> None:
        self.how.setText(tr("pri.wap.howto"))
        self.ladder.update()


class MethodChooser(QWidget):
    """Three cards: the method's short name, its full name and who it is for. Nothing else."""

    picked = Signal(str)

    def __init__(self):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(16)
        self.cards: dict[str, tuple] = {}
        for k in ("wap", "bwm", "ahp"):
            b = QPushButton()
            b.setObjectName("MethodCardMain" if k == "wap" else "MethodCard")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumHeight(170)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            b.clicked.connect(lambda _=False, k=k: self.picked.emit(k))
            v = QVBoxLayout(b)
            v.setContentsMargins(18, 22, 18, 20)
            v.setSpacing(6)
            short = label(k.upper(), "MethodShort")
            full = label("", "MethodFull", wrap=True)
            level = label("", "MethodLevelMain" if k == "wap" else "MethodLevel")
            v.addWidget(short)
            v.addWidget(full)
            v.addStretch(1)
            v.addWidget(level)
            for w in (short, full, level):
                w.setAlignment(Qt.AlignmentFlag.AlignCenter)
                w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            h.addWidget(b, 1)
            self.cards[k] = (b, short, full, level)
        self.retranslate()

    def retranslate(self) -> None:
        for k, (_b, _short, full, level) in self.cards.items():
            full.setText(tr(f"pri.full.{k}"))
            level.setText(tr(f"pri.level_of.{LEVEL_OF[k]}"))

