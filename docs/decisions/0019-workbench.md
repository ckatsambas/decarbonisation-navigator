# 0019 Vessel workbench: profile, route, intelligence panel

**Date:** 2026-12-02 · **Status:** accepted

## Context

An outside review asked for a maritime operations look rather than an ESG dashboard: a contextual
workspace per step, a panel that says what each step means for the vessel, and a clear split between
inputs, calculated results and recommendations. A load-line (Plimsoll) concept was tried and rejected
by the author. A vertical step rail on the left was tried and rejected too: with the panel on the right
it squeezed the workspace.

## Decision

- The steps stay on the horizontal route line above the workspace (as since 0017).
- Step 01 shows a technical vessel profile: a side elevation of the type with callouts for engine power,
  capacity, speed and days at sea, CO₂ and distance (`ui/vessel.py`). It is a schematic of the type.
- Step 03 shows the decarbonisation route: baseline → operational → technical → alternative fuels →
  target, with the FuelEU Maritime reductions for 2030/2040/2050 as red limits (`ui/route.py`). Cuts
  are combined one after the other, so overlaps are not counted twice.
- A collapsible intelligence panel on the right (`ui/workbench.py`, `ui/intel.py`) shows a few cards per
  step, each tagged input, calculated or recommendation. It opens by itself only when the window is at
  least 1560 px wide; once the user toggles it, the width no longer decides.
- Blocks that sat side by side wrap onto more rows when the workspace is narrow (`widgets.Flow`).
- IBM Plex Sans (OFL, with Greek) is bundled and preferred; the app has a ship icon.
- Exporting a report records the time in the project summary, for the lobby.
- Red stays for regulatory limits and the first-ranked option.
