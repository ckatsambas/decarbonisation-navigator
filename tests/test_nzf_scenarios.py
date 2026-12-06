"""IMO NZF scenarios after MEPC 85 (decision 0027): structures, starts, prices, softening, fuel standard,
event gating, the rules archive and the vectorised engine against the scalar one."""
import json
from dataclasses import replace

import numpy as np
import pytest

from navigator.engine import economics as EC
from navigator.engine import fuels as F
from navigator.engine import library as L
from navigator.engine import measures as M
from navigator.engine import params as P
from navigator.engine import reference as R
from navigator.engine.compliance import Profile, Rules, Scenario, evaluate, for_level
from navigator.engine.mcda import criteria as C
from navigator.engine.mcda import smaa as S
from navigator.engine.models import AnnualEmissions, ScopeSplit, Ship, ShipCategory, YearSeries
from navigator.engine.regulation.imo_nzf import SCENARIOS, NzfRules, canonical, nzf_path, standard_need

RULES = Rules.load()
NZ = RULES.nzf
FUELS = RULES.fuels
SHIP = Ship(imo="1", name="Test", ship_type="Bulk carrier", category=ShipCategory.CARGO, gross_tonnage=44_000)
EM = AnnualEmissions(co2=ScopeSplit(outside=10_000 * 3.114))


def const(v):
    return lambda _y: v


def test_five_scenarios_with_their_form():
    assert SCENARIOS == ("as_drafted", "single_tier", "fuel_standard", "later_softer", "none")
    assert {s: NZ.structure(s) for s in SCENARIOS} == {
        "as_drafted": "two_tier", "single_tier": "single_tier", "fuel_standard": "standard",
        "later_softer": "single_tier", "none": "none"}
    assert [NZ.first_year(s) for s in SCENARIOS] == [2029, 2029, 2029, 2030, None]
    assert NZ.spec("later_softer").start_at(0.2) == 2030 and NZ.spec("later_softer").start_at(0.7) == 2031
    assert NZ.version == "2026-12-mepc85"


def test_legacy_ids_map_to_current_scenarios():
    assert canonical("delayed") == "as_drafted" and canonical("not_adopted") == "none"
    assert canonical("single_tier") == "single_tier"


def test_single_tier_prices_every_deficit_unit_the_same():
    assert NZ.targets(2029, "single_tier") == (pytest.approx(NZ.targets(2029, "as_drafted")[0]),) * 2
    assert [NZ.price_for_level(x) for x in ("low", "central", "high")] == [100, 150, 380]
    y = nzf_path(SHIP, const(EM), const({"hfo": 1}), range(2029, 2030), "single_tier", NZ, FUELS, single_usd=200)[0]
    deficit = (y.gfi - y.base) * y.energy_mj / 1e6
    assert y.tier1_t == 0 and y.tier2_t == pytest.approx(deficit)
    assert y.cost_usd == pytest.approx(deficit * 200)
    two = nzf_path(SHIP, const(EM), const({"hfo": 1}), range(2029, 2030), "as_drafted", NZ, FUELS)[0]
    assert two.tier1_t > 0 and two.cost_usd != pytest.approx(y.cost_usd)


def test_softened_trajectory_converges_to_the_drafted_2040_value():
    assert NZ.factor(2032, "later_softer") == 0.5 and NZ.factor(2035, "later_softer") == 0.5
    assert NZ.factor(2037, "later_softer") == pytest.approx(0.7)
    assert NZ.factor(2040, "later_softer") == 1.0 and NZ.factor(2032, "single_tier") == 1.0
    assert NZ.targets(2029, "later_softer") is None
    assert NZ.targets(2030, "later_softer")[0] == pytest.approx(93.3 * (1 - 0.5 * 0.08))
    assert NZ.targets(2040, "later_softer") == NZ.targets(2040, "single_tier")
    assert NZ.targets(2030, "later_softer", start=2031) is None


def test_fuel_standard_costs_the_cheapest_compliant_blend():
    profile = Profile(SHIP, EM, {"hfo": 1.0})
    sc = Scenario(eua=YearSeries.constant(80), nzf="fuel_standard", baseline="pay", bio_premium_usd=500)
    res = {r.year: r for r in evaluate(profile, sc, range(2028, 2032), RULES)}
    assert res[2028].nzf.cost_eur == 0 and not res[2028].nzf.applies
    z = res[2030].nzf
    bio = FUELS[RULES.markets.bio_fuel]
    hfo_gfi = F.intensity({"hfo": 1.0}, FUELS, NZ.gwp)
    share = standard_need(hfo_gfi, z.base, bio.wtw(NZ.gwp))
    assert 0 < share < 1
    assert (1 - share) * hfo_gfi + share * bio.wtw(NZ.gwp) == pytest.approx(z.base)
    assert z.bio_t == pytest.approx(share * z.energy_mj / (bio.lcv * 1e6))
    assert z.cost_usd == pytest.approx(z.bio_t * 500) and z.tier2_t == 0 and z.surplus_t == 0
    assert standard_need(10.0, z.base, bio.wtw(NZ.gwp)) == 0.0


def test_no_global_measure_costs_nothing():
    profile = Profile(SHIP, EM, {"hfo": 1.0})
    res = evaluate(profile, Scenario(nzf="none", baseline="pay"), range(2026, 2051), RULES)
    assert all(not r.nzf.applies and r.nzf.cost_eur == 0 for r in res)


def test_price_level_sets_the_single_tier_price_unless_overridden():
    assert for_level(Scenario(), "high", RULES).nzf_price_usd == 380
    assert for_level(Scenario(nzf_price_usd=123), "high", RULES).nzf_price_usd == 123


def test_events_close_contradicted_scenarios():
    eq = {s: 0.2 for s in SCENARIOS}
    assert NZ.gate(eq) == pytest.approx(eq)                               # all events open
    g = NZ.gate(eq, {"carbon_price_kept": "happened"})
    assert g["fuel_standard"] == 0 and g["none"] == 0
    assert g["as_drafted"] == pytest.approx(1 / 3)
    g = NZ.gate(eq, {"two_tiers_kept": "ruled_out", "in_force_2029": "ruled_out"})
    assert g == pytest.approx({"as_drafted": 0, "single_tier": 0, "fuel_standard": 0, "later_softer": 0.5, "none": 0.5})
    every = {k: "happened" for k in NZ.events}                            # contradictory: fall back
    assert sum(NZ.gate(eq, every).values()) == pytest.approx(1)


def test_rules_archive_keeps_every_version():
    idx = P.archive_index()
    versions = [e["version"] for e in idx["imo_nzf"]]
    assert versions == ["2025-04-mepc83", "2026-12-mepc85"]
    old = P.load_version("imo_nzf", "2025-04-mepc83")
    assert old.version == "2025-04-mepc83" and set(old["scenarios"]) == {"as_drafted", "delayed", "not_adopted"}
    assert old["scenarios"]["as_drafted"]["first_year"] == 2028
    current = P.CONFIG_DIR / "regulation" / "imo_nzf.json"
    latest = P.CONFIG_DIR / "regulation" / "archive" / idx["imo_nzf"][-1]["file"]
    assert json.loads(current.read_text("utf-8")) == json.loads(latest.read_text("utf-8"))
    assert "imo_nzf" in P.available() and not any("mepc" in n for n in P.available())
    with pytest.raises(KeyError):
        P.load_version("imo_nzf", "1999-01-none")


@pytest.fixture(scope="module")
def sim():
    lib = M.load()
    model = M.model_for(L.profile(R.by_key("bulk:60000-99999"), "deep_sea"))
    keys = ["hull_coating", "biofuel_b100", "carbon_capture"]
    sc = Scenario(eua=YearSeries(RULES.markets.eua_paths["central"]), view="ww")
    st = C.Settings(2027, 20, "high", 0.08)
    return S.Simulator(model, {k: (lib[k],) for k in keys}, sc, st, RULES), lib, model, sc, st


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_vectorised_engine_matches_scalar_in_every_scenario(sim, scenario):
    s, lib, model, sc, st = sim
    sc = replace(sc, nzf=scenario)
    d = S.Draws.likely(list(s.alts), 2, model, sc, RULES, EC.default_prices(), st)
    for k in s.alts:
        scalar = EC.appraise(model, [lib[k]], sc, st.start, 0.5, st.prices, 0.08, end=st.end, rules=RULES).npv
        assert s.npv(k, d)["npv"] == pytest.approx(np.full(2, scalar), rel=1e-9, abs=1.0), (scenario, k)


def test_vectorised_start_year_follows_the_draw(sim):
    s, *_ = sim
    d = S.Draws.sample(list(s.alts), 400, s.model, RULES, s.prices, {"later_softer": 1})
    yrs = s.start_year(d)
    assert set(np.unique(yrs)) == {2030.0, 2031.0}
    assert set(np.unique(d.scenario)) == {SCENARIOS.index("later_softer")}
    assert 100 <= d.nzf_price.min() and d.nzf_price.max() <= 380


def test_archived_rules_still_load_as_parameters():
    assert NzfRules.load().specs["none"].likely_start is None


def test_engine_runs_with_archived_rules(sim):
    _s, lib, model, sc, st = sim
    old = Rules.load_versions({"imo_nzf": "2025-04-mepc83"})
    assert old.nzf.ids == ("as_drafted_2028", "delayed", "not_adopted") and old.versions == {"imo_nzf": "2025-04-mepc83"}
    assert old.nzf.targets(2028, "as_drafted") is not None and NZ.targets(2028, "as_drafted") is None
    assert old.nzf.resolve("none") == "not_adopted" and old.nzf.resolve("single_tier") == "as_drafted_2028"
    s = S.Simulator(model, {"hull_coating": (lib["hull_coating"],)}, sc, st, old)
    for nz in old.nzf.ids:
        sc2 = replace(sc, nzf=nz)
        d = S.Draws.likely(["hull_coating"], 2, model, sc2, old, EC.default_prices(), st)
        scalar = EC.appraise(model, [lib["hull_coating"]], sc2, st.start, 0.5, st.prices, 0.08, end=st.end, rules=old).npv
        assert s.npv("hull_coating", d)["npv"] == pytest.approx(np.full(2, scalar), rel=1e-9, abs=1.0), nz
    r = S.run(s, n=200, nzf_prob={"as_drafted": 1, "none": 1})
    assert r.acceptability.shape[0] == 2


def test_project_rule_versions_are_checked():
    from navigator.data.projects import LEGACY_RULES, Project
    assert Project.from_dict({"inputs": {"gt": 1}}).rules == LEGACY_RULES          # saved before versions
    assert Project.from_dict({}).rules == {}
    p = Project.from_dict({"rules": {"imo_nzf": "2026-12-mepc85", "../x": "a", "fuels": "<b>", "cii": 3}})
    assert p.rules == {"imo_nzf": "2026-12-mepc85"} and p.rules_kept is False
    assert Project.from_dict(json.loads(Project(rules={"imo_nzf": "v"}, rules_kept=True).to_json())).rules_kept


def test_regret_and_ranking_by_scenario(sim):
    from navigator.engine.mcda import robust as RB
    s, lib, model, sc, st = sim
    t = RB.scenario_npv(s)
    assert t.keys[-1] == C.DO_NOTHING and t.npv.shape == (4, 5) and (t.npv[-1] == 0).all()
    k = t.keys.index("hull_coating")
    sc2 = replace(sc, nzf="none")
    scalar = EC.appraise(model, [lib["hull_coating"]], sc2, st.start, 0.5, st.prices, 0.08, end=st.end, rules=RULES).npv
    assert t.npv[k, SCENARIOS.index("none")] == pytest.approx(scalar, rel=1e-9, abs=1.0)
    reg = t.regret
    assert (reg >= 0).all() and (reg.min(axis=0) == 0).all()
    assert t.minimax == int(np.argmin(reg.max(axis=1)))
    assert t.expected_regret({"none": 1}) == pytest.approx(reg[:, SCENARIOS.index("none")])
    assert t.expected_regret({}) == pytest.approx(reg.mean(axis=1))
    # textbook example: minimax regret picks the hedge that is never best
    hedge = RB.ScenarioTable(["a", "b", "c"], ("x", "y"), np.array([[10.0, 0.0], [0.0, 10.0], [7.0, 7.0]]))
    assert hedge.minimax == 2 and list(hedge.best_in()) == [0, 1]
    x = np.array([[a_npv, 0, 0, 9, 0, 0, 5, 5, 0] for a_npv in (1.0, 2.0)])
    ranks = RB.rank_by_scenario(x, np.full(len(C.KEYS), 1 / len(C.KEYS)), np.array([[5.0, 0.0], [0.0, 5.0]]))
    assert ranks.tolist() == [[1, 2], [2, 1]]
