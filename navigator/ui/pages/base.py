"""Page scaffolding: scrolling content with a title and lede, plus language/theme hooks."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QScrollArea, QVBoxLayout, QWidget

from ..widgets import Fold, ReadMore, TrLabel


class DotSheet(QWidget):
    """The sheet under a step: a faint grid of dots, so the glass panels have something to sit over
    (decision 0024)."""

    STEP = 18

    def paintEvent(self, e) -> None:  # noqa: N802 - Qt API
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF

        from .. import theme
        p = theme.current()
        col = QColor(p.text)
        col.setAlphaF(0.10 if p.name == "dark" else 0.09)
        g = QPainter(self)
        g.setPen(QPen(col, 1.2))
        r, k = e.rect(), self.STEP
        x0, y0 = r.left() - r.left() % k + k // 2, r.top() - r.top() % k + k // 2
        pts = QPolygonF([QPointF(x, y) for y in range(y0, r.bottom() + 1, k) for x in range(x0, r.right() + 1, k)])
        g.drawPoints(pts)
        g.end()


class Page(QScrollArea):
    title_key = ""
    lede_key = ""
    title_style = ("PageTitle", "PageLede")

    def __init__(self, state=None):
        super().__init__()
        self.setObjectName("Page")
        self.state = state
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)   # never clip a narrow workspace
        inner = DotSheet()
        inner.setObjectName("Content")
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(40, 28, 40, 40)
        self.lay.setSpacing(16)
        self.title_label = TrLabel(self.title_key, self.title_style[0], wrap=True)
        self.lay.addWidget(self.title_label)
        if self.lede_key:
            lede = TrLabel(self.lede_key, self.title_style[1], wrap=True)
            lede.setMaximumWidth(900)
            self.lay.addWidget(lede)
        self.setWidget(inner)

    def retranslate(self) -> None:
        """Redraw every bound label, then let the page update its own content."""
        for lab in self.findChildren(TrLabel):
            lab.retranslate()
        for w in [*self.findChildren(Fold), *self.findChildren(ReadMore)]:
            w.retranslate()
        self.on_language()

    def on_language(self) -> None:  # pragma: no cover - overridden where needed
        pass

    def on_theme(self) -> None:  # pragma: no cover - overridden where needed
        pass
