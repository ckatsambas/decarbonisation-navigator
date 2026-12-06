# Decarbonisation Navigator

**Which decarbonisation investment suits a particular ship best, under the EU ETS, FuelEU Maritime and
the IMO Net-Zero Framework, and how certain is that answer?**

Decarbonisation Navigator is a desktop program for Windows and macOS that answers this question for a
real ship. It takes the ship's reported emissions, works out what doing nothing will cost under each
carbon regulation until 2050, appraises 27 technical, operational and fuel measures on that ship, finds
the best investment plans over time, lets the company state what matters to it, ranks the options with
four multi-criteria methods, tests the ranking against thousands of possible futures, and ends with a
report for management.

It is developed alongside an undergraduate thesis at the University of West Attica. The interface is
in English and Greek.

![The six steps of an assessment, with the vessel intelligence panel on the right](docs/screenshots/3-measures.png)

## Who it is for

- **Shipowners, technical and commercial managers** who must decide which retrofit, operational change
  or fuel to invest in, and need the numbers for one specific ship rather than a fleet average.
- **Decision makers without a background in decision science.** The program guides the user through
  six steps, asks plain questions, and explains every result in a sentence; the method details are
  there for those who want them.
- **Consultants, researchers and students** who need a transparent, reproducible model. All
  calculations live in a separate engine that can be imported from a notebook, every regulatory
  parameter carries its source, and the design decisions are written down in `docs/decisions/`.

## What it does

An assessment is a project that moves through six steps. Each step unlocks the next, and every change
flows forward automatically.

| Step | Question | What the user does | What the program computes |
|---|---|---|---|
| 1 · Ship | Which ship? | Finds a ship in EU MRV by IMO number, name or company, or picks a standard ship of a given type and size | The ship's emissions history, an estimate of its size, its worldwide activity and a calibrated power model; a 3D model of the ship type with its particulars |
| 2 · Cost of inaction | What does doing nothing cost? | Chooses carbon-price and IMO scenarios and the baseline | EU ETS, FuelEU Maritime and IMO Net-Zero costs and the CII rating, year by year to 2050, shown as a flow from emissions to cost; a fan of that cost across the five IMO scenarios, each one a click away |
| 3 · Measures | What could the ship do? | Ticks the measures to compare; sets installation year, service life, fuel prices and discount rate | Cut, investment, NPV, payback and cost per tonne avoided for each of 27 measures; the decarbonisation route against the FuelEU limits; the Pareto front of timed investment plans and a two-stage adaptive plan |
| 4 · Priorities | What matters to the company? | Orders criteria on a ladder (WAP) or compares them (BWM, AHP) | Criteria weights, their ranges and how stable they are |
| 5 · Decision | Which option, and how sure? | Sets the chances of the IMO scenarios and runs the uncertainty analysis | Rankings by four methods, the ranking and the regret of each option under each IMO scenario, option profiles, a priority map, and SMAA-2 acceptabilities over thousands of futures |
| 6 · Report | What do we tell the board? | Picks the language | A PDF report and an Excel workbook with every table |

A project map shows the whole assessment as one flow of nodes, from the vessel to the report.

<p>
  <img src="docs/screenshots/vessel-model.gif" width="49%" alt="The 3D model of the ship type with its particulars">
  <img src="docs/screenshots/emissions-to-cost.gif" width="49%" alt="Emissions turning into the cost of each regulation">
</p>

## How it works: the calculations

Everything below is in `navigator/engine/`, which never imports the interface. The same code produces
the numbers in the program, in the report and in the thesis.

### 1. The ship

- **Data.** The program ships with the public EU MRV emission reports published by EMSA for 2018–2025
  (26,178 ships). Partial-year reports are kept apart and combined per year.
- **Size** (`engine/sizing.py`). EU MRV does not publish deadweight or gross tonnage, so the size is
  estimated from two signals, each with its own spread: the published efficiency index (EEDI, EEXI or
  EIV, inverted through the IMO reference line) and fuel per hour at sea (regressed on size per ship
  type with the Fourth IMO GHG Study class averages). The result is a minimum / most likely / maximum
  estimate.
- **Worldwide activity** (`engine/estimate.py`). EU MRV records only voyages that touch the EU, while
  the IMO framework applies to all international voyages. The EU share of activity is entered by the
  user or estimated from MRV hours at sea against the days at sea typical for the ship's type and
  size (Fourth IMO GHG Study).
- **Power model** (`engine/power.py`). The bottom-up method of the Fourth IMO GHG Study: main-engine
  power from the Admiralty law, `P = δw · MCR · (v / v_ref)³ / (ηw · ηf)`, auxiliary engines and boilers
  from the study's tables, and specific fuel consumption on the engine load curve
  `SFC = SFC_base · (0.455 L² − 0.710 L + 1.280)`. The model is calibrated so that it reproduces the
  ship's reported fuel, and every measure is then applied as a change to this model.
- **Fuels** (`engine/fuels.py`). Well-to-wake intensity per fuel by the FuelEU Annex II method,
  including methane slip: `TtW = [(1 − slip)(Cf_CO2 + Cf_CH4·GWP_CH4 + Cf_N2O·GWP_N2O) + slip·GWP_CH4] / LCV`.

### 2. The regulations (`engine/regulation/`)

| Regime | What the engine computes |
|---|---|
| **EU ETS** | Covered CO2e = Σ gases GWP × Σ scopes coverage × tonnes (100% within and between EU ports, 50% to or from them); allowances = covered × phase-in × (1 − ice-class reduction); cost = allowances × EUA price, paid in the following year |
| **FuelEU Maritime** | Balance = (target − GHG intensity) × energy in scope, with target = 91.16 gCO2e/MJ × (1 − reduction); penalty = deficit ÷ (intensity × 41,000) × €2,400, rising 10% for each consecutive deficit year |
| **IMO Net-Zero Framework** | GHG fuel intensity against the base and direct targets (93.3 gCO2e/MJ × (1 − reduction)). After MEPC 85 (December 2026) left the framework unadopted, five scenarios describe its possible form: **A** two tiers as drafted from 2029 (Tier 2 at $380, Tier 1 at $100 per t CO2e); **B** a single tier from 2029 at one uncertain price (PERT $100 / $150 / $380); **C** a fuel standard with no carbon price, met with the cheapest compliant biofuel blend; **D** later (2030–2031) and softer to 2035, converging to the drafted 2040 target; **E** no global measure |
| **CII** | Attained AER against the required value `a · capacity^(−c) · (1 − Z)`, rated A to E |

Two baselines are available for "doing nothing": pay every FuelEU penalty, or meet FuelEU at least
cost each year with drop-in biofuel. The program validates its EU ETS figures against EMSA's own ETS
emissions for every ship: see `docs/validation/eu-ets-vs-emsa.md` (bulk carriers: 93.6% within ±5%).

### 3. Measures and their economics

- **The library** (`config/technology/measures.json`, `engine/measures.py`). 27 measures in five groups:
  operation (slow steaming, just-in-time arrival, weather routing, trim), hull (coatings, cleaning, air
  lubrication), machinery (propulsion devices, waste-heat recovery, engine tuning and de-rating,
  batteries, shore power and more), wind (rotor sails, suction wings, rigid sails, kite) and fuels
  (biofuels, LNG, methanol and ammonia dual-fuel conversion, onboard carbon capture). Each declares
  where it applies, its effect on the power model as a minimum / likely / maximum range, how its cost
  scales with the ship, its life, days off-hire, the measures it excludes, and its sources.
- **Appraisal** (`engine/economics.py`). For each year:
  `cash flow = Δ fuel + Δ shore electricity + Δ carbon cost (ETS + FuelEU + IMO) − OPEX − CAPEX − off-hire − extra days at sea`,
  and `NPV = Σ cash flow / (1 + r)^(y − base year)` up to the end of the ship's life (at most 2050),
  with residual value for measures that outlive the horizon. Outputs: NPV, payback year and cost per
  tonne CO2e avoided.
- **Investment plans** (`engine/optimise.py`, `engine/plan.py`). A mixed-integer programme chooses which
  measures to install and in which year, for the highest NPV at every level of emissions cut
  (ε-constraint Pareto front). Interactions between measures are kept exact with McCormick
  inequalities, mutually exclusive measures and a yearly budget are constraints, and it is solved with
  HiGHS through SciPy. A two-stage plan then shows what to install now and what to decide later, once
  prices and the IMO outcome are known.

### 4. Priorities: criteria weights (`engine/mcda/`)

Options are judged on nine criteria in five families: **money** (NPV, investment), **climate** (CO2
cut), **technology** (maturity, TRL), **operations** (days off-hire, cargo space lost, fuel availability,
safety) and **regulation** (exposure to the IMO framework).

- **WAP**, Weights Assessment through Prioritisation (Tsotsolas, Spyridakos, Siskos & Salmon, 2019).
  The user places criteria on a ladder: same row means equal, an empty row between two means "clearly
  more important". This gives a range of ratios between consecutive classes, so the admissible weights
  form a polyhedron. Linear programmes find each weight's range, the barycentre gives the weights, and
  an average stability index tells how firmly the answers fix them. Nothing can be inconsistent.
- **BWM**, Best-Worst Method (Rezaei, 2015, 2016), linear model, with the input-based consistency ratio
  of Liang, Brunelli & Rezaei (2020).
- **AHP** (Saaty, 1980): principal eigenvector and consistency ratio.
- **Entropy** and **CRITIC**: weights from the data, for comparison only.

### 5. Decision: rankings and uncertainty

- **Rankings** (`mcda/ranking.py`): SAW, TOPSIS, PROMETHEE II and VIKOR, each on the same decision
  matrix and weights, and a consensus that shows where the methods agree (mean Spearman correlation).
- **Uncertainty** (`engine/uncertainty.py`, `mcda/smaa.py`). Every estimated input (ship size, EU share,
  technology effects and costs, fuel and carbon prices) is a PERT distribution. The IMO scenario is drawn
  first, with equal chances, only the scenario chosen in step 2, or the user's own chances, and then the
  values inside it (single-tier price, start year, value of surplus units). SMAA-2
  (Lahdelma & Salminen, 2001) draws thousands of futures and weight vectors consistent with the
  user's answers, with common random numbers so all options face the same future. It reports the
  rank acceptability of each option, its central weights and its confidence factor. The physics is
  computed on a grid of effect quantiles and interpolated, and the money is vectorised with NumPy, so
  10,000 futures take seconds.
- **Robustness to the IMO outcome** (`mcda/robust.py`). Each option's NPV under each scenario gives its
  rank in that scenario and its regret, the NPV it gives up against the best option there (Savage).
  Minimax regret picks the option whose worst regret is smallest without any probabilities; expected
  regret uses the chosen chances. When the two agree, the recommendation does not depend on how likely
  each IMO outcome is thought to be.

### 6. Parameters and sources

Every regulatory and technical value (`navigator/config/`) is stored as JSON with its source and the
date it was checked. A file with the same name in a user folder overrides individual values, so a rule
change does not need a new build. Values still to be confirmed are flagged in the files.

Rules change, so they are versioned. Every version of a rule file stays in
`navigator/config/regulation/archive/` with an index of when it applied and why it was replaced. A
project records the versions it was computed with; opened after the rules have changed, it offers to
recompute with the current rules or keep the original. Scenarios depend on open questions (for the IMO:
adopted in 2027, two tiers kept, carbon price kept, in force by 2029, negotiations abandoned); once one
is decided, the scenarios it contradicts get no chance. A weekly GitHub workflow checks the source
pages and opens an issue when one changes, and `tools/propose_rules.py` prepares the new version on a
branch for review. Nothing is merged automatically, and the program itself never goes online.

## Security

The program does not connect to the internet, runs no server, executes no code from files and sends
nothing anywhere. Its attack surface is the files it reads and the links it opens, and each is
defended:

- **Project files** are size-limited, depth-limited and type-checked, may not contain NaN or Infinity,
  and can never write outside the projects folder.
- **Names** from data or files are cleaned before display, so they cannot carry links, images or hidden
  direction characters.
- **EU MRV workbooks** are checked against zip bombs and malformed archives.
- **Reports** cannot be used for Excel formula injection or PDF maths injection.
- **Links** open only with allowed schemes (`https`, and `file` for the export folder).
- **Local accounts** store passwords as scrypt hashes (n = 2^17, r = 8, p = 1), compare them in constant
  time, lock out repeated guesses and resist user-name probing.

Every push runs the test suite (including `tests/test_security.py`, which reproduces each attack),
`bandit` and `pip-audit`. The workflows use least privilege with actions pinned to commits, and each
release carries SHA-256 checksums. The full threat model, its limits and how to verify a download are
in [SECURITY.md](SECURITY.md).

## Download and run

Get the latest release from **Releases**: `DecarbonisationNavigator-Windows.zip` (unzip and run
`DecarbonisationNavigator.exe` inside the folder) or `DecarbonisationNavigator-macOS.zip`. Check the
download against `SHA256SUMS.txt` in the same release.

The programs are not yet code-signed. On first start, Windows SmartScreen may say "Windows protected
your PC": choose **More info → Run anyway**. On macOS, open the app with right-click → **Open**. The
Windows build is a plain folder with a described executable, which avoids the most common causes of
false antivirus detections; see SECURITY.md for signing.

### From source

```bash
python -m pip install -e ".[dev]"      # Python 3.12 or newer
python -m navigator                    # start the program
python -m pytest                       # 147 tests
ruff check navigator tests tools       # style and errors
```

```python
from navigator.engine.regulation import eu_ets   # the engine works on its own, e.g. in a notebook
```

### Updating the EU MRV data

To add a newer EMSA release, download the yearly files from THETIS-MRV (https://mrv.emsa.europa.eu →
Emission reports) into one folder, then use **Ship → Import EU MRV files…** in the program, or:

```bash
python -m navigator.data.mrv build path/to/folder             # into the program's data folder
python tools/validate_ets.py data/mrv.sqlite                   # writes docs/validation/
python tools/bundle_mrv.py data/mrv.sqlite                     # refresh the copy shipped with the program
```

### Case study and recordings

```bash
python tools/case_study.py out/        # a real bulk carrier through every step: screenshots, PDF, Excel
python tools/record_case.py out/       # the same, as a video with GIFs (needs ffmpeg)
```

### Building the programs

Publishing a release on GitHub (Releases → Draft a new release → a new tag such as `v0.3.0` on `main`)
builds, tests and self-tests the Windows and macOS programs, then attaches them to the release with
their checksums. `pyinstaller --noconfirm navigator.spec` builds locally.

## Project structure

```
navigator/
  engine/          calculations only, no interface code
    regulation/    EU ETS, FuelEU Maritime, IMO Net-Zero Framework, CII
    mcda/          criteria, WAP, BWM, AHP, rankings, SMAA-2, robustness and regret
    power, fuels, sizing, estimate, measures, economics, optimise, plan, uncertainty
  data/            EU MRV importer and database, projects, local accounts, input safety
  report/          PDF (matplotlib) and Excel (openpyxl) report
  config/          regulatory and technical parameters as JSON, each value with its source;
                   regulation/archive keeps every earlier version
  i18n/            English and Greek texts, switched live
  ui/              PySide6 interface: lobby, six steps, charts, node flows, vessel model, themes
docs/decisions/    one note per design decision
docs/validation/   checks of the engine against published data
tests/             pytest: engine against worked examples, interface smoke tests, security tests
tools/             data building, validation, case study, recording, source watch, rule versions
```

## Limitations

- One ship at a time: fleets, FuelEU pooling, banking and borrowing are not modelled.
- The IMO scenarios are assumptions about a negotiation, not forecasts; they will be replaced by the
  adopted text. Rewards for zero and near-zero fuels are not valued, and a change of the EU ETS for
  voyages outside the EU after a global measure is not modelled.
- Measure costs and effects come from published studies and are given as ranges, not quotes.
- Outermost-region and small-island exemptions from the EU ETS are not applied automatically.

## Licence and author

© 2026 Christos Katsampas. All rights reserved until the program is released under an open-source
licence on completion of the thesis; see [LICENSE](LICENSE).
