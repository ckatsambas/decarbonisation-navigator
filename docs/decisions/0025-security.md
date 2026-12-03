# 0025 Security hardening

**Date:** 2026-12-03 · **Status:** accepted

## Context

The author asked for the software to be hardened against attacks. A desktop program with no network
access, no server and no code execution from files is attacked through what it reads (project files,
EU MRV workbooks, account and settings files) and what it opens (links). An audit found: project ids
used as paths without checks (writing outside the projects folder), unbounded and unchecked project
files, names rendered as rich text, Excel formula injection, matplotlib maths from names, links of any
scheme, unchecked xlsx archives, account records trusted as written (one could make account deletion
remove an unrelated folder), user-name timing, scrypt below today's guidance, and workflows with more
permission than needed.

## Decision

- `navigator/data/safety.py` gathers the defences: `read_json` (size, depth, no NaN/Infinity),
  `plain_json` (JSON values only, within limits), `clean_text` (no control or bidirectional characters,
  no angle brackets, capped length), `safe_id` (12 hex characters), `check_workbook` (plain xlsx within
  size, inflation and ratio limits, safe part names).
- Projects: every field checked and clamped; ids that are not the app's own replaced; a file whose name
  is not its id is skipped; a damaged part of a project falls back to defaults instead of closing it.
- Names from EU MRV, project files and renames go through `clean_text`.
- Excel: text cells are always text. PDF: `text.parse_math` off. Links: `widgets.open_link` with an
  allowed-scheme list.
- Accounts: scrypt n = 2^17 (OWASP), with older hashes re-hashed at sign-in and the recovery hash
  keeping its own cost; unknown names cost a full hash; passwords capped at 1 024 characters; invalid
  records ignored; ids checked before any folder is touched; damaged sessions end; `accounts.json`
  written with mode 600 on POSIX.
- Settings checked against known values at start.
- CI: read-only permissions by default, write only for the release job, actions pinned to commits,
  `persist-credentials: false`, SHA-256 checksums attached to releases, `bandit` and `pip-audit` on every
  push. `tests/test_security.py` reproduces each attack.
- `SECURITY.md` states the threat model and its limits: accounts separate users but do not encrypt;
  the programs are not code-signed.
