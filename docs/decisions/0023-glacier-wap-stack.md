# 0023 Glacier light theme; WAP questions stack downwards

**Date:** 2026-12-02 · **Status:** accepted (replaces Olive of 0022)

## Context

The author did not like the olive light theme and asked for a light theme built only from the colours
of a photograph of the Earth from orbit. For WAP he asked that the inner steps stack vertically: when
one question is done the next opens below it, and the finished ones stay in view.

## Decision

- **Glacier (light):** frame in ocean blue (#2F3F4B) and the charcoal of space (#1F2328); the work on a
  cloud-white sheet (#EDF1F3) with ice-white cards (#F7F9FA) and deep-ocean ink (#1E2A33); steel blue
  (#46677F) for selections and the highlight; ice (#C9DCE7) for the route on the frame; the grey sand
  of land (#8C8A84, #B5ADA0) as the second neutral. Categorical and family colours come from the same
  photograph (`Palette.cats`, `Palette.families`). The photograph has no warm colour, so limits and the
  first option take the deepest ocean ink in this theme; Terrain keeps orange.
- **WAP:** families, money and operations are rows stacked top to bottom, each with its ladder and its
  own share donut. "Next" opens the next row below with a short fade and scrolls to it; earlier rows
  stay visible and editable; the result opens under the last row. BWM and AHP keep their two columns.
