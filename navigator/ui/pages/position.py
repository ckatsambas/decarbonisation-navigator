"""Step 2 · Today's position: what doing nothing costs under every carbon regime."""
from __future__ import annotations

import math
from dataclasses import replace

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from ...engine.compliance import BASELINES, YEARS, Rules, evaluate, for_level
from ...i18n import eur_short, num, pct, tr
from .. import anim, theme
from ..charts import StackedBarChart, Switchable
from ..donut import Donut3D
from ..nodes import NodeFlow
from ..scenarios import ScenarioFan
from ..widgets import Flow, Fold, Panel, ReadMore, TrLabel, amp, label
from .base import Page
from .regulation import Inputs, Results, spin

# Carbon-price paths (EUA €/t at 2025, 2030, 2050) from markets.json. Scenario assumptions, not forecasts.
PRICE_PATHS = Rules.load().markets.eua_paths


class Choice(QWidget):
    """Row of mutually exclusive buttons whose labels are translation keys."""

    picked = Signal(str)

    def __init__(self, options: list[tuple[str, str]]):
        super().__init__()
        h = QHBoxLayout(self)
        self.setObjectName("Track")                         # a rounded track with the pick as a pill
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        h.setContentsMargins(3, 3, 3, 3)
        h.setSpacing(2)
        self.group = QButtonGroup(self)
        self.options = options
        self.buttons: dict[str, QPushButton] = {}
        for value, _key in options:
            b = QPushButton()
            b.setObjectName("Choice")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, v=value: self.picked.emit(v))
            self.group.addButton(b)
            h.addWidget(b)
            self.buttons[value] = b
        self.retranslate()

    def set_options(self, options: list[tuple[str, str]]) -> None:
        """Replace the buttons (e.g. the NZF scenarios of another rules version)."""
        for b in self.buttons.values():
            self.group.removeButton(b)
            self.layout().removeWidget(b)
            b.hide()
            b.setParent(None)
            b.deleteLater()
        self.options, self.buttons = options, {}
        for value, _key in options:
            b = QPushButton()
            b.setObjectName("Choice")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, v=value: self.picked.emit(v))
            self.group.addButton(b)
            self.layout().addWidget(b)
            self.buttons[value] = b
        self.retranslate()

    def set_value(self, value: str | None) -> None:
        self.group.setExclusive(False)
        for v, b in self.buttons.items():
            b.setChecked(v == value)
        self.group.setExclusive(True)

    def retranslate(self) -> None:
        for value, key in self.options:
            self.buttons[value].setText(amp(tr(key)))


class BigNumber(Panel):
    def __init__(self, key: str, **fmt):
        super().__init__()
        self.caption = TrLabel(key, "BigLabel", **fmt)
        self.value = label("–", "BigNumber")
        self.sub = label("", "BigSub")
        self.sub.setWordWrap(True)
        self.body.addWidget(self.caption)
        self.body.addWidget(self.value)
        self.body.addWidget(self.sub)


class StepPosition(Page):
    title_key = "step.pos.q"
    lede_key = "step.pos.lede"
    title_style = ("Question", "QuestionLede")

    computed = Signal()

    def __init__(self, state):
        super().__init__(state)
        self.rules = Rules.load()
        self.results = []

        # --- scenario choices (the only decisions asked here)
        sc = Flow()                                      # wraps when the workspace is narrow (0019)
        self.price = Choice([("low", "pos.price.low"), ("central", "pos.price.central"), ("high", "pos.price.high")])
        self.nzf = Choice([(s, f"nzf.short.{s}") for s in self.rules.nzf.ids])
        self.base = Choice([(b, f"base.short.{b}") for b in BASELINES])
        self.base_more = ReadMore("pos.baseline.more", pool="", premium="")
        sc.column(TrLabel("pos.price", "SectionTitle"), self.price, ReadMore("pos.price.more"))
        sc.column(TrLabel("pos.nzf", "SectionTitle"), self.nzf, ReadMore("in.nzf.more"))
        sc.column(TrLabel("pos.baseline", "SectionTitle"), self.base, self.base_more)
        self.lay.addWidget(sc)

        # --- the cost of doing nothing in every IMO scenario; a click shows that scenario below (0027-4)
        self.fan_panel = Panel("pos.fan")
        self.fan_sentence = label("", "Muted", wrap=True)
        self.fan_panel.body.addWidget(self.fan_sentence)
        self.fan = ScenarioFan()
        self.fan.picked.connect(lambda v: (self.fan.set_selected(v), self.nzf.set_value(v), self.inputs.nzf.select(v)))
        self.fan_panel.body.addWidget(self.fan)
        self.fan_panel.body.addWidget(ReadMore("pos.fan.more"))
        self.lay.addWidget(self.fan_panel)
        self.by_scenario: dict[str, list] = {}

        # --- the flow: emissions → cost under each regulation → total → milestones (decision 0021)
        self.flow_panel = Panel("map.flow.exposure")
        self.flow = NodeFlow(min_h=330, node_w=210)
        self.flow_panel.body.addWidget(self.flow)
        self.lay.addWidget(self.flow_panel)

        # --- four numbers
        nums = Flow(hspacing=14)
        self.n_total = BigNumber("kpi.total", a=YEARS[0], b=YEARS[-1])
        self.n_2030 = BigNumber("kpi.year", year=2030)
        self.n_2035 = BigNumber("kpi.year", year=2035)
        self.n_cii = BigNumber("kpi.cii", year=2030)
        cap = QHBoxLayout()
        self.cap_label = TrLabel("in.capacity.dwt", "Faint")
        self.capacity = spin(0, 600_000, step=1000)
        self.capacity.setMinimumWidth(110)
        cap.addWidget(self.cap_label)
        cap.addWidget(self.capacity)
        self.n_cii.body.addLayout(cap)
        self.size_note = TrLabel("pos.size.estimated", "Estimate", wrap=True)
        self.n_cii.body.addWidget(self.size_note)
        self.size_more = ReadMore("pos.size.more", low="", likely="", high="", unit="", method="")
        self.n_cii.body.addWidget(self.size_more)
        for n in (self.n_total, self.n_2030, self.n_2035):
            n.hide()                                       # their figures are on the flow now
        self.n_cii.caption.hide()                          # the rating is on the flow; the capacity stays here
        self.n_cii.value.hide()
        self.n_cii.setObjectName("Plain")
        self.n_cii.body.setContentsMargins(0, 0, 0, 0)
        self.n_cii.setMaximumWidth(420)
        nums.add(self.n_cii)
        self.lay.addWidget(nums)
        self.estimate = TrLabel("ww.method.estimated", "Estimate")
        self.lay.addWidget(self.estimate)

        # --- one sentence, one chart
        self.sentence = label("", "Sentence")
        self.sentence.setWordWrap(True)
        self.lay.addWidget(self.sentence)
        cp = Panel("chart.overview")
        self.chart = StackedBarChart(axis="money")
        self.chart.setMinimumHeight(300)
        self.donut = Donut3D(min_h=340)
        self.chart_views = Switchable([("▮▮", tr("view.bars"), self.chart), ("◔", tr("view.donut.cost"), self.donut)])
        cp.body.addWidget(self.chart_views)
        self.lay.addWidget(cp)

        # --- everything else, folded
        self.advanced = Fold("pos.advanced")
        row = QHBoxLayout()
        row.setSpacing(16)
        self.inputs = Inputs(state, self.rules)
        self.inputs.setFixedWidth(410)
        row.addWidget(self.inputs, 0, Qt.AlignmentFlag.AlignTop)
        self.out = Results(self.rules)
        self.out.kpi_panel.hide()
        row.addWidget(self.out, 1)
        holder = QWidget()
        holder.setLayout(row)
        self.advanced.body_layout.addWidget(holder)
        self.lay.addWidget(self.advanced)
        self.lay.addStretch(1)

        self.price.picked.connect(self._pick_price)
        self.nzf.picked.connect(lambda v: self.inputs.nzf.select(v))
        self.base.picked.connect(lambda v: self.inputs.baseline.select(v))
        self.capacity.valueChanged.connect(lambda v: self.inputs.capacity.setValue(v))
        self.inputs.changed.connect(self.recompute)
        if state is not None:
            state.ship_changed.connect(self.inputs.load_ship)
            state.standard_changed.connect(self.inputs.load_standard)
            state.view_changed.connect(lambda _: self.recompute())
        self.recompute()

    def set_rules(self, rules: Rules) -> None:
        """Compute this project with `rules` (current or an archived version, decision 0027-6)."""
        self.rules = rules
        self.inputs.set_rules(rules)
        self.out.rules = rules
        self.nzf.set_options([(s, f"nzf.short.{s}") for s in rules.nzf.ids])
        self.recompute()

    # ------------------------------------------------------------------ scenario shortcuts
    def _pick_price(self, key: str) -> None:
        for y, v in PRICE_PATHS[key].items():
            self.inputs.prices[y].setValue(v)

    def _sync_controls(self) -> None:
        cur = {y: s.value() for y, s in self.inputs.prices.items()}
        self.price.set_value(next((k for k, p in PRICE_PATHS.items() if p == cur), None))
        self.nzf.set_value(self.inputs.nzf.currentData())
        self.base.set_value(self.inputs.baseline.currentData())
        mk = self.rules.markets
        self.base_more.set_key("pos.baseline.more", pool=num(mk.pool_price.likely), premium=num(mk.bio_premium.likely))
        e = self.inputs.size_estimate
        self.size_note.setVisible(e is not None)
        self.size_more.setVisible(e is not None)
        if e is not None:
            unit = e.details.get("unit", "dwt").upper()
            self.size_note.set_key("pos.size.confirm" if e.method == "type" else "pos.size.estimated")
            self.size_more.set_key("pos.size.more", low=num(e.low, -3), likely=num(e.likely, -3), high=num(e.high, -3),
                                   unit=unit, method=tr(f"size.method.{e.method}"))
        self.capacity.blockSignals(True)
        self.capacity.setLocale(self.inputs.capacity.locale())
        self.capacity.setValue(self.inputs.capacity.value())
        self.capacity.blockSignals(False)
        t = self.inputs.cii_type.currentData()
        self.cap_label.set_key(f"in.capacity.{self.rules.cii.capacity_unit(t) if t else 'dwt'}")

    # ------------------------------------------------------------------ compute
    @property
    def view(self) -> str:
        return self.state.view if self.state is not None else "eu"

    def recompute(self) -> None:
        self.inputs.ww.setVisible(self.view == "ww")
        prof = self.inputs.profile()
        scen = self.scenario()
        self.by_scenario = {s: evaluate(prof, replace(scen, nzf=s), YEARS, self.rules) for s in self.rules.nzf.ids}
        self.results = self.by_scenario[self.rules.nzf.resolve(scen.nzf)]
        self.out.display(self.results, self.view, prof.eu_share)
        self._sync_controls()
        r = {x.year: x for x in self.results}
        total = sum(x.total_eur for x in self.results)
        for big, v in ((self.n_total, total), (self.n_2030, r[2030].total_eur), (self.n_2035, r[2035].total_eur)):
            self.count_to(big, v)
        c = r[2030].cii
        has_cii = bool(c and not math.isnan(c.attained))
        self.n_cii.value.setText(c.rating if has_cii else "–")
        self.n_cii.value.setStyleSheet(f"color: {getattr(theme.current(), self.rating_colour(c.rating))};"
                                       if has_cii else "")
        self.n_cii.sub.setText("" if has_cii else tr("pos.cii.need"))
        self.estimate.setVisible(self.view == "ww" and prof.eu_share is not None
                                 and prof.eu_share.method == "estimated")
        nzf_total = sum(max(x.nzf.cost_eur, 0) for x in self.results)
        ship = self.inputs.loaded.get("name") if self.inputs.loaded else tr("pos.example_ship")
        year = self.inputs.loaded.year if self.inputs.loaded else 2025
        if self.inputs.standard:
            from ...engine import reference as R
            ship = R.by_key(self.inputs.standard[0]).label
            year = 2018
        key = "pos.sentence.nzf" if nzf_total > 0 else "pos.sentence"
        self.sentence.setText(tr(key, ship=ship, year=year, a=eur_short(r[2026].total_eur),
                                 b=eur_short(r[2035].total_eur), total=eur_short(total),
                                 share=pct(nzf_total / total) if total else "0%"))
        p = theme.current()
        years = [x.year for x in self.results]
        self.chart.set_data(years, [(tr("legend.ets_cost"), [x.ets.cost for x in self.results], p.ets),
                                    (tr("legend.fueleu"), [x.fueleu_cost for x in self.results], p.fueleu),
                                    (tr("legend.nzf"), [max(x.nzf.cost_eur, 0) for x in self.results], p.imo)])
        parts = [(tr("legend.ets_cost"), sum(x.ets.cost for x in self.results), p.ets),
                 (tr("legend.fueleu"), sum(max(x.fueleu_cost, 0) for x in self.results), p.fueleu),
                 (tr("legend.nzf"), sum(max(x.nzf.cost_eur, 0) for x in self.results), p.imo)]
        self.donut.set_data([(n, v, c, eur_short(v)) for n, v, c in parts if v > 0],
                            tr("pos.donut.caption", a=years[0], b=years[-1], total=eur_short(sum(v for _n, v, _c in parts))),
                            tr("pos.donut.empty"))
        self.draw_fan()
        from ..projectmap import exposure_graph
        self.flow.set_graph(exposure_graph(self))
        self.computed.emit()

    def price_level(self) -> str:
        cur = {y: s.value() for y, s in self.inputs.prices.items()}
        return next((k for k, p in PRICE_PATHS.items() if p == cur), "central")

    def scenario(self):
        """Step 2's scenario; the single-tier NZF price follows the price level unless set in the details."""
        return for_level(self.inputs.scenario(self.view), self.price_level(), self.rules)

    def draw_fan(self) -> None:
        if not self.by_scenario:
            return
        nz = self.rules.nzf
        years = [x.year for x in self.results]
        totals = {s: sum(x.total_eur for x in res) for s, res in self.by_scenario.items()}
        series = [(s, tr(f"nzf.short.{s}"), [x.total_eur for x in res],
                   tr("pos.fan.total", total=eur_short(totals[s]), a=years[0], b=years[-1]))
                  for s, res in self.by_scenario.items()]
        chosen = nz.resolve(self.inputs.nzf.currentData() or nz.ids[0])
        self.fan.set_data(years, series, chosen)
        lo, hi = min(totals, key=totals.get), max(totals, key=totals.get)
        self.fan_sentence.setText(tr("pos.fan.sentence", lo=eur_short(totals[lo]), lo_name=tr(f"nzf.short.{lo}"),
                                     hi=eur_short(totals[hi]), hi_name=tr(f"nzf.short.{hi}"),
                                     name=tr(f"nzf.short.{chosen}")))

    @staticmethod
    def count_to(big: BigNumber, value: float) -> None:
        """The big figure counts from its previous value to the new one."""
        start = getattr(big, "_shown_value", 0.0)
        big._shown_value = value
        anim.tween(big, start, value, lambda v: big.value.setText(eur_short(v)), ms=420)

    @staticmethod
    def rating_colour(rating: str) -> str:
        return {"A": "good", "B": "good", "C": "text", "D": "warn", "E": "bad"}[rating]

    def summary(self) -> dict:
        if not self.results:
            return {}
        r = {x.year: x for x in self.results}
        c = r[2030].cii
        return {"total_eur": sum(x.total_eur for x in self.results), "cost_2030": r[2030].total_eur,
                "cii_2030": c.rating if c and not math.isnan(c.attained) else None}

    # ------------------------------------------------------------------ language / theme
    def on_language(self) -> None:
        self.price.retranslate()
        self.nzf.retranslate()
        self.base.retranslate()
        self.inputs.retranslate()
        self.out.retranslate()
        self.recompute()

    def on_theme(self) -> None:
        self.chart.restyle()
        self.out.restyle()
        self.recompute()


class StepUpcoming(Page):
    """A step whose tools arrive in a later phase: says what it will do, so the route is clear."""

    title_style = ("Question", "QuestionLede")

    def __init__(self, state, n: int, phase: int, bullets: int):
        self.title_key, self.lede_key = f"step.{n}.q", f"step.{n}.lede"
        super().__init__(state)
        box = QWidget()
        box.setObjectName("Upcoming")
        v = QVBoxLayout(box)
        v.setSpacing(10)
        v.addWidget(TrLabel("upcoming.badge", "Badge", n=phase), 0, Qt.AlignmentFlag.AlignLeft)
        for i in range(1, bullets + 1):
            v.addWidget(TrLabel(f"step.{n}.b{i}", "Muted", wrap=True))
        box.setMaximumWidth(860)
        box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.lay.addWidget(box)
        self.lay.addStretch(1)
