# 0017 — Settings behind a gear, one palette per mode, titles instead of questions

Date: 1 December 2026. Status: implemented.

## Context
The author asked for a calmer, more professional interface across the app, following the UI/UX and
front-end guidance he added (sentence case, no all-caps labels, no repeated words close together,
explanations on demand), with a nautical-chart identity and the beige of the light mode kept.

## Decisions
1. **Settings behind a gear.** Scope (EU/WW, only inside a project), language, appearance and chart
   animations, plus the version, moved from the top bar into a popup under a ⚙ button next to help.
   The top bar keeps only navigation, the project name, settings, help and the account. The tour points
   at the gear for settings and for the scope.
2. **One palette per mode** (nautical chart, author's choice among three proposals):
   light "chart paper" — background #EFE8DA, panel #FBF7EF, ink #18324A, sea teal #1F6F78, buoy red
   #B5523B; dark "night bridge" — background #0E1A27, panel #15263A, text #DCE6EC, sea-glass #6FB7B0,
   lamp amber #E0B15C. One categorical set for both modes (harbour blue, seagrass, slate lilac, brass,
   rose, kelp, shallow-water cyan, driftwood) feeds options, criteria families, plan groups and the PDF;
   hard-coded colours elsewhere were pointed at it.
3. **Titles, not questions.** Page and section headings are short noun phrases ("Company priorities",
   "The cost of doing nothing", "Criteria families"); help texts, read-more folds and details stay.
4. **Sentence case everywhere.** About 85 headings and labels that were written in capitals are now in
   sentence case (Greek with its accents); panel titles are larger and darker instead of small spaced
   capitals. Acronyms (EU ETS, IMO NZF, WAP) stay as they are. The lobby's eyebrow was removed because
   the wordmark above already names the app.
