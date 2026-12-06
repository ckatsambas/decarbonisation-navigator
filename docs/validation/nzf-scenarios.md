# IMO NZF scenarios after MEPC 85: checks and case study

Decision note: [0027](../decisions/0027-nzf-scenarios.md). Rules version `2026-12-mepc85`.

## How the scenario engine is checked

| Check | Where |
|---|---|
| Two tiers: GFI, Tier 1 and Tier 2 units and cost for an HFO ship against a hand calculation (2028 start kept as a regression case) | `tests/test_regimes.py::test_nzf_tiers_and_scenarios` |
| Single tier: one target (the base trajectory), every deficit unit at one price; price by level (low / central / high = $100 / $150 / $380) or override | `tests/test_nzf_scenarios.py` |
| Softened trajectory: factor 0.5 to 2035, 0.7 in 2037, 1 from 2040; start 2030 or 2031 | idem |
| Fuel standard: the blend share brings the GFI exactly to the target; cost = blend tonnes × premium | idem |
| No measure: no NZF cost in any year | idem |
| The vectorised engine (SMAA) equals the scalar engine in every scenario, at the most likely values | `test_vectorised_engine_matches_scalar_in_every_scenario` |
| Archived MEPC 83 rules still compute, scalar and vectorised; the MEPC 83 "delayed" outcome gives the same cost as today's two tiers from 2029 | `test_engine_runs_with_archived_rules`, `tests/test_ui_smoke.py::test_older_rules_recompute_or_keep` |
| Event gating renormalises; regret, minimax and expected regret against a textbook example | `test_events_close_contradicted_scenarios`, `test_regret_and_ranking_by_scenario` |
| Archive consistency (every version kept, current file = latest entry) | `tools/propose_rules.py --check`, `tests/test_living_rules.py` |

## Case study: AGHIA MARINA (IMO 9577604), worldwide view, central prices

Cost of doing nothing, 2024–2050 (least-cost FuelEU compliance):

| IMO scenario | Total | 2030 | 2035 |
|---|---:|---:|---:|
| Two tiers (2029) | €30.63m | €243k | €968k |
| Fuel standard | €25.03m | €141k | €732k |
| Single tier ($150) | €17.54m | €126k | €603k |
| Later, softer | €16.59m | €102k | €464k |
| No measure | €9.85m | €87k | €416k |

The IMO outcome alone moves the cost of inaction by a factor of three. The two-tier draft is the
dearest because deficits above the base target pay $380; a fuel standard costs less than two tiers
but more than a single tier at the central price, since the whole gap must be closed with biofuel.

Options under each scenario (NPV, € thousands; regret against the best option in the scenario):

| Option | Two tiers | Single tier | Fuel standard | Later, softer | No measure | Worst-case regret | Expected regret |
|---|---:|---:|---:|---:|---:|---:|---:|
| Slow steaming −10% | 711 | 184 | 423 | 111 | −103 | 341 | 137 |
| Propulsion-improving devices | 499 | 330 | 407 | 307 | 238 | **212** | **46** |
| Low-friction hull coating | 380 | 271 | 320 | 256 | 212 | 331 | 114 |
| Engine tuning | 301 | 235 | 265 | 226 | 198 | 410 | 157 |
| No investment | 0 | 0 | 0 | 0 | 0 | 711 | 402 |

Findings for chapter 7:

- With the company's weights, slow steaming ranks first in all five scenarios: the multi-criteria
  recommendation does not depend on the IMO outcome.
- On NPV alone, propulsion-improving devices have the lowest worst-case regret (€212k) and also the
  lowest expected regret under equal chances, so the NPV-robust choice does not depend on the
  probabilities either. Slow steaming earns most if the two tiers come, and loses money if no global
  measure is adopted; the devices pay off in every scenario.
- The two answers differ because the ranking weighs nine criteria and regret looks at NPV only; the
  report shows both.

Reproduce: `python tools/case_study.py OUT_DIR` (report and workbook include the tables above).
