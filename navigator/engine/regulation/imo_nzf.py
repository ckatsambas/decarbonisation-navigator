"""IMO Net-Zero Framework: GHG fuel intensity (GFI), remedial units and the scenarios of decision 0027.

    base, direct (year) = 93.3 × (1 − reduction)               gCO2e/MJ
    two tiers:   GFI > base          → Tier 2 (GFI − base)·E at $380 + Tier 1 (base − direct)·E at $100
                 direct < GFI ≤ base → Tier 1 (GFI − direct)·E at $100
                 GFI ≤ direct        → surplus units (direct − GFI)·E at an assumed value (0 by default)
    one tier:    one target (the base trajectory), deficit (GFI − base)·E at one uncertain price
    fuel standard: one target, no remedial units; the cost is the cheapest compliant fuel, priced in
                 engine.compliance where the market prices are known
    none:        no global measure

E is the energy used on international voyages in the year (MJ); deficits are in t CO2e.
Each scenario sets a structure, a start (probability per first year) and a trajectory ("drafted" or
"softened": the drafted reductions scaled by a factor until 2035, converging to the drafted 2040
value). All values are in config/regulation/imo_nzf.json.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from .. import fuels as F
from .. import params as _params
from ..models import AnnualEmissions, Ship, YearSeries
from ..uncertainty import Estimate

SCENARIOS = ("as_drafted", "single_tier", "fuel_standard", "later_softer", "none")
STRUCTURES = ("two_tier", "single_tier", "standard", "none")
LEVELS = ("low", "central", "high")
EVENT_STATES = ("open", "happened", "ruled_out")


@dataclass(frozen=True)
class ScenarioSpec:
    id: str
    structure: str                        # two_tier | single_tier | standard | none
    start: dict[int, float]               # first compliance year → probability
    trajectory: str = "drafted"           # drafted | softened

    @property
    def likely_start(self) -> int | None:
        """Most probable first year (the earliest among equals); None = never applies."""
        if not self.start or self.structure == "none":
            return None
        top = max(self.start.values())
        return min(y for y, p in self.start.items() if p == top)

    def start_at(self, u: float) -> int | None:
        """First year for a uniform draw u in [0, 1)."""
        if not self.start or self.structure == "none":
            return None
        acc = 0.0
        tot = sum(self.start.values()) or 1.0
        years = sorted(self.start)
        for y in years:
            acc += self.start[y] / tot
            if u < acc:
                return y
        return years[-1]


@dataclass(frozen=True)
class Event:
    id: str
    excludes_if_happened: tuple[str, ...]
    excludes_if_ruled_out: tuple[str, ...]


def canonical(scenario: str) -> str:
    """Current scenario id for any id, including those of the MEPC 83 rules."""
    if scenario in SCENARIOS:
        return scenario
    return _LEGACY.get(scenario, "as_drafted")


_LEGACY = {"delayed": "as_drafted", "not_adopted": "none"}


@dataclass(frozen=True)
class NzfRules:
    reference: float
    base: YearSeries
    direct: YearSeries
    tier1_usd: float
    tier2_usd: float
    surplus_usd: float
    gwp: dict[str, float]
    min_gt: float
    eur_per_usd: float
    specs: dict[str, ScenarioSpec]
    single_price: Estimate                # USD per t CO2e, one-tier scenarios
    surplus_range: Estimate               # USD per surplus unit, sampled in SMAA
    soften: tuple[float, int, int]        # factor, until, converge
    events: dict[str, Event]
    event_state: dict[str, str]
    version: str = ""
    aliases: dict[str, str] = field(default_factory=dict)    # other ids that mean one of these

    @classmethod
    def load(cls, override_dir: Path | None = None) -> NzfRules:
        return cls.from_params(_params.load("imo_nzf", override_dir=override_dir))

    @classmethod
    def from_params(cls, ps) -> NzfRules:
        if "single_price_usd" not in ps.values:
            return cls._from_mepc83(ps)
        base = {int(y): float(v) for y, v in ps["base_target"].items()}
        base.update({int(y): float(v) for y, v in ps["base_target_after_2040"].items()})
        direct = {int(y): float(v) for y, v in ps["direct_target"].items()}
        direct.update({int(y): float(v) for y, v in ps["direct_target_after_2035"].items()})
        ru = ps["ru_price_usd"]
        specs = {k: ScenarioSpec(k, v["structure"], {int(y): float(p) for y, p in v["start"].items()},
                                 v.get("trajectory", "drafted")) for k, v in ps["scenarios"].items()}
        sp = ps["single_price_usd"]
        sr = ps["surplus_unit_range_usd"]
        so = ps["softening"]
        events = {k: Event(k, tuple(v["excludes_if_happened"]), tuple(v["excludes_if_ruled_out"]))
                  for k, v in ps["events"].items()}
        _LEGACY.update(ps["legacy_scenarios"])
        return cls(reference=float(ps["reference"]), base=YearSeries(base), direct=YearSeries(direct),
                   tier1_usd=float(ru["tier1"]), tier2_usd=float(ru["tier2"]),
                   surplus_usd=float(ps["surplus_unit_value_usd"]), gwp=dict(ps["gwp100"]),
                   min_gt=float(ps["min_gross_tonnage"]), eur_per_usd=float(ps["eur_per_usd"]),
                   specs=specs, single_price=Estimate(sp["low"], sp["likely"], sp["high"], "usd", "imo_nzf"),
                   surplus_range=Estimate(sr["low"], sr["likely"], sr["high"], "usd", "imo_nzf"),
                   soften=(float(so["factor"]), int(so["until"]), int(so["converge"])), events=events,
                   event_state=dict(ps["event_state"]), version=getattr(ps, "version", ""))

    @classmethod
    def _from_mepc83(cls, ps) -> NzfRules:
        """Rules of the MEPC 83 schema (archive 2025-04-mepc83): three scenarios that differ only in
        their start, all with two tiers."""
        base = {int(y): float(v) for y, v in ps["base_target"].items()}
        base.update({int(y): float(v) for y, v in ps["base_target_after_2040"].items()})
        direct = {int(y): float(v) for y, v in ps["direct_target"].items()}
        direct.update({int(y): float(v) for y, v in ps["direct_target_after_2035"].items()})
        ru = ps["ru_price_usd"]
        rename = {"as_drafted": "as_drafted_2028"}           # its own label: two tiers from 2028
        specs = {rename.get(k, k): ScenarioSpec(rename.get(k, k), "none" if v["first_year"] is None else "two_tier",
                                                {} if v["first_year"] is None else {int(v["first_year"]): 1.0})
                 for k, v in ps["scenarios"].items()}
        sur = float(ps["surplus_unit_value_usd"])
        return cls(reference=float(ps["reference"]), base=YearSeries(base), direct=YearSeries(direct),
                   tier1_usd=float(ru["tier1"]), tier2_usd=float(ru["tier2"]), surplus_usd=sur,
                   gwp=dict(ps["gwp100"]), min_gt=float(ps["min_gross_tonnage"]),
                   eur_per_usd=float(ps["eur_per_usd"]), specs=specs,
                   single_price=Estimate(ru["tier1"], ru["tier1"], ru["tier2"], "usd", "imo_nzf"),
                   surplus_range=Estimate(sur, sur, sur, "usd", "imo_nzf"), soften=(1.0, 2035, 2040),
                   events={}, event_state={}, version=getattr(ps, "version", ""),
                   aliases={"as_drafted": "as_drafted_2028", "none": "not_adopted"})

    # -------------------------------------------------------------- scenarios
    @property
    def ids(self) -> tuple[str, ...]:
        """Scenario ids of these rules, in file order (the current rules: SCENARIOS)."""
        return tuple(self.specs)

    def match(self, scenario: str) -> str | None:
        """The id of these rules that means `scenario` (old or new id), or None."""
        if scenario in self.specs:
            return scenario
        if self.aliases.get(scenario) in self.specs:
            return self.aliases[scenario]
        c = canonical(scenario)
        return c if c in self.specs else None

    def resolve(self, scenario: str) -> str:
        """Like `match`, falling back to the first scenario."""
        return self.match(scenario) or self.ids[0]

    def spec(self, scenario: str) -> ScenarioSpec:
        return self.specs[self.resolve(scenario)]

    def structure(self, scenario: str) -> str:
        return self.spec(scenario).structure

    def first_year(self, scenario: str) -> int | None:
        return self.spec(scenario).likely_start

    def price_for_level(self, level: str) -> float:
        """Single-tier price for the step 2 price level: low → low, central → most likely, high → high."""
        sp = self.single_price
        return {"low": sp.low, "central": sp.likely, "high": sp.high}.get(level, sp.likely)

    def prices(self, scenario: str, single_usd: float | None = None) -> tuple[float, float]:
        """(Tier 1, Tier 2) USD per t CO2e; a single tier prices every deficit unit the same."""
        st = self.structure(scenario)
        if st == "two_tier":
            return self.tier1_usd, self.tier2_usd
        if st == "single_tier":
            p = self.single_price.likely if single_usd is None else float(single_usd)
            return p, p
        return 0.0, 0.0

    def factor(self, year: int, scenario: str) -> float:
        """Share of the drafted reduction required in `year` (1 unless the trajectory is softened)."""
        if self.spec(scenario).trajectory != "softened":
            return 1.0
        f, until, conv = self.soften
        if year <= until:
            return f
        if year >= conv:
            return 1.0
        return f + (1 - f) * (year - until) / (conv - until)

    def targets(self, year: int, scenario: str, start: int | None = None) -> tuple[float, float] | None:
        """(base, direct) gCO2e/MJ, or None when the measure does not apply. One-target scenarios
        return the base target twice. `start` overrides the most likely first year."""
        sp = self.spec(scenario)
        first = start if start is not None else sp.likely_start
        if sp.structure == "none" or first is None or year < first:
            return None
        k = self.factor(year, scenario)
        base = self.reference * (1 - k * self.base.at(year))
        if sp.structure != "two_tier":
            return base, base
        return base, self.reference * (1 - k * self.direct.at(year))

    def gate(self, prob: Mapping[str, float], state: Mapping[str, str] | None = None) -> dict[str, float]:
        """Probabilities after the decided events: contradicted scenarios get 0, the rest are
        renormalised. If every scenario is excluded the input is returned normalised."""
        state = dict(self.event_state if state is None else state)
        mapped: dict[str, float] = {}
        for k, v in prob.items():                     # old ids on current rules map to the new ones
            key = self.match(k)
            if key is not None:
                mapped[key] = mapped.get(key, 0.0) + float(v)
        prob = mapped or {s: 1.0 for s in self.ids}   # probabilities written for other rules: equal
        out = {s: max(float(prob.get(s, 0.0)), 0.0) for s in self.ids}
        for k, ev in self.events.items():
            st = state.get(k, "open")
            gone = ev.excludes_if_happened if st == "happened" else ev.excludes_if_ruled_out if st == "ruled_out" else ()
            for s in gone:
                if s in out:
                    out[s] = 0.0
        tot = sum(out.values())
        if tot <= 0:
            raw = {s: max(float(prob.get(s, 0.0)), 0.0) for s in self.ids}
            t = sum(raw.values())
            return {s: v / t for s, v in raw.items()} if t else {s: 1 / len(self.ids) for s in self.ids}
        return {s: v / tot for s, v in out.items()}

    def in_scope(self, ship: Ship) -> bool:
        if ship.ets_scope_override is not None:
            return ship.ets_scope_override
        return ship.gross_tonnage >= self.min_gt


@dataclass(frozen=True)
class NzfYear:
    year: int
    applies: bool
    energy_mj: float
    gfi: float
    base: float
    direct: float
    tier1_t: float
    tier2_t: float
    surplus_t: float
    cost_usd: float          # positive = cost, negative = income from surplus units
    cost_eur: float
    structure: str = "two_tier"
    bio_t: float = 0.0       # fuel standard: biofuel blended to meet the target (t)


def tier_cost(gfi: float, energy_mj: float, base: float, direct: float, rules: NzfRules,
              prices: tuple[float, float] | None = None) -> tuple[float, float, float, float]:
    """(tier 1 t, tier 2 t, surplus t, cost USD) for one year; `prices` = (Tier 1, Tier 2) USD/t,
    default the two-tier prices. With base == direct every deficit unit is Tier 2."""
    p1, p2 = prices if prices is not None else (rules.tier1_usd, rules.tier2_usd)
    tier1 = tier2 = surplus = 0.0
    if gfi > base:
        tier2 = (gfi - base) * energy_mj / 1e6
        tier1 = (base - direct) * energy_mj / 1e6
    elif gfi > direct:
        tier1 = (gfi - direct) * energy_mj / 1e6
    else:
        surplus = (direct - gfi) * energy_mj / 1e6
    return tier1, tier2, surplus, tier1 * p1 + tier2 * p2 - surplus * rules.surplus_usd


def nzf_path(ship: Ship, emissions: Callable[[int], AnnualEmissions], mix: Callable[[int], F.FuelMix],
             years: range, scenario: str = "as_drafted", rules: NzfRules | None = None,
             fuels: dict[str, F.Fuel] | None = None, domestic_only: bool = False,
             single_usd: float | None = None, start: int | None = None) -> list[NzfYear]:
    """Year by year. Under a fuel standard the deficit is reported as Tier 2 units with no cost;
    engine.compliance.price_standard turns it into the cost of the cheapest compliant fuel."""
    rules = rules or NzfRules.load()
    fuels = fuels or F.load()
    scenario = rules.resolve(scenario)
    structure = rules.structure(scenario)
    prices = rules.prices(scenario, single_usd)
    out = []
    for y in years:
        t = rules.targets(y, scenario, start)
        if t is None or domestic_only or not rules.in_scope(ship):
            out.append(NzfYear(y, False, 0, 0, t[0] if t else 0, t[1] if t else 0, 0, 0, 0, 0, 0, structure))
            continue
        base, direct = t
        m = mix(y)
        energy = F.fuel_tonnes(emissions(y).co2.total, m, fuels) * F.energy_per_t(m, fuels)
        gfi = F.intensity(m, fuels, rules.gwp)
        tier1, tier2, surplus, usd = tier_cost(gfi, energy, base, direct, rules, prices)
        if structure == "standard":
            surplus, usd = 0.0, 0.0
        out.append(NzfYear(y, True, energy, gfi, base, direct, tier1, tier2, surplus, usd, usd * rules.eur_per_usd,
                           structure))
    return out


def standard_need(gfi: float, base: float, i_bio: float) -> float:
    """Energy share of biofuel (intensity i_bio) that brings `gfi` down to `base` (0–1)."""
    if gfi <= base:
        return 0.0
    if gfi <= i_bio:
        return 1.0
    return min((gfi - base) / (gfi - i_bio), 1.0)
