# Security

Decarbonisation Navigator is a desktop program. It does not connect to the internet, runs no
server, executes no code from files, and sends nothing anywhere. Its attack surface is the files it
reads and the links it opens. Decision note: [docs/decisions/0025-security.md](docs/decisions/0025-security.md).

## What is defended, and how

| Input from outside | Risk | Defence | Test |
|---|---|---|---|
| Project file (`.dnproj`) from someone else | Writing outside the projects folder through a crafted id; crashing or poisoning the app with huge, deeply nested, NaN/Infinity or wrongly typed values | Ids must be 12 hex characters or are replaced; files over 8 MB, nesting over 24 levels, more than 200 000 values or non-finite numbers are refused; every field is type-checked and clamped; a damaged part of a project falls back to defaults | `tests/test_security.py` |
| Names in data (ship, company, project) | Qt rendering them as rich text: fake links, remote or local images, hidden direction-override characters | `clean_text` removes control and bidirectional characters and angle brackets, and caps the length, wherever names enter (EU MRV reads, project files, renames) | `test_clean_text…`, `test_project_fields…` |
| EU MRV workbooks | Zip bombs, XML expansion, path tricks inside the archive | Size cap (300 MB), inflated size cap (2 GB), compression-ratio cap (250), required xlsx structure, no absolute or `..` part names; parsing by `python-calamine` (Rust, no entity expansion) | `test_workbook_checks…` |
| Excel report | Formula injection: a name starting with `=` becoming a live formula | Every text cell is written as text | `test_names_never_become_excel_formulas` |
| PDF report | A `$` in a name starting matplotlib maths and breaking the export | Maths parsing is off | `test_report_text_never_starts_maths` |
| Links in the interface | Launching programs or local files through `file:`, `javascript:` or custom schemes | Links open only through `open_link`: `https`/`http` for sources, `file` only for the export folder the app itself wrote | `test_links_open_only…` |
| Local accounts (`accounts.json`) | Guessing passwords; learning which user names exist; an edited file deleting folders or crashing the app | scrypt n = 2^17, r = 8, p = 1 with 16-byte salts (older hashes upgraded at sign-in); constant-time comparison; unknown names cost a full hash; lock-out after five wrong passwords (30 s, doubling); passwords capped at 1 024 characters; records with invalid ids or names are ignored; the file is readable only by its owner (POSIX) | `test_hostile_account_records…`, `test_unknown_user…`, `test_old_password_hashes…` |
| Settings | An edited value stopping the program at start | Language, theme and interface size are checked against the known values | — |
| SQL | Injection through search text | Every value is a bound parameter; column names come from the app's own schema and are checked | bandit |

## What it does not claim

- **Local accounts separate people who share one computer; they do not encrypt.** Anyone who can read
  the user's files can read the projects. For confidentiality, use the operating system's user
  accounts and disk encryption (BitLocker, FileVault). Encrypting projects with a key derived from the
  password is a possible next step.
- **The programs are not code-signed.** Windows SmartScreen and macOS Gatekeeper will warn on first
  start. Verify the download instead (below). Signing needs a paid certificate (Windows) and an Apple
  Developer account (macOS).
- No software is "unbreakable". These defences cover the known ways in for a program of this kind, and
  the checks below keep them in place.

## Verifying a download

Each release carries `SHA256SUMS.txt`, made by the same workflow that built the programs from the
tagged source. Compare it with the file you downloaded:

- Windows (PowerShell): `Get-FileHash DecarbonisationNavigator-Windows.zip -Algorithm SHA256`
- macOS / Linux: `shasum -a 256 DecarbonisationNavigator-macOS.zip`

## Checks on every push

The `Tests` workflow runs the test suite (including `tests/test_security.py`), `bandit` (static
analysis, no findings allowed) and `pip-audit` (known vulnerabilities in the dependencies). Workflows
run with read-only permissions; only the job that attaches files to a release can write, and every
third-party action is pinned to a commit.

## Reporting a problem

Please write to the author privately through GitHub (Security → Report a vulnerability) rather than
opening a public issue.
