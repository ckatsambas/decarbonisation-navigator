"""Prepare a new version of a rule file for review (decision 0027-6, 0027-7). Nothing is merged
automatically: the author edits the values, the tests run, the author merges.

    python tools/propose_rules.py imo_nzf 2027-07-mepc86 --reason "MEPC 86 adopted ..."
        new branch rules/imo_nzf-2027-07-mepc86; the file gets the new version tag, the archive
        index records the change, and the current file is copied to the archive as the new version
    python tools/propose_rules.py --sync imo_nzf
        after editing navigator/config/regulation/imo_nzf.json, copy it to its archive entry
    python tools/propose_rules.py --check
        every versioned rule file equals its latest archive entry and the index is consistent
        (run by the tests)

Old versions are never deleted or changed: projects computed with them can still be reopened.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "navigator" / "config" / "regulation"
LABEL = re.compile(r"\d{4}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*")


def _read(p: Path) -> dict:
    return json.loads(p.read_text("utf-8"))


def _write(p: Path, d: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", "utf-8")


def problems(reg: Path = REG) -> list[str]:
    """What is wrong with the archive: missing files, a current file that differs from its entry,
    entries without a successor, more than one current entry."""
    out = []
    idx_path = reg / "archive" / "index.json"
    if not idx_path.exists():
        return ["archive/index.json is missing"]
    idx = _read(idx_path)
    for name, entries in idx.items():
        if not isinstance(entries, list):
            continue
        current = reg / f"{name}.json"
        versions = [e["version"] for e in entries]
        if len(set(versions)) != len(versions):
            out.append(f"{name}: a version appears twice")
        live = [e for e in entries if e.get("valid_to") is None]
        if len(live) != 1 or entries[-1].get("valid_to") is not None:
            out.append(f"{name}: exactly one current version, listed last, is expected")
        for a, b in zip(entries, entries[1:], strict=False):
            if a.get("superseded_by") != b["version"]:
                out.append(f"{name}: {a['version']} should be superseded by {b['version']}")
        for e in entries:
            f = reg / "archive" / e["file"]
            if not f.exists():
                out.append(f"{name}: {e['file']} is missing")
            elif _read(f).get("version") != e["version"]:
                out.append(f"{name}: {e['file']} carries another version tag")
        if current.exists() and entries:
            cur = _read(current)
            if cur.get("version") != entries[-1]["version"]:
                out.append(f"{name}: the current file is not the latest archived version")
            elif (reg / "archive" / entries[-1]["file"]).exists() and _read(reg / "archive" / entries[-1]["file"]) != cur:
                out.append(f"{name}: the current file differs from archive/{entries[-1]['file']} (run --sync)")
    return out


def propose(name: str, label: str, reason: str, reg: Path = REG, today: date | None = None) -> Path:
    """New version `label` of rule file `name`: tag, archive copy and index entry. Returns the copy."""
    if not LABEL.fullmatch(label):
        raise ValueError("label must look like 2027-07-mepc86")
    today = today or date.today()
    current = reg / f"{name}.json"
    idx_path = reg / "archive" / "index.json"
    idx = _read(idx_path)
    entries = idx.setdefault(name, [])
    if any(e["version"] == label for e in entries):
        raise ValueError(f"{name} already has a version {label}")
    d = _read(current)
    if entries:
        last = entries[-1]
        last["valid_to"] = (today - timedelta(days=1)).isoformat()
        last["superseded_by"] = label
    d = {"name": d.get("name", name), "version": label, **{k: v for k, v in d.items() if k not in ("name", "version")}}
    rel = f"{name}/{label}.json"
    entries.append({"version": label, "file": rel, "valid_from": today.isoformat(), "valid_to": None,
                    "superseded_by": None, "reason": reason or "Current."})
    _write(current, d)
    _write(reg / "archive" / rel, d)
    _write(idx_path, idx)
    return reg / "archive" / rel


def sync(name: str, reg: Path = REG) -> Path:
    """Copy the edited current file to its (latest) archive entry."""
    idx = _read(reg / "archive" / "index.json")
    entry = idx[name][-1]
    d = _read(reg / f"{name}.json")
    if d.get("version") != entry["version"]:
        raise ValueError(f"{name}: the current file has version {d.get('version')!r}, the index {entry['version']!r}")
    target = reg / "archive" / entry["file"]
    _write(target, d)
    return target


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name", nargs="?")
    ap.add_argument("label", nargs="?")
    ap.add_argument("--reason", default="")
    ap.add_argument("--sync", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if a.check:
        errs = problems()
        print("\n".join(errs) or "archive consistent")
        return 1 if errs else 0
    if a.sync:
        print(f"copied to {sync(a.name).relative_to(ROOT)}")
        return 0
    if not (a.name and a.label):
        ap.error("give a rule file name and a version label")
    if _git("status", "--porcelain").strip():
        print("commit or stash your changes first")
        return 1
    _git("checkout", "-b", f"rules/{a.name}-{a.label}")
    copy = propose(a.name, a.label, a.reason)
    print(f"branch rules/{a.name}-{a.label}; archive copy {copy.relative_to(ROOT)}")
    print(f"next: edit navigator/config/regulation/{a.name}.json (values, sources, 'checked' dates),")
    print(f"      python tools/propose_rules.py --sync {a.name}; python -m pytest -q; then open a pull request")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
