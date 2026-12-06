"""The rules archive tool and the weekly source check (decision 0027-6, 0027-7), offline."""
import importlib.util
import json
import shutil
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PR = _load("propose_rules")
WS = _load("watch_sources")


def test_shipped_archive_is_consistent():
    assert PR.problems() == []


def test_propose_then_sync_keeps_every_version(tmp_path):
    reg = tmp_path / "regulation"
    shutil.copytree(ROOT / "navigator" / "config" / "regulation", reg)
    old_current = json.loads((reg / "imo_nzf.json").read_text("utf-8"))
    copy = PR.propose("imo_nzf", "2027-07-mepc86", "MEPC 86 outcome", reg, date(2027, 7, 20))
    idx = json.loads((reg / "archive" / "index.json").read_text("utf-8"))["imo_nzf"]
    assert [e["version"] for e in idx] == ["2025-04-mepc83", "2026-12-mepc85", "2027-07-mepc86"]
    assert idx[1]["valid_to"] == "2027-07-19" and idx[1]["superseded_by"] == "2027-07-mepc86"
    assert json.loads((reg / "archive" / "imo_nzf" / "2026-12-mepc85.json").read_text("utf-8")) == old_current
    assert PR.problems(reg) == []
    d = json.loads((reg / "imo_nzf.json").read_text("utf-8"))
    d["values"]["eur_per_usd"]["value"] = 0.9
    (reg / "imo_nzf.json").write_text(json.dumps(d), "utf-8")
    assert any("differs" in p for p in PR.problems(reg))
    assert PR.sync("imo_nzf", reg) == copy
    assert PR.problems(reg) == []
    with pytest.raises(ValueError):
        PR.propose("imo_nzf", "2027-07-mepc86", "", reg)
    with pytest.raises(ValueError):
        PR.propose("imo_nzf", "../../evil", "", reg)


def test_page_text_and_changes():
    html = ("<html><head><title>x</title><script>var a='The Net-Zero Framework is adopted today';</script></head>"
            "<body><p>The MEPC agreed to adjourn the session for one year.</p><div>12.10.2026</div>"
            "<p>Short</p><li>Entry into force is expected no earlier than 2029.</li></body></html>")
    lines = WS.text_lines(html)
    assert lines == ["The MEPC agreed to adjourn the session for one year.",
                     "Entry into force is expected no earlier than 2029."]
    pages = [("IMO page", "https://example.org/imo")]
    state, issues = WS.check({}, pages, get=lambda _u: html, today="2026-12-06")
    assert issues == [] and state["https://example.org/imo"]["hash"]           # first run: baseline only
    changed = html.replace("Short", "The Committee adopted the framework with a single tier @team")
    state, issues = WS.check(state, pages, get=lambda _u: changed, today="2026-12-13")
    assert len(issues) == 1 and issues[0][0] == "Source changed: IMO page"
    body = issues[0][1]
    assert "single tier" in body and "@​team" in body and "adjourn" not in body
    state, issues = WS.check(state, pages, get=lambda _u: changed, today="2026-12-20")
    assert issues == []                                                         # no change, no issue


def test_unreachable_source_is_reported_once_after_three_failures():
    pages = [("EU page", "https://example.org/eu")]

    def boom(_u):
        raise OSError("down")

    state = {}
    seen = []
    for _ in range(4):
        state, issues = WS.check(state, pages, get=boom, today="2026-12-06")
        seen.append(len(issues))
    assert seen == [0, 0, 1, 0]


def test_watched_sources_are_https_and_from_the_rules():
    srcs = WS.sources()
    assert srcs and all(u.startswith("https://") for _t, u in srcs)
    assert any("imo.org" in u for _t, u in srcs) and len({u for _t, u in srcs}) == len(srcs)
