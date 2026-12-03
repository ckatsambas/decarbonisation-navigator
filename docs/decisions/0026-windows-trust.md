# 0026 Windows trust: fewer false detections, ready for signing, compass icon

**Date:** 2026-12-03 · **Status:** accepted

## Context

On Windows, the program opened with a SmartScreen warning and could be flagged by Microsoft Defender.
The author asked to avoid this, without encrypting projects, and chose the lobby's compass rose as the
program's icon.

## Decision

- **Folder build (onedir) on Windows**, not a single self-extracting `.exe`: nothing unpacks into
  `%TEMP%` at every start, the behaviour antivirus heuristics most associate with malware. The release
  zip holds the folder; the program is `DecarbonisationNavigator.exe` inside it.
- **No UPX**, a **full version resource** (company, product, description, version, copyright) and an
  **icon** on the executable; `pkg_resources` and `setuptools` left out of the package.
- **Bootloader built from source** in the release workflow (falls back to the stock one if the build
  fails), so the launcher is not shared byte for byte with every other PyInstaller program.
- **Signing ready:** a step with Azure Trusted Signing (pinned to a commit) runs only when the signing
  secrets exist. SmartScreen's warning disappears only with a certificate; SECURITY.md explains the
  options and how to report a false positive to Microsoft.
- **Icon:** the compass rose of the lobby on Glacier's ocean blue, drawn by `workbench.draw_compass`
  for the window and taskbar, and saved as `resources/icon.ico` (16 to 256 px, each size drawn, not
  scaled) and `icon.png` (macOS). Below 40 px the rose is simplified so it stays sharp.
