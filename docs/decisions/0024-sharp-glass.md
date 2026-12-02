# 0024 Sharp and translucent

**Date:** 2026-12-02 · **Status:** accepted

## Context

With the colours settled, the author found that the references looked sleeker because they are
sharper and more transparent.

## Decision

- Hairline edges (white 8% on Terrain, ink 11% on Glacier) and tight radii: 12 px for panels and cards,
  8 px for buttons and inputs, 6 px for the pill of a segmented choice.
- Glass panels (white 3.5% on Terrain, 78% on Glacier) over a faint dot grid on the step's sheet
  (`pages.base.DotSheet`).
- A pick or a highlight is tinted with a hairline in the accent colour, not filled: segmented choices,
  the summary sentence, the current WAP stage, the advice card, the map toggle, first place in the
  ranking. Only the primary button stays solid.
- Panel titles smaller and muted, so the figures carry the brightness; chart grids dotted; chart lines
  thinner with a lighter halo.
- The node flow of step 2 and the vessel model are unchanged.
