"""Lobby → new project → choose ship → today's position → save → reopen."""
import numpy as np
import pytest

pytest.importorskip("pytestqt")

from navigator import i18n
from navigator.data.projects import ProjectStore
from navigator.engine.mcda import criteria as C
from navigator.engine.mcda import wap as WAP
from navigator.ui import theme
from navigator.ui.main_window import MainWindow
from navigator.ui.state import AppState


@pytest.fixture
def win(qtbot, mrv_db_path, tmp_path):
    w = MainWindow(AppState(mrv_db_path, bundle=False), ProjectStore(tmp_path / "projects"))
    qtbot.addWidget(w)
    yield w
    w.close()
    i18n.set_language(i18n.DEFAULT)
    theme.set_current(theme.DEFAULT)


def start_with_ship(w, query="old name"):
    w.new_project()
    pv = w.project_view
    step = pv.ship_step
    step.search.setText(query)
    step.run_search()
    step.detail.use_btn.click()
    return pv


def test_lobby_language_and_theme(win):
    assert win.stack.currentWidget() is win.lobby
    assert win.windowTitle() == "Πλοηγός Απανθρακοποίησης"
    i18n.set_language("en")
    assert win.windowTitle() == "Decarbonisation Navigator"
    assert win.lobby.new_btn.text().endswith("New project")
    win.set_theme("dark")
    assert theme.current().name == "dark"


def test_new_project_requires_a_ship(win):
    win.new_project()
    pv = win.project_view
    assert win.stack.currentWidget() is pv
    assert not pv.next_btn.isEnabled()                      # step 1 needs a ship
    pv.go(1)
    assert pv.current == 0                                  # later steps still locked


def test_choose_ship_then_position(win):
    pv = start_with_ship(win)
    assert pv.project.name == "NEW NAME"                    # named after the ship
    assert pv.next_btn.isEnabled()
    pv.next_btn.click()
    assert pv.current == 1
    pos = pv.position_step
    assert pos.inputs.loaded is not None and pos.inputs.scope["intra_eu"].value() == 4000
    assert pos.inputs.cii_type.currentData() == "ropax"
    assert pos.results and pos.n_total.value.text() != "–"


def test_price_and_nzf_shortcuts(win):
    pv = start_with_ship(win)
    pv.next_btn.click()
    pos = pv.position_step
    pos._pick_price("high")
    pos.recompute()
    assert pos.inputs.prices[2050].value() == 250
    assert pos.price.buttons["high"].isChecked()
    pos.nzf.picked.emit("none")
    pos.recompute()
    assert all(not r.nzf.applies for r in pos.results)


def test_view_switch_changes_only_imo_costs(win):
    pv = start_with_ship(win)
    pv.next_btn.click()
    pos = pv.position_step
    pos.inputs.eu_share.setValue(40)                        # user value (method a)
    pos.recompute()
    eu = {r.year: r for r in pos.results}
    win.state.set_view("ww")
    ww = {r.year: r for r in pos.results}
    assert not pos.inputs.ww.isHidden() and win.view_switch.buttons["ww"].isChecked()
    assert ww[2030].ets.cost == eu[2030].ets.cost
    assert ww[2030].nzf.cost_eur >= eu[2030].nzf.cost_eur
    win.state.set_view("eu")


def test_project_saves_and_reopens(win):
    pv = start_with_ship(win)
    pv.next_btn.click()
    pv.position_step._pick_price("low")
    pv.position_step.capacity.setValue(30_000)
    pv.position_step.recompute()
    pv.save_now()
    pid = pv.project.id
    win.show_lobby()
    cards = win.store.list()
    assert [p.id for p in cards] == [pid] and cards[0].ship["imo"] == "9000001"
    assert cards[0].summary["total_eur"] > 0
    win.new_project()                                       # something else in between
    win.open_project(pid)
    pos = win.project_view.position_step
    assert win.project_view.current == 1
    assert pos.inputs.loaded.imo == "9000001"
    assert pos.inputs.prices[2050].value() == 100 and pos.inputs.capacity.value() == 30_000


def test_store_export_import(tmp_path):
    store = ProjectStore(tmp_path / "a")
    from navigator.data.projects import Project
    p = Project(name="Test")
    store.save(p)
    f = store.export(p.id, tmp_path / "out")
    assert f.suffix == ".dnproj"
    q = store.import_file(f)                                # same id exists → new id
    assert q.id != p.id and q.name == "Test" and len(store.list()) == 2
    store.delete(p.id)
    assert [x.id for x in store.list()] == [q.id]


def test_empty_database_shows_hint(qtbot, tmp_path):
    w = MainWindow(AppState(tmp_path / "missing.sqlite", bundle=False), ProjectStore(tmp_path / "p"))
    qtbot.addWidget(w)
    w.new_project()
    step = w.project_view.ship_step
    assert not step.empty.isHidden() and step.split.isHidden()
    w.close()


def test_standard_ship_flow_and_reopen(win):
    win.new_project()
    pv = win.project_view
    step = pv.ship_step
    step.set_mode("standard")
    pane = step.std_pane
    pane.pick_preset("kamsarmax")
    pane.use_btn.click()
    assert win.state.has_ship and pv.next_btn.isEnabled()
    assert pv.project.name == "Kamsarmax"
    pv.next_btn.click()
    pos = pv.position_step
    assert pos.inputs.standard is not None and pos.inputs.cii_type.currentData() == "bulk"
    assert pos.inputs.capacity.value() == 82_000
    assert pos.results and pos.results[-1].total_eur > 0
    pv.save_now()
    pid = pv.project.id
    win.show_lobby()
    win.open_project(pid)
    assert win.project_view.position_step.inputs.standard[0] == "bulk:60000-99999"


def test_baseline_switch_changes_costs(win):
    pv = start_with_ship(win)
    pv.next_btn.click()
    pos = pv.position_step
    pos.base.picked.emit("pay")
    pos.recompute()
    pay = sum(r.total_eur for r in pos.results)
    pos.base.picked.emit("least_cost")
    pos.recompute()
    assert sum(r.total_eur for r in pos.results) <= pay + 1e-6
    assert {r.route for r in pos.results} <= {"none", "pay", "pool", "bio"}


def test_options_step_lists_measures_and_keeps_shortlist(win):
    win.new_project()
    pv = win.project_view
    pv.ship_step.set_mode("standard")
    pv.ship_step.std_pane.pick_preset("kamsarmax")
    pv.ship_step.std_pane.use_btn.click()
    pv.next_btn.click()
    pv.next_btn.click()
    assert pv.current == 2
    opt = pv.options_step
    ok = [r for r in opt.rows if r.ok]
    assert len(ok) >= 18 and all(r.app is not None for r in ok)
    assert not next(r for r in opt.rows if r.m.key == "steam_plant").ok        # tankers only
    rotor = next(i for i, r in enumerate(opt.rows) if r.m.key == "rotor_sails")
    opt.set_ticked(opt.rows[rotor].m.key, True)
    assert opt.shortlist == {"rotor_sails"}
    opt.rate.picked.emit("0.10")
    assert opt.settings()["rate"] == pytest.approx(0.10)
    pv.save_now()
    pid = pv.project.id
    win.show_lobby()
    win.open_project(pid)
    opt = win.project_view.options_step
    assert opt.shortlist == {"rotor_sails"} and opt.settings()["rate"] == pytest.approx(0.10)


def test_priorities_and_decision_with_smaa(win, qtbot):
    win.new_project()
    pv = win.project_view
    pv.ship_step.set_mode("standard")
    pv.ship_step.std_pane.pick_preset("kamsarmax")
    pv.ship_step.std_pane.use_btn.click()
    pv.next_btn.click()
    pv.next_btn.click()
    opt = pv.options_step
    for key in ("hull_coating", "rotor_sails", "biofuel_b100"):
        i = next(i for i, r in enumerate(opt.rows) if r.m.key == key)
        opt.set_ticked(opt.rows[i].m.key, True)
    pv.next_btn.click()
    pri = pv.priorities_step
    assert len(opt.alternatives()) == 4                        # three measures + do nothing
    assert pri.chosen is None and pri.work.isHidden() and not pri.chooser_panel.isHidden()
    assert pri.global_weights() == pytest.approx(C.global_weights({f: 0.2 for f in C.FAMILIES}, {}))
    pri.chooser.cards["bwm"][0].click()
    assert pri.chosen == "bwm" and not pri.work.isHidden() and pri.chooser_panel.isHidden()
    fam = pri.levels["families"]
    fam.bwm.set_best("money")                                  # money most important
    fam.bwm.set_worst("regulation")                            # regulation least
    assert pri.global_weights().sum() == pytest.approx(1)
    assert pri.results["families"].acceptable
    pri._method("ahp")
    assert pri.levels["money"].method == "ahp"
    pri._method("bwm")
    pv.next_btn.click()
    dec = pv.decision_step
    assert dec.table.rowCount() == 4 and set(dec.rankings) == {"saw", "topsis", "promethee", "vikor"}
    dec.draws.set_value("2000")
    dec.run_smaa()
    qtbot.waitUntil(lambda: dec.smaa is not None, timeout=60_000)
    assert dec.smaa.acceptability.shape == (4, 4) and dec.smaa_table.rowCount() == 4
    pv.save_now()
    pid = pv.project.id
    win.show_lobby()
    win.open_project(pid)
    pri = win.project_view.priorities_step
    assert pri.levels["families"].bwm.best_key == "money"


def test_priorities_reset_buttons(win):
    win.new_project()
    pv = win.project_view
    pri = pv.priorities_step
    fam = pri.levels["families"]
    pri._method("bwm")
    start = pri.global_weights().copy()
    fam.bwm.stars["operations"].click()
    fam.bwm.bo["money"].set_value(8, emit=True)
    assert not np.allclose(pri.global_weights(), start)
    fam.reset_btn.click()
    assert fam.bwm.best_key == "money" and fam.bwm.bo["climate"].value() == 2
    assert pri.global_weights() == pytest.approx(start)
    pri._method("ahp")
    money = pri.levels["money"]
    next(iter(money.ahp.pairs.values())).set_value(-6, emit=True)
    money.reset_btn.click()
    assert all(s.value() == 0 for s in money.ahp.pairs.values())


def test_investment_plans_join_the_ranking(win, qtbot, tmp_path):
    win.new_project()
    pv = win.project_view
    pv.ship_step.set_mode("standard")
    pv.ship_step.std_pane.pick_preset("kamsarmax")
    pv.ship_step.std_pane.use_btn.click()
    pv.next_btn.click()
    pv.next_btn.click()
    opt = pv.options_step
    for key in ("hull_coating", "rotor_sails", "biofuel_blend", "propulsion_devices"):
        opt.set_ticked(key, True)
    plans = opt.plans
    plans.cand.set_value("shortlist")
    plans.window.set_value("5")
    from PySide6.QtCore import QThread
    from PySide6.QtWidgets import QApplication
    threads = []
    original = plans.show_front
    plans.show_front = lambda fr: (threads.append(QThread.currentThread()), original(fr))
    plans.run()
    qtbot.waitUntil(lambda: plans.front is not None, timeout=120_000)
    assert threads and threads[0] == QApplication.instance().thread()      # crash of 26 Oct: widgets from the worker
    plans.show_front = original
    assert plans.front.plans and plans.results.isVisible() is not None
    plans.pick(len(plans.front.plans) - 1)
    plans.add_btn.click()                                        # the deepest-cut plan becomes an option
    assert len(plans.chosen) == 1
    alts = opt.alternatives()
    key = next(iter(plans.chosen))
    assert any(a.key == key for a in alts) and opt.alt_name(key).startswith(plans.labels[key])
    plans.run_adaptive()
    qtbot.waitUntil(lambda: plans.adaptive_result is not None, timeout=120_000)
    assert len(plans.adaptive_result.branches) == 15
    pv.next_btn.click()
    pv.next_btn.click()
    dec = pv.decision_step
    assert dec.table.rowCount() == len(alts)
    dec.draws.set_value("2000")
    dec.run_smaa()
    qtbot.waitUntil(lambda: dec.smaa is not None, timeout=60_000)
    assert key in dec.smaa.keys
    rep = pv.report_step
    for lang in ("el", "en"):
        rep.lang.set_value(lang)
        pdf = rep.export("pdf", str(tmp_path / f"r-{lang}.pdf"))
        xlsx = rep.export("xlsx", str(tmp_path / f"r-{lang}.xlsx"))
        assert pdf.stat().st_size > 20_000 and pdf.read_bytes()[:4] == b"%PDF"
        from openpyxl import load_workbook
        wb = load_workbook(xlsx)
        assert len(wb.sheetnames) >= 8
    from navigator.ui.pages.report import collect
    data = collect(pv, "en")
    assert data.plans["adaptive"] and data.smaa["fan"] and len(data.summary) >= 4
    pv.save_now()
    pid = pv.project.id
    win.show_lobby()
    win.open_project(pid)
    assert key in win.project_view.options_step.plans.chosen


def test_wap_is_the_simple_way_and_feeds_smaa(win, qtbot, tmp_path):
    """Decision 0016: WAP answers give ranges and a barycentre, SMAA samples the polyhedron, all saved."""
    win.new_project()
    pv = win.project_view
    pv.ship_step.set_mode("standard")
    pv.ship_step.std_pane.pick_preset("kamsarmax")
    pv.ship_step.std_pane.use_btn.click()
    pv.next_btn.click()
    pv.next_btn.click()
    opt = pv.options_step
    for key in ("hull_coating", "rotor_sails"):
        opt.set_ticked(key, True)
    pv.next_btn.click()
    pri = pv.priorities_step
    pri.chooser.cards["wap"][0].click()
    fam = pri.levels["families"]
    assert pri.is_wap() and not fam.wap.isHidden() and fam.bwm.isHidden()
    assert pri.global_weights() == pytest.approx(C.global_weights({f: 0.2 for f in C.FAMILIES}, {}))
    w = fam.wap
    w.place("climate", 2)                                       # one empty row: money clearly above climate
    w.place("technology", 3)
    w.place("operations", 3)                                    # same row: a tie
    w.place("regulation", 5)
    r = pri.results["families"]
    assert r.classes == ((0,), (1,), (2, 3), (4,))              # money > climate > {technology, operations} > regulation
    assert r.z == (WAP.LEVELS["clearly"], WAP.LEVELS["little"], WAP.LEVELS["clearly"])
    assert r.weights[0] > r.weights[1] > r.weights[3] > r.weights[4] and r.weights[3] == pytest.approx(r.weights[2])
    assert (r.lo <= r.weights + 1e-12).all() and (r.weights <= r.hi + 1e-12).all()
    assert "ASI" in fam.status.text()
    for k, row in (("regulation", 6), ("technology", 5), ("operations", 5), ("climate", 4)):
        w.place(k, row)                                         # three empty rows under money: very much more
    r2 = pri.results["families"]
    assert r2.z[0] == WAP.LEVELS["very"] and r2.weights[0] / r2.weights[1] > r.weights[0] / r.weights[1]
    assert not pri.rows[0].frame.isHidden() and pri.rows[1].frame.isHidden() and pri.result_panel.isHidden()
    pri.next_btn.click()                                        # the next question opens below; the first stays
    assert pri.stage == 1 and not fam.isHidden() and not pri.levels["money"].isHidden()
    assert not pri.rows[0].frame.isHidden() and not pri.rows[1].frame.isHidden() and pri.rows[2].frame.isHidden()
    pri.go_stage(3)
    assert not pri.result_panel.isHidden() and pri.details.isHidden() and pri.work.isHidden()
    assert all(not r.frame.isHidden() for r in pri.rows)
    pri.details_btn.click()
    assert not pri.details.isHidden()
    pri.go_stage(0)
    lo, hi = pri.global_ranges()
    assert (lo <= pri.global_weights() + 1e-12).all() and (pri.global_weights() <= hi + 1e-12).all()
    assert pri.cmp.columnCount() == 5
    s = pri.weight_samples(500, 1)
    assert s.shape == (500, len(C.CRITERIA)) and s.sum(axis=1) == pytest.approx(np.ones(500))
    assert (s >= lo - 1e-9).all() and (s <= hi + 1e-9).all()
    pv.next_btn.click()
    dec = pv.decision_step
    assert dec.sure.isHidden() and not dec.sure_wap.isHidden()
    dec.draws.set_value("2000")
    dec.run_smaa()
    qtbot.waitUntil(lambda: dec.smaa is not None, timeout=60_000)
    assert (dec.smaa.weights >= lo - 1e-9).all()
    from navigator.ui.pages.report import collect
    data = collect(pv, "en")
    assert data.weights["lo"] is not None and "WAP" in data.weights["sentence"]
    assert data.weights["table"].header[2] == "Range (WAP)" and "ASI" in data.weights["status"]
    pdf = pv.report_step.export("pdf", str(tmp_path / "wap.pdf"))
    assert pdf.read_bytes()[:4] == b"%PDF"
    pv.save_now()
    pid = pv.project.id
    win.show_lobby()
    win.new_project()                                           # a fresh project starts at the chooser
    assert win.project_view.priorities_step.chosen is None
    win.show_lobby()
    win.open_project(pid)
    pri = win.project_view.priorities_step
    assert pri.is_wap() and pri.levels["families"].wap.rows == {"money": 0, "climate": 4, "technology": 5,
                                                               "operations": 5, "regulation": 6}


def test_steps_need_their_inputs_and_follow_earlier_changes(win):
    """Decision 0018: no moving on without a ship, a measure and a method; a new ship flows through."""
    win.new_project()
    pv = win.project_view
    assert not pv.can_continue() and pv.limit() == 0
    pv.ship_step.set_mode("standard")
    pv.ship_step.std_pane.pick_preset("kamsarmax")
    pv.ship_step.std_pane.use_btn.click()
    pv.next_btn.click()
    pv.next_btn.click()
    opt = pv.options_step
    assert pv.current == 2 and not pv.next_btn.isEnabled()          # no measure ticked yet
    pv.go(3)
    assert pv.current == 2
    opt.set_ticked("rotor_sails", True)
    assert pv.next_btn.isEnabled()
    pv.next_btn.click()
    assert pv.current == 3 and not pv.next_btn.isEnabled()          # no method yet
    pv.go(4)
    assert pv.current == 3
    pv.priorities_step._method("wap")
    pv.next_btn.click()
    assert pv.current == 4
    before = pv.position_step.sentence.text()
    npv_before = {a.key: a.values["npv"] for a in opt.alternatives()}
    pv.go(0)
    pv.ship_step.std_pane.pick_preset("cruise")
    pv.ship_step.std_pane.use_btn.click()
    assert pv.position_step.sentence.text() != before               # step 2 follows the new ship
    assert all(k in {r.m.key for r in opt.rows if r.ok} for k in opt.shortlist)
    after = {a.key: a.values["npv"] for a in opt.alternatives()}
    assert any(after.get(k) != v for k, v in npv_before.items())    # steps 3–5 too
    opt.set_ticked("rotor_sails", False)
    for k in list(opt.shortlist):
        opt.set_ticked(k, False)
    assert pv.limit() == 2                                          # later steps closed again
    pv.go(4)
    assert pv.current == 0


def test_older_rules_recompute_or_keep(win):
    """A project saved with the MEPC 83 rules opens with them and asks once (decision 0027-6)."""
    pv = start_with_ship(win)
    pv.next_btn.click()
    pv.position_step.nzf.picked.emit("none")
    pv.save_now()
    pid = pv.project.id
    current = dict(pv.project.rules)
    assert current == {"imo_nzf": "2026-12-mepc85"} and pv.notice.isHidden()
    win.show_lobby()
    p = win.store.load(pid)                                 # as if saved by an older version
    p.rules, p.inputs["nzf"] = {"imo_nzf": "2025-04-mepc83"}, "delayed"
    win.store.save(p)
    win.open_project(pid)
    pv = win.project_view
    pos = pv.position_step
    assert not pv.notice.isHidden() and "MEPC 83" in pv.notice_text.text()
    assert pos.rules.nzf.ids == ("as_drafted_2028", "delayed", "not_adopted")
    assert set(pos.nzf.buttons) == set(pos.rules.nzf.ids) and pos.inputs.nzf.currentData() == "delayed"
    old_total = sum(r.total_eur for r in pos.results)
    pv.keep_rules()
    assert pv.notice.isHidden() and win.store.load(pid).rules_kept
    win.show_lobby()
    win.open_project(pid)
    pv = win.project_view
    assert pv.notice.isHidden() and pv.position_step.rules.nzf.version == "2025-04-mepc83"
    pv.use_current_rules()
    pos = pv.position_step
    assert pos.rules.nzf.ids[0] == "as_drafted" and pos.inputs.nzf.currentData() == "as_drafted"
    assert win.store.load(pid).rules == current and not win.store.load(pid).rules_kept
    assert sum(r.total_eur for r in pos.results) == pytest.approx(old_total)   # MEPC 83 "delayed" = two tiers from 2029


def test_decision_odds_modes(win):
    from navigator.ui.pages.decision import odds_for
    pv = start_with_ship(win)
    dec = pv.decision_step
    ids = pv.position_step.rules.nzf.ids
    assert dec.odds_now() == pytest.approx({s: 0.2 for s in ids})
    pv.position_step.nzf.picked.emit("single_tier")
    dec.odds.picked.emit("one")
    assert dec.odds_now()["single_tier"] == 1 and "Single tier" in dec.odds_note.text() or "βαθμίδα" in dec.odds_note.text()
    dec.odds.picked.emit("own")
    assert not dec.own.isHidden()
    dec.own.spins["none"].setValue(0)
    assert dec.odds_now()["none"] == 0 and sum(dec.odds_now().values()) == pytest.approx(1)
    assert odds_for("own", "x", {s: 0 for s in ids}, ids) == {s: 1.0 for s in ids}
    assert dec.snapshot()["odds"] == "own" and dec.snapshot()["odds_own"]["none"] == 0


def test_scenario_fan_and_regret_view(win, tmp_path):
    from PySide6.QtCore import QPointF

    from navigator.ui.pages.report import collect
    pv = start_with_ship(win)
    pv.next_btn.click()
    pos = pv.position_step
    assert set(pos.by_scenario) == set(pos.rules.nzf.ids)
    totals = {s: sum(x.total_eur for x in r) for s, r in pos.by_scenario.items()}
    assert totals["none"] < totals["as_drafted"] and pos.fan.selected == pos.inputs.nzf.currentData()
    pos.fan.picked.emit("single_tier")                            # a click on a line shows that scenario
    pos.recompute()
    assert pos.inputs.nzf.currentData() == "single_tier" and pos.fan.selected == "single_tier"
    assert sum(x.total_eur for x in pos.results) == pytest.approx(totals["single_tier"])
    pos.resize(1400, 900)
    pos.fan.resize(1200, 300)
    row, sid = pos.fan._rows[0] if pos.fan._rows else (None, None)
    if row is not None:
        assert pos.fan._nearest(QPointF(row.center())) == sid
    high = pos.price_level()
    pos._pick_price("high")
    assert pos.scenario().nzf_price_usd == 380 and high == "central"
    pos.inputs.nzf_price.setValue(222)
    assert pos.scenario().nzf_price_usd == 222
    pv.next_btn.click()
    opt = pv.options_step
    for key in ("hull_coating", "rotor_sails", "biofuel_b100"):
        opt.set_ticked(key, True)
    pv.next_btn.click()
    pv.priorities_step.chooser.cards["bwm"][0].click()
    pv.next_btn.click()
    dec = pv.decision_step
    t = dec.scen
    assert t is not None and t.npv.shape == (4, len(pos.rules.nzf.ids))
    assert t.keys[0] == dec.best_key or dec.scen_ranks.shape == t.npv.shape
    dec.scen_views.set_index(1)
    assert dec.scen_sentence.text() == dec.scen_sentences[1] and dec.scen_sentences[1] != dec.scen_sentences[0]
    data = collect(pv, "en")
    assert data.scenarios["regret"].rows and data.position["by_scenario"].rows
    assert len(data.scenarios["regret"].header) == len(pos.rules.nzf.ids) + 3
    from navigator.report.pdf import build_pdf
    from navigator.report.xlsx import build_xlsx
    assert build_pdf(data, tmp_path / "r.pdf").stat().st_size > 10_000
    assert build_xlsx(data, tmp_path / "r.xlsx").exists()
