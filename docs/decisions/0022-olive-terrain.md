# 0022 Olive and Terrain, a 3D vessel model, a dimmed backdrop for dialogs

**Date:** 2026-12-02 · **Status:** accepted (replaces the palettes of 0020)

## Context

After trying v0.2.0 the author kept the node flow of step 2 and the intelligence panel, liked the idea
of the vessel sketch but not its flat line drawing, and found both palettes poor, the dark one most.
He asked for olive, green and brown backgrounds with white, beige and ecru details in the light theme,
the font of an olive UI kit, the colours of a terrain-style dark dashboard (orange only as an
exception), and a settings window that dims the app behind it like Discord.

## Decision

- **Olive (light):** the frame (top bar, step bar, lobby) in olive, the bottom bar in bark brown; the
  step's work on an ecru sheet with white-ecru cards and dark olive ink; moss for selections and the
  highlight; sage for the route on the frame.
- **Terrain (dark, default):** near-black with a green cast, mint for data and the highlight, orange
  only for limits and the option that comes first (`theme.alert`, `maps.red()`).
- One-hue pictures follow the palette (`ramp_hue`, `ramp_sat`, `ramp_l`): moss on Olive, mint on Terrain.
- **Manrope** (OFL, with Greek), bundled as static instances 400 to 800 so Qt matches the weights.
- **Vessel profile:** a flat-shaded 3D model of the type seen from above the starboard bow (hull bands,
  deck arrangement per type, superstructure, funnel, engine room dashed through the side) on a
  translucent sea with a chart grid and slowly moving waves.
- **Settings:** the app behind fades into the dark and the window fades in; the window keeps its size.
- Texts that named a colour ("in red") now name the role ("the highlight colour").
