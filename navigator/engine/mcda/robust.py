"""Robustness to the IMO NZF scenario (decision 0027-5): each option's NPV in every scenario, the ranking
under each scenario, and regret.

    regret(a, s) = max_b NPV(b, s) − NPV(a, s)                 (€, ≥ 0; 0 for the best option in s)
    minimax regret choice = argmin_a max_s regret(a, s)        (Savage; needs no probabilities)
    expected regret(a)    = Σ_s p(s) · regret(a, s)            (under the chosen probabilities)

NPVs come from the vectorised engine at the most likely values of everything else (one draw per
scenario), so they equal the scalar appraisal of each option under that scenario.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from . import criteria as C
from . import ranking as RK
from .smaa import Draws, Simulator


@dataclass(frozen=True)
class ScenarioTable:
    keys: list[str]                 # options (do nothing included when it was asked for)
    scenarios: tuple[str, ...]      # scenario ids of the rules in use
    npv: np.ndarray                 # (A, S) €

    @property
    def regret(self) -> np.ndarray:
        return self.npv.max(axis=0, keepdims=True) - self.npv

    @property
    def worst_regret(self) -> np.ndarray:
        return self.regret.max(axis=1)

    @property
    def minimax(self) -> int:
        """Index of the option with the lowest worst-case regret (first among equals)."""
        return int(np.argmin(self.worst_regret))

    def expected_regret(self, prob: dict[str, float]) -> np.ndarray:
        p = np.array([prob.get(s, 0.0) for s in self.scenarios], float)
        p = p / p.sum() if p.sum() > 0 else np.full(len(p), 1 / len(p))
        return self.regret @ p

    def best_in(self) -> np.ndarray:
        """Index of the highest-NPV option in each scenario (S,)."""
        return self.npv.argmax(axis=0)


def scenario_npv(sim: Simulator, include_do_nothing: bool = True) -> ScenarioTable:
    keys = list(sim.alts)
    ids = sim.rules.nzf.ids
    npv = np.zeros((len(keys) + int(include_do_nothing), len(ids)))
    for si, s in enumerate(ids):
        d = Draws.likely(keys, 1, sim.model, replace(sim.scenario, nzf=s), sim.rules, sim.prices, sim.st)
        for j, k in enumerate(keys):
            npv[j, si] = float(sim.npv(k, d)["npv"][0])
    if include_do_nothing:
        keys = [*keys, C.DO_NOTHING]
    return ScenarioTable(keys, ids, npv)


def rank_by_scenario(x: np.ndarray, w: np.ndarray, npv: np.ndarray) -> np.ndarray:
    """Consensus rank (1 = first) of each option under each scenario: the criteria matrix `x` (A, C)
    with its NPV column replaced by the scenario's NPV; every other criterion is the same in all
    scenarios. Returns (A, S)."""
    col = C.KEYS.index("npv")
    out = np.zeros(npv.shape, int)
    for s in range(npv.shape[1]):
        xs = np.array(x, float, copy=True)
        xs[:, col] = npv[:, s]
        _, cons, _ = RK.consensus(RK.rank_all(xs, w, C.MAXIMISE))
        out[:, s] = cons
    return out
