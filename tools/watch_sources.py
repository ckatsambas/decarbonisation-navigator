"""Weekly check of the sources behind the rule files (decision 0027-7). Runs in GitHub Actions only;
the application itself never connects to the internet.

    python tools/watch_sources.py STATE.json OUT_DIR

Reads every https source of navigator/config/regulation/*.json and tools/watchlist.json, fetches the
page, reduces it to its text lines and compares them with STATE.json. For each page whose text changed
it writes OUT_DIR/<n>.md (first line: issue title; the rest: body with the link and the new lines).
The workflow opens one issue per file. Nothing in the repository is changed.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.request
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "navigator" / "config" / "regulation"
WATCHLIST = Path(__file__).with_name("watchlist.json")
MAX_BYTES = 3_000_000
MAX_NEW_LINES = 40
FAILS_BEFORE_ISSUE = 3


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "head"}
    BLOCK = {"p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "td", "th"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def text_lines(html: str) -> list[str]:
    """Visible text of a page, one block per line, whitespace collapsed; short or numeric-only lines
    (dates of the visit, counters) are dropped so that only content changes count."""
    p = _Text()
    p.feed(html)
    out = []
    for raw in "".join(p.parts).split("\n"):
        line = re.sub(r"\s+", " ", raw).strip()
        if len(line) >= 25 and not re.fullmatch(r"[\d\s.,:/-]+", line):
            out.append(line)
    return out


def line_hash(line: str) -> str:
    return hashlib.sha256(line.encode("utf-8")).hexdigest()[:10]


def new_lines(old_hashes: list[str], lines: list[str]) -> list[str]:
    seen = set(old_hashes)
    return [x for x in lines if line_hash(x) not in seen]


def safe_md(line: str) -> str:
    """External text for an issue body: no fences, no mentions, bounded length."""
    line = line.replace("`", "'").replace("@", "@​")
    return line[:240] + ("…" if len(line) > 240 else "")


def sources() -> list[tuple[str, str]]:
    """(title, url) of every https source, without duplicates."""
    out, seen = [], set()
    files = sorted(REG.glob("*.json"))
    for f in files:
        for s in json.loads(f.read_text("utf-8")).get("sources", {}).values():
            url = s.get("url", "")
            if url.startswith("https://") and url not in seen:
                seen.add(url)
                out.append((s.get("title", url), url))
    if WATCHLIST.exists():
        for s in json.loads(WATCHLIST.read_text("utf-8"))["pages"]:
            if s["url"].startswith("https://") and s["url"] not in seen:
                seen.add(s["url"])
                out.append((s["title"], s["url"]))
    return out


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "decarbonisation-navigator-source-watch"})
    with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310 - https only, checked by the caller
        data = r.read(MAX_BYTES + 1)[:MAX_BYTES]
        charset = r.headers.get_content_charset() or "utf-8"
    return data.decode(charset, errors="replace")


def check(state: dict, pages: list[tuple[str, str]], get=fetch, today: str | None = None) -> tuple[dict, list[tuple[str, str]]]:
    """New state and the issues to open: (title, body)."""
    today = today or date.today().isoformat()
    issues = []
    for title, url in pages:
        old = state.get(url, {})
        try:
            lines = text_lines(get(url))
        except Exception as e:  # noqa: BLE001 - any failure is reported, never fatal
            fails = int(old.get("fails", 0)) + 1
            state[url] = {**old, "fails": fails}
            if fails == FAILS_BEFORE_ISSUE:
                issues.append((f"Source unreachable: {title[:80]}",
                               f"{url}\n\nThe weekly check could not read this page {fails} times in a row "
                               f"({type(e).__name__}). Check whether it moved and update its rule file."))
            continue
        hashes = sorted({line_hash(x) for x in lines})
        digest = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
        if old.get("hash") and old["hash"] != digest:
            added = new_lines(old.get("lines", []), lines)
            if added:
                shown = "\n".join(safe_md(x) for x in added[:MAX_NEW_LINES])
                more = f"\n\n…and {len(added) - MAX_NEW_LINES} more new lines." if len(added) > MAX_NEW_LINES else ""
                issues.append((f"Source changed: {title[:80]}",
                               f"{url}\n\nChanged since {old.get('checked', 'the last check')} (seen {today}). "
                               f"New text on the page:\n\n```text\n{shown}\n```{more}\n\n"
                               "If a rule value is affected, run `python tools/propose_rules.py <rule> <label>` "
                               "and follow its steps. Nothing is changed automatically."))
        state[url] = {"hash": digest, "lines": hashes, "checked": today, "fails": 0}
    return state, issues


def main(argv: list[str]) -> int:
    state_path, out = Path(argv[1]), Path(argv[2])
    state = json.loads(state_path.read_text("utf-8")) if state_path.exists() else {}
    state, issues = check(state, sources())
    out.mkdir(parents=True, exist_ok=True)
    for i, (title, body) in enumerate(issues):
        (out / f"{i:02d}.md").write_text(f"{title}\n{body}\n", "utf-8")
    state_path.write_text(json.dumps(state, indent=1, sort_keys=True), "utf-8")
    print(f"{len(issues)} issue(s) to open")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
