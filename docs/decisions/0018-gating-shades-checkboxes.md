# 0018 — Steps that need their inputs, one hue per picture, real checkboxes, settings as a dialog

Date: 1 December 2026. Status: implemented.

## Decisions
1. **No moving on without the inputs the analysis needs.** Step 1 needs a ship, step 3 at least one
   ticked measure (or chosen plan), step 4 a weighting method. Until then "Continue" is disabled, the
   footer says what is missing, and neither the stepper nor `go()` opens a later step. If an input is
   taken away later (all measures unticked), the later steps close again (`ProjectView.limit`).
2. **Earlier changes flow through.** A new ship re-runs step 2, re-appraises every measure in step 3
   and drops ticked measures that no longer fit the ship; steps 4–5 follow through the existing
   signals. A test changes the ship at step 5 and checks steps 2–5.
3. **Responsiveness.** Ticking a measure recomputed every shortlisted alternative twice, because the
   cache key held `YearSeries` objects whose text was their memory address; `YearSeries` now compares
   and prints by value, and the shortlist cache is kept per alternative. A tick went from about
   0.15 s to 0.015 s; from the checkbox the tick is drawn first and the later steps follow a moment after.
4. **Checkboxes show a tick** in the accent colour on the panel colour instead of turning into a filled
   colour box; the table ticks stay in step when measures are ticked from elsewhere (tour, restore).
5. **One hue per picture.** Within one chart the items are shades of one blue (`maps.ramp`, stepped in
   lightness at a steady saturation): the WAP donut, cards, result bars and tiles (heaviest darkest on
   the light theme, brightest on the dark; tied items take neighbouring shades so every slice shows),
   and the three regimes (EU ETS, FuelEU, IMO) in every chart and the PDF. Exceptions kept on purpose to
   avoid mix-ups: the options keep distinguishable colours across the decision charts with buoy red for
   the first, and the AHP matrix keeps two contrasting colours for its two directions.
6. **Priorities without icons**, and readable cards: icon badges and the ⓘ were removed (the how-to is a
   read-more under the title), the reset is a text button, cards are at least 250 px wide with names
   wrapping onto two lines; a row with more tied cards than fit wraps onto a second line.
7. **Settings in a centred dialog** (560 px, larger type), with the window behind lightly blurred.
