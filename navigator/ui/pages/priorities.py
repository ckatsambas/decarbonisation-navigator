"""Step 4 · Priorities: what matters most to the company, asked as simple comparisons.

The company first picks how it wants to answer (decision 0016): WAP, an order of importance with words
for the differences, is the simple and recommended way; the Best-Worst Method and AHP (decision 0010-2)
stay for advanced users. Nothing else shows until a method is picked. Each method works at two levels
of the criteria tree:
the five families, then the criteria inside "money" and "operations". Each question shows how far
apart the shortlisted options actually are on that family (swing weighting), because in an additive
model a weight means "how much this difference matters", not importance in the abstract.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ...engine.mcda import criteria as C
from ...engine.mcda import wap as WAP
from ...engine.mcda import weights as W
from ...i18n import eur_short, num, pct, tr
from .. import anim, theme
from ..charts import HBarChart, Switchable
from ..judgement import ClickScale, PairMatrix, WeightBar, ratio
from ..maps import family_colors, ramp, red
from ..radar import ProfileRadar
from ..wap_input import LEVEL_OF, MethodChooser, ShareDonut, Stepper, TopTiles, WapBlock, compare_sentence, rank_colors
from ..widgets import Panel, ReadMore, TrLabel, label
from .base import Page
from .position import Choice

LEVELS = {"families": list(C.FAMILIES), "money": ["npv", "capex"],
          "operations": ["offhire", "cargo", "availability", "safety"]}


def range_text(lo: float, hi: float) -> str:
    return f"{num(lo * 100, 1)}–{pct(hi, 1)}"


def item_name(key: str) -> str:
    return tr(f"fam.{key}") if key in C.FAMILIES else tr(f"crit.{key}")


class BwmBlock(QWidget):
    """BWM as a small table: ★ marks the most important item, ✕ the least; each other item gets two
    clicked judgements (how much less than ★, how much more than ✕) and shows its resulting weight."""

    changed = Signal()

    def __init__(self, items: list[str]):
        super().__init__()
        self.items = items
        self.best_key, self.worst_key = items[0], items[-1]
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(5)
        self.head_bo = label("", "Faint", wrap=True)
        self.head_ow = label("", "Faint", wrap=True)
        self.head_w = TrLabel("pri.col.weight", "Faint")
        star_h, cross_h = label("★", "Faint"), label("✕", "Faint")
        self.star_h, self.cross_h = star_h, cross_h
        g.addWidget(star_h, 0, 1, Qt.AlignmentFlag.AlignCenter)
        g.addWidget(cross_h, 0, 2, Qt.AlignmentFlag.AlignCenter)
        g.addWidget(self.head_bo, 0, 3)
        g.addWidget(self.head_ow, 0, 4)
        g.addWidget(self.head_w, 0, 5)
        self.names: dict[str, object] = {}
        self.stars: dict[str, QToolButton] = {}
        self.crosses: dict[str, QToolButton] = {}
        self.bo: dict[str, ClickScale] = {}
        self.ow: dict[str, ClickScale] = {}
        self.bars: dict[str, WeightBar] = {}
        for r, k in enumerate(items, start=1):
            self.names[k] = label("", "JudgeName")
            self.stars[k] = self._mark("★", "Star", lambda _=False, k=k: self.set_best(k))
            self.crosses[k] = self._mark("✕", "Cross", lambda _=False, k=k: self.set_worst(k))
            self.bo[k], self.ow[k], self.bars[k] = ClickScale(2), ClickScale(2), WeightBar()
            self.bo[k].changed.connect(self._judged)
            self.ow[k].changed.connect(self._judged)
            for c, w in enumerate((self.names[k], self.stars[k], self.crosses[k], self.bo[k], self.ow[k], self.bars[k])):
                g.addWidget(w, r, c)
        g.setColumnStretch(3, 1)
        g.setColumnStretch(4, 1)
        self.retranslate()

    @staticmethod
    def _mark(text: str, name: str, slot) -> QToolButton:
        b = QToolButton()
        b.setObjectName(name)
        b.setText(text)
        b.setCheckable(True)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def _judged(self) -> None:
        self._layout()
        self.changed.emit()

    def set_best(self, k: str, emit: bool = True) -> None:
        if k == self.worst_key:
            self.worst_key = self.best_key
        self.best_key = k
        self._layout()
        if emit:
            self.changed.emit()

    def set_worst(self, k: str, emit: bool = True) -> None:
        if k == self.best_key:
            self.best_key = self.worst_key
        self.worst_key = k
        self._layout()
        if emit:
            self.changed.emit()

    def _layout(self) -> None:
        b, w = self.best_key, self.worst_key
        for k in self.items:
            self.stars[k].setChecked(k == b)
            self.crosses[k].setChecked(k == w)
            self.bo[k].set_fixed(k == b)
            self.ow[k].set_fixed(k in (b, w), self.bo[w].value() if k == b else None)
        self.head_bo.setText(tr("pri.col.vs_best", best=item_name(b)))
        self.head_ow.setText(tr("pri.col.vs_worst", worst=item_name(w)))

    def set_weights(self, weights) -> None:
        top = int(np.argmax(weights))
        for i, k in enumerate(self.items):
            self.bars[k].set_value(float(weights[i]), i == top)

    def set_tips(self, tips: dict[str, str]) -> None:
        for k in self.items:
            self.names[k].setToolTip(tips.get(k, ""))

    def reset(self) -> None:
        """Back to the starting point: first item most, last least important, every comparison at 2."""
        self.best_key, self.worst_key = self.items[0], self.items[-1]
        for sc in (*self.bo.values(), *self.ow.values()):
            sc.set_value(2)
        self._layout()
        self.changed.emit()

    def result(self) -> W.WeightResult:
        b, w = self.best_key, self.worst_key
        bi, wi = self.items.index(b), self.items.index(w)
        a_b = [1.0 if k == b else float(self.bo[k].value()) for k in self.items]
        a_w = [1.0 if k == w else (a_b[wi] if k == b else float(self.ow[k].value())) for k in self.items]
        return W.bwm(bi, wi, a_b, a_w)

    def snapshot(self) -> dict:
        return {"best": self.best_key, "worst": self.worst_key,
                "bo": {k: s.value() for k, s in self.bo.items()}, "ow": {k: s.value() for k, s in self.ow.items()}}

    def restore(self, d: dict) -> None:
        if not d:
            return
        best, worst = d.get("best", self.items[0]), d.get("worst", self.items[-1])
        self.best_key = best if best in self.items else self.items[0]
        self.worst_key = worst if worst in self.items and worst != self.best_key else self.items[-1]
        for k, v in d.get("bo", {}).items():
            if k in self.bo:
                self.bo[k].set_value(v)
        for k, v in d.get("ow", {}).items():
            if k in self.ow:
                self.ow[k].set_value(v)
        self._layout()

    def retranslate(self) -> None:
        for k in self.items:
            self.names[k].setText(item_name(k))
            self.stars[k].setToolTip(tr("pri.best"))
            self.crosses[k].setToolTip(tr("pri.worst"))
        self.star_h.setToolTip(tr("pri.best"))
        self.cross_h.setToolTip(tr("pri.worst"))
        self.head_w.retranslate()
        self._layout()


class Pair:
    """One AHP answer (value −8…8; negative = the first item matters more) inside a PairMatrix."""

    def __init__(self, matrix: PairMatrix, key: tuple[int, int]):
        self.matrix, self.key = matrix, key

    def value(self) -> int:
        return self.matrix.values[self.key]

    def set_value(self, v: int, emit: bool = False) -> None:
        self.matrix.set_value(self.key, v, emit=emit)


class AhpBlock(QWidget):
    """Every pair once, in the comparison matrix; click a cell to answer."""

    changed = Signal()

    def __init__(self, items: list[str]):
        super().__init__()
        self.items = items
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.matrix = PairMatrix(items, item_name)
        self.matrix.changed.connect(self.changed)
        v.addWidget(self.matrix)
        self.how = TrLabel("pri.ahp.how", "Faint", wrap=True)
        v.addWidget(self.how)
        self.pairs = {key: Pair(self.matrix, key) for key in self.matrix.values}

    def reset(self) -> None:
        """Every pair back to equal importance."""
        for key in self.matrix.values:
            self.matrix.values[key] = 0
        self.matrix.update()
        self.changed.emit()

    def result(self) -> W.WeightResult:
        j = {key: ratio(v) for key, v in self.matrix.values.items()}
        return W.ahp(W.ahp_matrix(len(self.items), j))

    def set_weights(self, weights) -> None:
        self.matrix.set_weights(weights)

    def set_tips(self, tips: dict[str, str]) -> None:
        self.matrix.tips = dict(tips)

    def snapshot(self) -> dict:
        return {f"{i}-{k}": v for (i, k), v in self.matrix.values.items()}

    def restore(self, d: dict) -> None:
        for key, v in (d or {}).items():
            i, k = (int(x) for x in key.split("-"))
            if (i, k) in self.matrix.values:
                self.matrix.values[(i, k)] = int(v)
        self.matrix.update()

    def retranslate(self) -> None:
        self.how.retranslate()
        self.matrix.update()


class Level(Panel):
    changed = Signal()

    def __init__(self, key: str, items: list[str]):
        super().__init__(f"pri.level.{key}")
        self.key, self.items = key, items
        self.hint = label("", "Faint", wrap=True)          # only when there is nothing to compare yet
        self.hint.hide()
        self.body.addWidget(self.hint)
        self.reset_btn = QToolButton(self)                  # floats in the panel's top-right corner
        self.reset_btn.setObjectName("Reset")
        self.reset_btn.setText(tr("pri.reset.short"))
        self.reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_btn.clicked.connect(self.reset)
        self.wap, self.bwm, self.ahp = WapBlock(items, item_name), BwmBlock(items), AhpBlock(items)
        for b in (self.wap, self.bwm, self.ahp):
            self.body.addWidget(b)
            b.changed.connect(self.changed)
        self.status = label("", "Muted", wrap=True)
        self.body.addWidget(self.status)
        self.method = "wap"
        self.set_method("wap")
        self.retranslate_reset()

    def resizeEvent(self, e) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(e)
        self.reset_btn.adjustSize()
        self.reset_btn.move(self.width() - self.reset_btn.width() - 12, 8)
        self.reset_btn.raise_()

    def reset(self) -> None:
        """Reset this section's answers (only the method shown)."""
        self.block().reset()

    def retranslate_reset(self) -> None:
        self.reset_btn.setText(tr("pri.reset.short"))
        self.reset_btn.setToolTip(tr("pri.reset"))
        self.reset_btn.adjustSize()

    def block(self):
        return {"wap": self.wap, "bwm": self.bwm, "ahp": self.ahp}[self.method]

    def set_method(self, method: str) -> None:
        self.method = method
        for k, b in (("wap", self.wap), ("bwm", self.bwm), ("ahp", self.ahp)):
            b.setVisible(method == k)

    def set_tips(self, tips: dict[str, str]) -> None:
        for b in (self.wap, self.bwm, self.ahp):
            b.set_tips(tips)

    def result(self) -> W.WeightResult:
        return self.block().result()

    def show_status(self, r: W.WeightResult) -> None:
        if isinstance(r, WAP.WapResult):
            self.wap.set_weights(r)
            if len(r.classes) <= 1:
                self.status.setText(tr("pri.wap.all_same"))
                bad = False
            else:
                self.status.setText(tr(f"pri.wap.asi.{r.stability}", asi=num(r.asi, 3),
                                       spread=pct(float(r.mu.max()), 1)))
                bad = r.stability == "wide"
            self.status.setObjectName("Warn" if bad else "Muted")
        else:
            self.block().set_weights(r.weights)
            key = "pri.cons.ok" if r.acceptable else "pri.cons.bad"
            self.status.setText(tr(key, cr=num(r.consistency, 2), limit=num(r.threshold, 2)))
            self.status.setObjectName("Muted" if r.acceptable else "Warn")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)


class StepPriorities(Page):
    title_key = "step.4.q"
    lede_key = ""                                       # few words on screen; the how-to is in the ⓘ
    title_style = ("Question", "QuestionLede")

    changed = Signal()

    def __init__(self, state, options):
        super().__init__(state)
        self.options = options
        self.chosen: str | None = None                     # no method yet: only the chooser shows
        self.chooser_panel = Panel("pri.choose")
        self.chooser = MethodChooser()
        self.chooser.picked.connect(self._method)
        self.chooser_panel.body.addWidget(self.chooser)
        self.lay.addWidget(self.chooser_panel)

        self.top_bar = QWidget()                           # the method in use, and a way back to the cards
        top = QHBoxLayout(self.top_bar)
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(10)
        self.method = Choice([("wap", "pri.method.wap"), ("bwm", "pri.method.bwm"), ("ahp", "pri.method.ahp")])
        self.method.hide()                                  # kept for the method state; the cards choose
        self.method_badge = label("", "MethodBadge")
        top.addWidget(self.method_badge)
        self.method_tag = label("", "Faint")
        top.addWidget(self.method_tag)
        top.addStretch(1)
        self.change_btn = QPushButton()
        self.change_btn.setObjectName("Ghost")
        self.change_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.change_btn.clicked.connect(lambda: self._method(None))
        top.addWidget(self.change_btn)
        self.lay.addWidget(self.top_bar)

        # WAP asks one question at a time (decision 0016-8)
        self.stage, self.seen = 0, {0}
        self.stepper = Stepper(["pri.stage.families", "pri.stage.money", "pri.stage.operations", "pri.stage.result"])
        self.stepper.go.connect(self.go_stage)
        self.lay.addWidget(self.stepper)

        row = QHBoxLayout()
        row.setSpacing(16)
        left = QVBoxLayout()
        qrow = QHBoxLayout()
        self.stage_q = label("", "StageQuestion")
        qrow.addWidget(self.stage_q)
        qrow.addStretch(1)
        self.stage_head = QWidget()
        sv = QVBoxLayout(self.stage_head)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(2)
        sv.addLayout(qrow)
        sv.addWidget(ReadMore("pri.wap.howto"))
        left.addWidget(self.stage_head)
        self.left_lay = left
        self.levels = {k: Level(k, items) for k, items in LEVELS.items()}
        for lv in self.levels.values():
            left.addWidget(lv)
            lv.changed.connect(self.update_weights)
        left.addStretch(1)
        lw = QWidget()
        lw.setLayout(left)
        row.addWidget(lw, 3)

        right = QVBoxLayout()
        right.setSpacing(16)
        self.right_lay = right
        self.share_panel = Panel("pri.share")               # WAP: the shares, live
        self.donut = ShareDonut()
        self.share_panel.body.addWidget(self.donut)
        self.say = label("", "StageSay", wrap=True)
        self.share_panel.body.addWidget(self.say)
        self.share_panel.body.addStretch(1)
        right.addWidget(self.share_panel)

        rp = Panel("pri.result")
        self.result_panel = rp
        self.summary = label("", "StageQuestion", wrap=True)
        rp.body.addWidget(self.summary)
        self.tiles = TopTiles()
        rp.body.addWidget(self.tiles)
        self.chart = HBarChart()
        self.radar = ProfileRadar(grid=False, min_h=380)
        self.chart_views = Switchable([("▤", tr("view.bars"), self.chart), ("◎", tr("view.radar.simple"), self.radar)])
        rp.body.addWidget(self.chart_views)
        self.details_btn = QPushButton()
        self.details_btn.setObjectName("Link")
        self.details_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.details_btn.clicked.connect(lambda: self.show_details(self.details.isHidden()))
        rp.body.addWidget(self.details_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.details = QWidget()
        dl = QVBoxLayout(self.details)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(10)
        self.stability = label("", "Muted", wrap=True)
        dl.addWidget(self.stability)
        dl.addWidget(TrLabel("pri.compare", "SectionTitle"))
        self.cmp = QTableWidget(len(C.CRITERIA), 4)
        self.cmp.setObjectName("Ledger")
        self.cmp.verticalHeader().setVisible(False)
        self.cmp.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.cmp.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.cmp.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.cmp.setMinimumHeight(320)
        dl.addWidget(self.cmp)
        dl.addWidget(ReadMore("pri.compare.more"))
        dl.addWidget(ReadMore("pri.method.more"))
        rp.body.addWidget(self.details)
        rp.body.addStretch(1)
        right.addWidget(rp)
        right.addStretch(1)
        rw = QWidget()
        rw.setLayout(right)
        right.setContentsMargins(0, 0, 0, 0)
        row.addWidget(rw, 2)
        self.left_col, self.right_col = lw, rw
        self.work = QWidget()
        self.work.setLayout(row)
        row.setContentsMargins(0, 0, 0, 0)
        self.lay.addWidget(self.work)

        # WAP: the questions stack downwards; a finished one stays on screen above the next (decision 0023)
        self.wap_box = QWidget()
        wv = QVBoxLayout(self.wap_box)
        wv.setContentsMargins(0, 0, 0, 0)
        wv.setSpacing(18)
        wv.addWidget(ReadMore("pri.wap.howto"))
        self.rows: list[SimpleNamespace] = []
        for i in range(len(LEVELS)):
            frame = QFrame()
            frame.setObjectName("StageRow")
            rv = QVBoxLayout(frame)
            rv.setContentsMargins(20, 16, 20, 18)
            rv.setSpacing(12)
            head = QHBoxLayout()
            head.setSpacing(12)
            badge = label(str(i + 1), "StageNum")
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            head.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)
            q = label("", "StageQuestion", wrap=True)
            head.addWidget(q, 1)
            rv.addLayout(head)
            body = QHBoxLayout()
            body.setSpacing(16)
            slot = QVBoxLayout()
            slot.setContentsMargins(0, 0, 0, 0)
            body.addLayout(slot, 3)
            side = Panel("pri.share")
            donut = ShareDonut()
            say = label("", "StageSay", wrap=True)
            side.body.addWidget(donut)
            side.body.addWidget(say)
            side.body.addStretch(1)
            body.addWidget(side, 2)
            rv.addLayout(body)
            wv.addWidget(frame)
            self.rows.append(SimpleNamespace(frame=frame, badge=badge, q=q, slot=slot, donut=donut, say=say))
        self.wap_result = QVBoxLayout()
        self.wap_result.setContentsMargins(0, 0, 0, 0)
        wv.addLayout(self.wap_result)
        self.lay.addWidget(self.wap_box)

        self.nav = QWidget()                                # WAP: back / next
        nv = QHBoxLayout(self.nav)
        nv.setContentsMargins(0, 4, 0, 0)
        self.back_btn, self.next_btn = QPushButton(), QPushButton()
        self.back_btn.setObjectName("Ghost")
        self.next_btn.setObjectName("Primary")
        for b, d in ((self.back_btn, -1), (self.next_btn, 1)):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, d=d: self.go_stage(self.stage + d))
        nv.addWidget(self.back_btn)
        nv.addStretch(1)
        nv.addWidget(self.next_btn)
        self.lay.addWidget(self.nav)
        self.lay.addStretch(1)

        self.method.picked.connect(self._method)
        options.changed.connect(self.update_hints)
        self.weights = C.global_weights({f: 0.2 for f in C.FAMILIES}, {})
        self.results: dict[str, W.WeightResult] = {}
        self._show_chosen()
        self.update_hints()
        self.update_weights()

    # ------------------------------------------------------------------
    def _method(self, m: str | None) -> None:
        self.chosen = m if m in ("wap", "bwm", "ahp") else None
        self.method.set_value(self.chosen)
        for lv in self.levels.values():
            lv.set_method(self.chosen or "wap")             # before a choice: WAP with all tied = equal
        self._show_chosen()
        self.update_weights()

    def _show_chosen(self) -> None:
        on = self.chosen is not None
        wap = self.chosen == "wap"
        self.chooser_panel.setVisible(not on)
        self.top_bar.setVisible(on)
        self.work.setVisible(on)
        self.method_badge.setText(self.chosen.upper() if on else "")
        self.method_badge.setToolTip(tr(f"pri.full.{self.chosen}") if on else "")
        self.method_tag.setText(tr(f"pri.level_of.{LEVEL_OF[self.chosen]}") if on else "")
        self.change_btn.setText(tr("pri.change"))
        self.stepper.setVisible(on and wap)
        self.nav.setVisible(on and wap)
        self._place(wap)
        self.work.setVisible(on and not wap)
        self.wap_box.setVisible(on and wap)
        self.stage_head.setVisible(False)
        self.share_panel.setVisible(False)
        self.result_panel.setVisible(not wap or self.stage == 3)
        for i, (row, lv) in enumerate(zip(self.rows, self.levels.values(), strict=True)):
            lv.setVisible(True)
            lv.title.setVisible(not wap)
            lv.status.setVisible(not wap)
            row.frame.setVisible(wap and i <= self.stage)
            row.q.setText(tr(f"pri.stage.q.{list(LEVELS)[i]}"))
            current = i == self.stage
            for w, name in ((row.frame, "StageRowCurrent" if current else "StageRow"),
                            (row.badge, "StageNum" if current else "StageNumDone")):
                if w.objectName() != name:
                    w.setObjectName(name)
                    w.style().unpolish(w)
                    w.style().polish(w)
        self.summary.setVisible(wap)
        self.tiles.setVisible(wap)
        self.details_btn.setVisible(wap)
        if not wap:
            self.details.show()
        self.stepper.set_state(self.stage, self.seen)
        if wap and self.stage < 3:
            self.stage_q.setText(tr(f"pri.stage.q.{list(LEVELS)[self.stage]}"))
        self.back_btn.setText("← " + tr("pri.back"))
        self.back_btn.setVisible(self.stage > 0)
        self.next_btn.setText(tr("pri.next") + " →")
        self.next_btn.setVisible(self.stage < 3)
        self._details_label()

    def _place(self, wap: bool) -> None:
        """The ladders and the result sit in the stacked rows for WAP, in two columns for BWM and AHP."""
        for i, (row, lv) in enumerate(zip(self.rows, self.levels.values(), strict=True)):
            if wap and lv.parentWidget() is not row.frame:
                row.slot.addWidget(lv)
            elif not wap and lv.parentWidget() is row.frame:
                self.left_lay.insertWidget(1 + i, lv)
        if wap and self.result_panel.parentWidget() is not self.wap_box:
            self.wap_result.addWidget(self.result_panel)
        elif not wap and self.result_panel.parentWidget() is self.wap_box:
            self.right_lay.insertWidget(1, self.result_panel)

    def go_stage(self, i: int) -> None:
        before = self.stage
        self.stage = int(min(max(i, 0), 3))
        self.seen.add(self.stage)
        self.seen |= set(range(self.stage))
        if self.stage == 3:
            self.show_details(False)
        self._show_chosen()
        self._show_share()
        if self.chosen == "wap" and self.stage > before:            # the new question fades in below
            new = self.rows[self.stage].frame if self.stage < 3 else self.result_panel
            if anim.enabled():
                fx = QGraphicsOpacityEffect(new)
                new.setGraphicsEffect(fx)

                def fade(v: float, w=new, e=fx) -> None:
                    if w.graphicsEffect() is not e:                  # replaced or removed meanwhile
                        return
                    e.setOpacity(v)
                    if v >= 1.0:
                        w.setGraphicsEffect(None)
                anim.tween(new, 0.0, 1.0, fade, ms=260, key="_fade")
            QTimer.singleShot(60, lambda: self.ensureWidgetVisible(new, 0, 40))

    def show_details(self, on: bool) -> None:
        self.details.setVisible(on)
        self._details_label()

    def _details_label(self) -> None:
        self.details_btn.setText(("▾  " if not self.details.isHidden() else "▸  ") + tr("pri.details"))

    def _show_share(self) -> None:
        """WAP: the donut, legend and sentence of the question on screen."""
        if self.chosen != "wap" or not self.results:
            return
        for i, key in enumerate(LEVELS):                              # every question on screen keeps its own
            if i > self.stage or key not in self.results:
                continue
            items, res = LEVELS[key], self.results[key]
            self.rows[i].donut.set_data([item_name(k) for k in items], res.weights, rank_colors(res, len(items)))
            self.rows[i].say.setText(compare_sentence(items, res, item_name))

    def _show_summary(self) -> None:
        """WAP, last step: the three criteria that weigh most, and how stable the answers are."""
        w = np.asarray(self.weights)
        top = np.argsort(-w, kind="stable")[:3]
        self.summary.setText(tr("pri.summary"))
        shades = ramp(len(w))
        rank = np.empty(len(w), int)
        rank[np.argsort(-w, kind="stable")] = np.arange(len(w))
        self.tiles.set_data([(C.CRITERIA[i].key, tr(f"crit.{C.CRITERIA[i].key}"), float(w[i])) for i in top],
                            shades[:3])
        self.chart.bar_colors = [shades[rank[i]] for i in range(len(w))] if self.chosen == "wap" else None
        if all(isinstance(self.results.get(k), WAP.WapResult) for k in LEVELS):
            self.stability.setText(tr("pri.stability", **{k[0]: num(self.results[k].asi, 2) for k in LEVELS}))
            self.stability.show()
        else:
            self.stability.hide()

    def update_hints(self) -> None:
        """The spread of the shortlist on each item, shown as a tooltip on its name (swing weighting)."""
        alts = self.options.alternatives()
        empty = len(alts) < 2
        for lv in self.levels.values():
            lv.hint.setText(tr("pri.need_shortlist") if empty else "")
            lv.hint.setVisible(empty)
        if empty:
            for lv in self.levels.values():
                lv.set_tips({})
            return
        x = {k: [a.values[k] for a in alts] for k in C.KEYS}
        fmt = {"npv": eur_short, "capex": eur_short, "cut": pct, "trl": lambda v: f"TRL {num(v)}",
               "offhire": lambda v: tr("opt.days", n=num(v)), "cargo": lambda v: pct(v, 1),
               "availability": lambda v: f"{num(v)}/5", "safety": lambda v: f"{num(v)}/5", "nzf_exposure": eur_short}

        def rng(k):
            return f"{tr(f'crit.{k}')}: " + tr("pri.range", lo=fmt[k](min(x[k])), hi=fmt[k](max(x[k])))

        tips = {k: tr("pri.tip.range") + "<br>" + rng(k) for k in C.KEYS}
        for f in C.FAMILIES:
            tips[f] = tr("pri.tip.range") + "<br>" + "<br>".join(rng(c.key) for c in C.CRITERIA if c.family == f)
        for lv in self.levels.values():
            lv.set_tips(tips)
        self._data_weights(alts)

    def update_weights(self) -> None:
        self.results = {k: lv.result() for k, lv in self.levels.items()}
        for k, lv in self.levels.items():
            lv.show_status(self.results[k])
        fam = dict(zip(LEVELS["families"], self.results["families"].weights, strict=True))
        local = {f: dict(zip(LEVELS[f], self.results[f].weights, strict=True)) for f in ("money", "operations")}
        self.weights = C.global_weights(fam, local)
        p = theme.current()
        self.chart.set_data([tr(f"crit.{c.key}") for c in C.CRITERIA], [("", list(self.weights), p.accent)])
        self._data_weights(self.options.alternatives())
        self.draw_radar()
        self._show_share()
        self._show_summary()
        self.changed.emit()

    def draw_radar(self) -> None:
        """The company's weights against the data-driven ones (entropy, CRITIC), on one radar."""
        alts = self.options.alternatives()
        sets = [(tr("pri.radar.you"), self.weights, red(), True)]
        if len(alts) >= 2:
            x = C.matrix(alts)
            p = theme.current()
            sets += [(tr("pri.entropy"), W.entropy(x, C.MAXIMISE).weights, p.ets, False),
                     (tr("pri.critic"), W.critic(x, C.MAXIMISE).weights, p.fueleu, False)]
        top = max(float(np.max(w)) for _n, w, _c, _e in sets) * 1.1
        step = 0.05 if top < 0.3 else 0.1
        top = step * np.ceil(top / step)
        self.radar.set_data([tr(f"crit.{c.key}") for c in C.CRITERIA], [tr(f"crit.short.{c.key}") for c in C.CRITERIA],
                            [family_colors()[c.family] for c in C.CRITERIA],
                            [(n, np.asarray(w) / top, c, e, [pct(v, 1) for v in w]) for n, w, c, e in sets],
                            ring_fmt=lambda k: pct(k * top))

    def _data_weights(self, alts) -> None:
        rng = self.global_ranges()
        head = [tr("col.criterion"), tr("pri.yours"), tr("pri.entropy"), tr("pri.critic")]
        if rng is not None:
            head.insert(2, tr("pri.wap.range"))
        self.cmp.setColumnCount(len(head))
        self.cmp.setHorizontalHeaderLabels(head)
        ent = cri = None
        if len(alts) >= 2:
            x = C.matrix(alts)
            ent, cri = W.entropy(x, C.MAXIMISE).weights, W.critic(x, C.MAXIMISE).weights
        for i, c in enumerate(C.CRITERIA):
            vals = [tr(f"crit.{c.key}"), pct(self.weights[i], 1),
                    pct(ent[i], 1) if ent is not None else "–", pct(cri[i], 1) if cri is not None else "–"]
            if rng is not None:
                vals.insert(2, range_text(rng[0][i], rng[1][i]))
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if j:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.cmp.setItem(i, j, it)

    def global_weights(self) -> np.ndarray:
        return self.weights

    def is_wap(self) -> bool:
        return self.chosen == "wap"

    def global_ranges(self) -> tuple[np.ndarray, np.ndarray] | None:
        """WAP only: the lowest and highest weight of each criterion under the company's answers
        (the levels are independent, so the bounds multiply)."""
        r = self.results
        if not self.is_wap() or not all(isinstance(r.get(k), WAP.WapResult) for k in LEVELS):
            return None
        fam_lo, fam_hi = r["families"].lo, r["families"].hi
        out_lo, out_hi = [], []
        for c in C.CRITERIA:
            f = C.FAMILIES.index(c.family)
            if c.family in ("money", "operations"):
                j = LEVELS[c.family].index(c.key)
                out_lo.append(fam_lo[f] * r[c.family].lo[j])
                out_hi.append(fam_hi[f] * r[c.family].hi[j])
            else:
                out_lo.append(fam_lo[f])
                out_hi.append(fam_hi[f])
        return np.array(out_lo), np.array(out_hi)

    def weight_samples(self, n: int, seed: int) -> np.ndarray | None:
        """WAP only: n weight vectors uniform on the company's polyhedron at every level, for SMAA."""
        if not self.is_wap():
            return None
        r = self.results
        fam = WAP.sample(r["families"], n, seed)
        local = {f: WAP.sample(r[f], n, seed + 1 + i) for i, f in enumerate(("money", "operations"))}
        return C.global_weights_many(fam, local)

    def method_name(self) -> str:
        return tr(f"pri.method.{self.chosen}") if self.chosen else tr("pri.method.none")

    def snapshot(self) -> dict:
        return {"method": self.chosen,
                "wap": {k: lv.wap.snapshot() for k, lv in self.levels.items()},
                "bwm": {k: lv.bwm.snapshot() for k, lv in self.levels.items()},
                "ahp": {k: lv.ahp.snapshot() for k, lv in self.levels.items()}}

    def restore(self, d: dict | None) -> None:
        d = d or {}
        for k, lv in self.levels.items():
            lv.wap.restore(d.get("wap", {}).get(k))
            for block, key in ((lv.bwm, "bwm"), (lv.ahp, "ahp")):
                saved = d.get(key, {}).get(k)
                if saved:
                    block.restore(saved)
                else:
                    block.reset()                           # a new project starts from scratch
        self.stage, self.seen = 0, {0}
        # projects saved before decision 0016 always used a method (BWM unless they picked AHP)
        self._method(d.get("method", "bwm" if d.get("bwm") else None))

    def on_language(self) -> None:
        self.method.retranslate()
        self.chooser.retranslate()
        self.stepper.retranslate()
        self._show_chosen()
        self._show_share()
        self._show_summary()
        for lv in self.levels.values():
            lv.wap.retranslate()
            lv.bwm.retranslate()
            lv.ahp.retranslate()
            lv.retranslate_reset()
        self.update_hints()
        self.update_weights()

    def on_theme(self) -> None:
        self.chart.restyle()
        self.radar.restyle()
        self.update_weights()
