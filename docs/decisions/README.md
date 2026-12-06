# Design decisions

One short note per significant choice: the context, the options considered, what was chosen
and what follows from it. These notes are the raw material for thesis chapter 6
(design and development).

| No. | Decision |
|---|---|
| [0001](0001-desktop-python-stack.md) | Desktop application in Python and PySide6, engine-first |
| [0002](0002-sourced-parameters.md) | Regulatory parameters as sourced, editable data |
| [0003](0003-charts-and-language.md) | pyqtgraph + matplotlib; JSON language catalogues |
| [0004](0004-eu-mrv-data.md) | EU MRV import, in-port rule, GWP check, ETS validation and coverage ratio |
| [0005](0005-regimes-and-worldwide-scope.md) | FuelEU, IMO NZF and CII engines; EU/WW views with (a)(b)(c) worldwide estimate |
| [0006](0006-guided-interface.md) | Guided interface: lobby, six-step route, nautical-chart identity |
| [0007](0007-phase2-plan.md) | Phase 2 plan: ship size, worldwide range, PERT uncertainty, baselines, validation |
| [0008](0008-estimation-methods.md) | Estimation methods: size (EEDI + fuel per hour + type range), EU share, PERT, least-cost baseline, standard ships |
| [0009](0009-phase3-plan.md) | Phase 3 plan: 25 adaptive measures, IMO-study power model, fuel price paths, NPV |
| [0010](0010-phase4-plan.md) | Phase 4 plan: criteria tree, BWM/AHP, four ranking methods + consensus, SMAA-2 on inputs and weights |
| [0011](0011-decision-graphics.md) | Decision graphics: rank heatmap, priority map over two family weights, quiet animations with an off switch |
| [0012](0012-animated-charts.md) | Animated QPainter charts in every step; fan of futures, radars, donut, exact priority map, turnable 3D; switchable views |
| [0013](0013-clicked-judgements.md) | Step 4: click scales for BWM, comparison matrix for AHP, ranges as tooltips |
| [0014](0014-phase5a-plans-and-report.md) | Phase 5a: timed plans, MILP Pareto front, two-stage adaptive plan, plans in MCDA/SMAA, PDF + Excel report |
| [0015](0015-first-launch-accounts-tour.md) | First launch: local accounts (guest, terms), preferences with interface size, guided tour on the real app, Help menu |
| [0016](0016-wap-weights.md) | Step 4: method chooser first; WAP on a one-movement ladder (LP ranges, barycentre, ASI) for beginners, BWM/AHP for intermediate/advanced users; SMAA samples the WAP polyhedron; PDF report flow layout with a layout check |
| [0017](0017-settings-palette-titles.md) | Settings behind a gear; one nautical palette per mode with a shared categorical set; titles instead of questions; sentence case |
| [0018](0018-gating-shades-checkboxes.md) | Steps need their inputs; earlier changes flow through; faster ticks; real checkboxes; one hue per picture; priorities without icons; settings dialog |
| [0019](0019-workbench.md) | Vessel profile on step 1, decarbonisation route with FuelEU limits on step 3, collapsible intelligence panel (input / calculated / recommendation), wrapping blocks, IBM Plex Sans; horizontal stepper kept |
| [0020](0020-deep-sea.md) | Deep sea (dark, default) and Harbour (light) palettes, beige retired; one solid teal highlight; rounded flat panels, pill choices, open tables, smooth haloed lines; no gradients |
| [0021](0021-node-flow.md) | Node flow: project map (one column per step, click to open) and the emissions-to-cost flow in step 2 (nodes only where the content is a flow); links weighted by share, moving particles, hover focus |
| [0022](0022-olive-terrain.md) | Olive (light: olive/bark frame, ecru sheet) and Terrain (dark: green-black, mint, orange as exception) palettes; Manrope; 3D vessel model; dimmed backdrop for settings |
| [0023](0023-glacier-wap-stack.md) | Glacier light theme from a photograph of the Earth (ocean, space, cloud, ice, land); WAP questions stack downwards with earlier ones kept in view |
| [0024](0024-sharp-glass.md) | Sharp and translucent: hairlines, tight radii, glass panels over a dot grid, tinted picks instead of filled blocks, muted panel titles, dotted chart grids |
| [0025](0025-security.md) | Security hardening: checked and bounded project files, safe ids, cleaned names, no formula or maths injection, allowed-scheme links, xlsx bomb checks, stronger scrypt and safer accounts, least-privilege pinned CI with checksums, bandit and pip-audit |
| [0026](0026-windows-trust.md) | Windows: folder build without UPX, version resource and icon, own bootloader, automatic signing once a certificate exists; compass-rose icon |
| [0027](0027-nzf-scenarios.md) | IMO NZF after MEPC 85: five scenarios by form (two tiers, single tier, fuel standard, later and softer, none), three probability modes, event-gated scenarios, fan across scenarios, ranking by scenario and regret, rules archive and traceability, source watching |
