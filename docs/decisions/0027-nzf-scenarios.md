# 0027 IMO Net-Zero Framework after MEPC 85: scenarios, probabilities, robustness and living rules

**Date:** 2026-12-06 · **Status:** accepted (6 Dec 2026)

## Context

The NZF was approved at MEPC 83 (April 2025); its adoption at MEPC ES.2 was adjourned in October
2025 for one year. MEPC 85 (30 November – 4 December 2026) decided not to resume ES.2 on 4 December,
so the NZF was not adopted in 2026. Negotiations continue in 2027 on an outline of an adjusted
framework, with entry into force expected no earlier than 2029. The open questions are its structure
(one tier or two), its ambition (the initial trajectory and a fixed 2040 value), central carbon
pricing, and an IMO fund. Industry asks for a global measure, if possible in force by 2029, and
considers payments into a central IMO fund unlikely.

The software models three NZF scenarios that differ only in their start year (2028, 2029, none), all
with two tiers at $100/$380, and SMAA gives each a probability of 1/3. The uncertainty now concerns
the framework's form as well as its timing, so the scenarios have to change.

Sources (checked 6 Dec 2026): ENGINE, "MEPC 85: No Friday resumption for extraordinary session"
(1 Dec 2026); gCaptain, "IMO Net-Zero Framework faces major overhaul as climate talks stall again"
(3 Dec 2026); DNV, "IMO MEPC 85: outline for an adjusted GHG framework" (2026); Ship & Bunker, on
the working group's one-tier / two-tier divide (2026); Shippax, "MEPC 85 closes without agreement"
(2026); Global Maritime Forum, "Uncertainty at the IMO: three scenarios and their consequences for
shipping's transition" (2026); UCL Energy Institute, MEPC ES readout (2025).

## Decision

### 1. Scenarios describe the framework's form, not only its date

Each scenario is set by four dimensions: **start**, **structure**, **ambition** and **carbon price**.
Five named scenarios, aligned with the Global Maritime Forum's three plus timing and no measure:

| | Scenario | Start | Structure | Ambition (GFI trajectory) | What a deficit costs |
|---|---|---|---|---|---|
| A | As drafted, delayed | 2029 | Two tiers (base and direct targets) | As drafted at MEPC 83 | Tier 1 $100, Tier 2 $380 per t CO2e; surplus units valued by assumption |
| B | Single tier | 2029 | One target | The base trajectory | One price per t CO2e, uncertain: PERT $100 / mode in the lower range / $380 |
| C | Fuel standard only | 2029 | One target, no carbon price | The base trajectory | No remedial units: the ship meets the target with the cheapest compliant fuel (as FuelEU's least-cost baseline) |
| D | Later and softer | 2030–2031 (uncertain) | One target | Softer until 2035, converging to the drafted 2040 value | As B |
| E | No global measure | — | — | — | Nothing; only the EU regimes apply |

- **Values inside a scenario are distributions, not more scenarios.** Single-tier price, start year
  in D and D's softening are sampled in SMAA (PERT or discrete). The deterministic views use the most
  likely value; the single-tier price follows the price level already chosen in step 2 (low → $100,
  central → most likely, high → $380). Users can override it under the advanced details.
- Every value sits in `config/regulation/imo_nzf.json` with its source, check date and, where
  assumed, `"status": "verify"`.
- Rewards for zero and near-zero fuels are not valued (no reliable rate yet); surplus units keep a
  default value of 0 with a range in SMAA.

### 2. Probabilities: three modes, chosen by the user

- **One scenario**: deterministic.
- **Equal probability** for all five (default; principle of insufficient reason).
- **Own probabilities**.

SMAA draws a scenario per future according to these probabilities, then the values inside it.

### 3. Scenarios that close as events happen (living rules, level 3)

Scenarios depend on a short list of events, each *open*, *happened* or *ruled out*, with source and
date: e.g. "adopted by MEPC in 2027", "two tiers kept", "central carbon price kept", "in force by
2029". When an event is decided, the scenarios that contradict it get probability 0 and the rest are
renormalised, in every mode. The program shows which events are still open.

### 4. Step 2: a fan of cost across scenarios

The cost of doing nothing is drawn as a band from the lowest to the highest scenario each year, with
each scenario's line inside it. Clicking a scenario opens its own detail (the current views: totals,
flow from emissions to cost, milestones).

### 5. Step 5: robustness and regret

- **Ranking by scenario**: which option ranks first under each scenario, and in how many it does.
- **Regret** (second view chip on the same panel, no new panel or step): a heat map of options ×
  scenarios, where regret = best NPV in that scenario − the option's NPV in it (€). One line beneath:
  "Lowest worst-case regret: X" (minimax regret, Savage), with expected regret under the chosen
  probabilities. Explanation under "Read more". In the report: one table.
- Why: SMAA needs probabilities that nobody knows for the IMO outcome; minimax regret needs none.
  When both point to the same option, the recommendation does not depend on the assumed
  probabilities. When they differ, that is a finding.

### 6. Rules archive and traceability (level 4)

- Superseded rule files are never deleted: `config/regulation/archive/<name>/<YYYY-MM-label>.json`
  (e.g. `imo_nzf/2025-04-mepc83.json`, `imo_nzf/2026-12-mepc85.json`) with an index giving each
  version's validity and why it was replaced.
- Every project records the rules version it was computed with. Opening a project computed with
  older rules shows: "The rules have changed since; recompute, or keep the original" (the latter
  loads the archived version).

### 7. Watching the sources (levels 1–2)

- A weekly GitHub workflow checks the source pages (IMO meeting summaries, EUR-Lex, EMSA) for
  changes and opens an issue with the difference and the link.
- `tools/propose_rules.py` prepares a branch with the updated rule file for the author to edit; tests
  and validation run on it; the author merges. Nothing is merged automatically.
- The program itself still never connects to the internet; new rules arrive with a release.

## Limitations

- The scenarios are assumptions about a negotiation, not forecasts; their parameters follow the
  outline and published analyses and will be replaced by the adopted text.
- If a global measure is adopted, the EU may change the ETS for voyages outside the EU (review
  clause); this interaction is not modelled.
- Rewards for zero and near-zero fuels are not valued.
- One ship at a time; no fleet pooling.

## Thesis

- Chapter 2: the NZF from MEPC 83 to MEPC 85.
- Chapter 4: scenario design (form vs values), the three probability modes, event-gated scenarios,
  SMAA with regulatory uncertainty, minimax and expected regret.
- Chapter 5: implementation (rule files, archive, traceability, source watching).
- Chapter 7: the case study per scenario, the fan, the robust choice, SMAA vs regret.

## Implementation (December 2026)

- `config/regulation/imo_nzf.json`, version `2026-12-mepc85`: scenarios with structure, start
  probabilities and trajectory; single-tier price PERT $100 / $150 / $380 (assumed mode); surplus
  units 0 (range 0–100 in SMAA); softening factor 0.5 to 2035, converging by 2040; five events, all
  open at this version. `archive/imo_nzf/2025-04-mepc83.json` keeps the earlier rules; the old ids
  map as delayed → two tiers from 2029, not adopted → no measure.
- The fuel standard is costed as the premium of the biofuel blend that brings the GFI to the target;
  its side effects on the EU ETS and FuelEU are not credited (conservative).
- `engine/mcda/robust.py`: NPV per scenario at the most likely values, rank per scenario (NPV column
  replaced, everything else unchanged), regret, minimax and expected regret.
- Step 2: fan across scenarios; the single-tier price follows the EU carbon price level unless set in
  the details. Step 5: probability modes, open questions, and the panel "Under each IMO scenario"
  with the ranking and regret views. Report and workbook: tables by scenario.
- Projects record their rule versions; older projects open with archived rules and offer recompute or
  keep. `.github/workflows/sources.yml` and `tools/propose_rules.py` keep the rules current.

## Work plan (after approval)

1. Rule files: new `imo_nzf.json` schema with the five scenarios and events; archive of the MEPC 83
   version; engine support for one tier, no price (least-cost fuel) and softened trajectories; tests.
2. Probabilities and events in SMAA and the two-stage plan; project rules version and the
   recompute / keep prompt.
3. Step 2 fan with drill-down; step 5 ranking by scenario and regret view; report tables.
4. Source watcher workflow and `propose_rules.py`.
5. Case study rerun (AGHIA MARINA) and validation; README, SECURITY (no change to the offline
   promise) and this note set to accepted.
