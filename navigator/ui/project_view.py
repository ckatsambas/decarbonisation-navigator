"""A project: the six steps on a horizontal route line above the workspace, Back/Continue below it, and
on the right a collapsible panel with what the step means for the vessel (decision 0019). Saving is
automatic."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from ..data.projects import Project, ProjectStore
from ..engine.compliance import Rules
from ..i18n import tr
from .nodes import NodeFlow
from .pages.base import Page
from .pages.decision import StepDecision
from .pages.options import StepOptions
from .pages.position import StepPosition
from .pages.priorities import StepPriorities
from .pages.report import StepReport
from .pages.ship import StepShip
from .state import AppState
from .stepper import RouteStepper
from .widgets import amp, label, size_label
from .workbench import IntelPanel


class MapPage(Page):
    """The project as one flow: each column a step, a click opens it (decision 0021)."""
    title_key = "map.title"

    def __init__(self):
        super().__init__()
        self.flow = NodeFlow(min_h=560, node_w=190)
        self.lay.addWidget(self.flow, 1)


STEP_KEYS = ["step.1", "step.2", "step.3", "step.4", "step.5", "step.6"]


class ProjectView(QWidget):
    saved = Signal(str)            # project id
    name_changed = Signal(str)
    leave = Signal()

    def __init__(self, state: AppState, store: ProjectStore):
        super().__init__()
        self.state, self.store = state, store
        self.project: Project | None = None
        self._loading = False
        zones = QHBoxLayout(self)
        zones.setContentsMargins(0, 0, 0, 0)
        zones.setSpacing(0)
        centre = QWidget()
        v = QVBoxLayout(centre)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        bar = QFrame()
        bar.setObjectName("StepBar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(24, 10, 24, 6)
        bl.setSpacing(18)
        self.map_btn = QPushButton()                       # the whole project as a flow of nodes (0021)
        self.map_btn.setObjectName("MapToggle")
        self.map_btn.setCheckable(True)
        self.map_btn.setText(tr("map.toggle"))
        self.map_btn.toggled.connect(self.show_map)
        bl.addWidget(self.map_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        self.stepper = RouteStepper(STEP_KEYS)
        bl.addWidget(self.stepper, 1)
        v.addWidget(bar)
        # older rules: recompute, or keep the original (decision 0027-6)
        self.notice = QFrame()
        self.notice.setObjectName("RulesNotice")
        nlay = QHBoxLayout(self.notice)
        nlay.setContentsMargins(40, 10, 40, 10)
        nlay.setSpacing(12)
        self.notice_text = label("", "", wrap=True)
        nlay.addWidget(self.notice_text, 1)
        self.recompute_btn = QPushButton()
        self.recompute_btn.setObjectName("Primary")
        self.recompute_btn.clicked.connect(self.use_current_rules)
        self.keep_btn = QPushButton()
        self.keep_btn.setObjectName("Ghost")
        self.keep_btn.clicked.connect(self.keep_rules)
        nlay.addWidget(self.recompute_btn)
        nlay.addWidget(self.keep_btn)
        self.notice.hide()
        v.addWidget(self.notice)
        self.current_rules: Rules | None = None
        zones.addWidget(centre, 1)
        self.intel = IntelPanel()
        self.intel.toggled.connect(lambda on: on and self._intel_timer.start())

        body = QWidget()
        body.setObjectName("ProjectBody")
        bv = QVBoxLayout(body)
        bv.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        self.ship_step = StepShip(state)
        self.position_step = StepPosition(state)
        self.options_step = StepOptions(state, self.position_step)
        self.priorities_step = StepPriorities(state, self.options_step)
        self.decision_step = StepDecision(state, self.options_step, self.priorities_step)
        self.report_step = StepReport(state, self)
        self.steps = [self.ship_step, self.position_step, self.options_step, self.priorities_step,
                      self.decision_step, self.report_step]
        for s in self.steps:
            self.stack.addWidget(s)
        self.map_page = MapPage()
        self.map_page.flow.picked.connect(self._map_pick)
        self.stack.addWidget(self.map_page)
        bv.addWidget(self.stack)
        v.addWidget(body, 1)

        nav = self.nav = QFrame()
        nav.setObjectName("NavBar")
        nl = QHBoxLayout(nav)
        nl.setContentsMargins(40, 12, 40, 12)
        self.back_btn = QPushButton()
        self.back_btn.setObjectName("Ghost")
        self.back_btn.clicked.connect(lambda: self.go(self.current - 1))
        nl.addWidget(self.back_btn)
        nl.addStretch(1)
        self.hint = label("", "StepHint")
        nl.addWidget(self.hint)
        nl.addStretch(1)
        self.next_btn = QPushButton()
        self.next_btn.setObjectName("Primary")
        self.next_btn.clicked.connect(self._continue)
        nl.addWidget(self.next_btn)
        v.addWidget(nav)
        zones.addWidget(self.intel)
        self._intel_timer = QTimer(self, singleShot=True, interval=60)
        self._intel_timer.timeout.connect(self.refresh_intel)

        self.current = 0
        self._save_timer = QTimer(self, singleShot=True, interval=600)
        self._save_timer.timeout.connect(self.save_now)
        self.stepper.picked.connect(self.go)
        self.ship_step.detail.chosen.connect(self._ship_chosen)
        state.standard_changed.connect(self._standard_chosen)
        self.position_step.computed.connect(self._dirty)
        self.options_step.changed.connect(self._dirty)
        self.priorities_step.changed.connect(self._dirty)
        self.options_step.changed.connect(self._refresh_nav)      # a requirement may now be met, or not
        self.priorities_step.changed.connect(self._refresh_nav)
        self.decision_step.changed.connect(self._dirty)
        for sig in (self.position_step.computed, self.options_step.changed, self.priorities_step.changed,
                    self.decision_step.changed):
            sig.connect(self._intel_timer.start)
        state.ship_changed.connect(lambda _: self._refresh_nav())
        state.view_changed.connect(lambda _: self._dirty())

    # ------------------------------------------------------------------ open / save
    def open(self, project: Project) -> None:
        self._loading = True
        try:
            self.project = project
            self._apply_rules(project)
            self.state.set_view(project.view if project.view in ("eu", "ww") else "eu")
            inputs = self.position_step.inputs
            self.state.ship_year = None
            try:
                if project.inputs:
                    inputs.restore(project.inputs, self.state.db)
                else:
                    inputs.reset_example()
            except Exception:  # noqa: BLE001 - inputs from a damaged file: start from the example
                inputs.reset_example()
            self.state.ship_year, self.state.standard = inputs.loaded, inputs.standard
            self.state.ship_changed.emit(None)          # refresh buttons without reloading inputs
            if inputs.loaded is not None:
                self.ship_step.set_mode("mrv")
                self.ship_step.show_imo(inputs.loaded.imo)
            elif inputs.standard is not None:
                self.ship_step.set_mode("standard")
            self.position_step.recompute()
            saved = project.inputs or {}
            for step, key in ((self.options_step, "options"), (self.priorities_step, "priorities"),
                              (self.decision_step, "decision")):
                try:                                      # a damaged part of a project falls back to defaults
                    part = saved.get(key)
                    step.restore(part if isinstance(part, dict) else None)
                except Exception:  # noqa: BLE001 - one bad part must not keep the project closed
                    step.restore(None)
            self.current = 0
            self.go(min(project.step, project.reached), save=False)
        finally:
            self._loading = False

    # ------------------------------------------------------------------ rule versions
    def _current(self) -> Rules:
        if self.current_rules is None:
            self.current_rules = self.position_step.rules
        return self.current_rules

    def _apply_rules(self, project: Project) -> None:
        """Compute with the rules the project was made with when they are older, and ask once."""
        current = self._current()
        rules = current
        older = bool(project.rules) and project.rules != current.versions
        if older:
            try:
                rules = Rules.load_versions(project.rules)
            except (KeyError, ValueError, OSError):      # unknown version: only the current rules exist
                rules, older = current, False
        if not older:
            project.rules = dict(current.versions)
        if rules is not self.position_step.rules:
            self.position_step.set_rules(rules)
        self.notice.setVisible(older and not project.rules_kept)
        self._notice_text()

    def _notice_text(self) -> None:
        if self.project is None:
            return
        old = self.project.rules.get("imo_nzf", "")
        self.notice_text.setText(tr("rules.notice", old=tr(f"rules.version.{old}"),
                                    new=tr(f"rules.version.{self._current().nzf.version}")))
        self.recompute_btn.setText(amp(tr("rules.recompute")))
        self.keep_btn.setText(amp(tr("rules.keep")))

    def use_current_rules(self) -> None:
        if self.project is None:
            return
        self.project.rules, self.project.rules_kept = dict(self._current().versions), False
        self.notice.hide()
        self.position_step.set_rules(self._current())
        self.save_now()

    def keep_rules(self) -> None:
        if self.project is None:
            return
        self.project.rules_kept = True
        self.notice.hide()
        self.save_now()

    def _dirty(self) -> None:
        if not self._loading and self.project is not None:
            self._save_timer.start()

    def save_now(self) -> None:
        if self.project is None:
            return
        p = self.project
        inputs = self.position_step.inputs
        p.inputs = {**inputs.snapshot(), "options": self.options_step.snapshot(),
                    "priorities": self.priorities_step.snapshot(), "decision": self.decision_step.snapshot()}
        p.view = self.state.view
        p.rules = dict(self.position_step.rules.versions)
        y = inputs.loaded
        p.ship = {"imo": y.imo, "year": y.year, "name": y.get("name", ""), "type": y.get("ship_type", "")} if y else None
        if inputs.standard:
            from ..engine import reference as R
            c = R.by_key(inputs.standard[0])
            p.ship = {"imo": "", "year": 2018, "name": self.ship_step.std_pane.name, "type": f"{c.label} {size_label(c)}"}
        kept = {k: v for k, v in (p.summary or {}).items() if k == "reported"}
        p.summary = {**kept, **self.position_step.summary(), **self.decision_step.summary()}
        p.step, p.reached = self.current, max(p.reached, self.current)
        self.store.save(p)
        self.saved.emit(p.id)

    def rename(self, name: str) -> None:
        if self.project is not None:
            from ..data.safety import clean_text
            self.project.name = clean_text(name)
            self._dirty()

    # ------------------------------------------------------------------ navigation
    def _ship_chosen(self, ship_year) -> None:
        if self.project is not None and not self.project.name and ship_year is not None:
            self.project.name = ship_year.get("name", "")
            self.name_changed.emit(self.project.name)
        self._refresh_nav()
        self._dirty()

    def _standard_chosen(self, std) -> None:
        if self.project is not None and not self.project.name and std is not None:
            self.project.name = self.ship_step.std_pane.name
            self.name_changed.emit(self.project.name)
        self._refresh_nav()
        self._dirty()

    def requirement(self, i: int) -> str | None:
        """What step i still needs before the analysis can move past it (a hint key), or None."""
        if i == 0 and not self.state.has_ship:
            return "nav.hint.ship"
        if i == 2 and len(self.options_step.alternatives()) < 2:
            return "nav.hint.measures"
        if i == 3 and self.priorities_step.chosen is None:
            return "nav.hint.method"
        return None

    def limit(self) -> int:
        """The furthest step that can be open: the first one whose requirement is not met."""
        return next((i for i in range(len(self.steps)) if self.requirement(i)), len(self.steps) - 1)

    def can_continue(self) -> bool:
        return self.requirement(self.current) is None

    def _continue(self) -> None:
        if self.current == len(self.steps) - 1:
            self.save_now()
            self.leave.emit()
        elif self.can_continue():
            if self.project is not None:
                self.project.reached = max(self.project.reached, self.current + 1)
            self.go(self.current + 1)

    def go(self, i: int, save: bool = True) -> None:
        reached = self.project.reached if self.project else 0
        if not 0 <= i < len(self.steps) or i > min(max(reached, self.current), max(self.limit(), self.current)):
            return
        self.current = i
        self.map_btn.blockSignals(True)
        self.map_btn.setChecked(False)
        self.map_btn.blockSignals(False)
        self.stack.setCurrentIndex(i)
        self.nav.setVisible(True)
        self.stepper.set_state(i, min(reached, self.limit()))
        self._refresh_nav()
        if save:
            self._dirty()

    def _refresh_nav(self) -> None:
        i, n = self.current, len(self.steps)
        self.back_btn.setVisible(i > 0)
        self.back_btn.setText(amp("←  " + tr(STEP_KEYS[i - 1]))) if i > 0 else None
        if i == n - 1:
            self.next_btn.setText(amp(tr("nav.finish")))
        else:
            self.next_btn.setText(amp(tr("nav.continue", step=tr(STEP_KEYS[i + 1])) + "  →"))
        need = self.requirement(i)
        self.next_btn.setEnabled(need is None)
        self.hint.setText(tr(need) if need else tr("nav.step_of", i=i + 1, n=n))
        reached = self.project.reached if self.project else 0
        self.stepper.set_state(i, max(min(reached, self.limit()), i))
        self._intel_timer.start()

    def resizeEvent(self, e) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(e)
        self.intel.fit(self.width())

    def show_map(self, on: bool) -> None:
        if on:
            from .projectmap import project_map
            self.map_page.flow.set_graph(project_map(self), replay=True)
            self.stack.setCurrentWidget(self.map_page)
        else:
            self.stack.setCurrentIndex(self.current)
        self.nav.setVisible(not on)

    def _map_pick(self, step) -> None:
        if isinstance(step, int):
            self.go(step)

    def refresh_intel(self) -> None:
        """The vessel profile and the intelligence panel follow the step and every change upstream."""
        from . import intel
        if self.map_btn.isChecked():
            from .projectmap import project_map
            self.map_page.flow.set_graph(project_map(self))
        name, _meta = intel.vessel_identity(self)
        model = getattr(self.options_step, "model", None) if self.state.has_ship else None
        self.ship_step.profile.set_model(model, name)
        self.ship_step.profile_panel.setVisible(model is not None)
        if self.intel.open:
            self.intel.show_insights(*intel.build(self))

    def retranslate(self) -> None:
        for s in self.steps:
            s.retranslate()
        self.stepper.update()
        self.map_btn.setText(tr("map.toggle"))
        self._notice_text()
        self.intel.set_open(self.intel.open)
        self._refresh_nav()
        if self.map_btn.isChecked():
            self.show_map(True)

    def on_theme(self) -> None:
        for s in self.steps:
            s.on_theme()
        self.stepper.update()
