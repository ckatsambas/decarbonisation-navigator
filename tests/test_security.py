"""Attacks the app must withstand (decision 0025): hostile project files, workbooks, account files,
links and report contents."""
from __future__ import annotations

import json
import zipfile

import pytest

from navigator.data import accounts as A
from navigator.data import safety as S
from navigator.data.projects import Project, ProjectStore


# ---------------------------------------------------------------- project files
def write(tmp_path, name, obj, raw: str | None = None):
    p = tmp_path / name
    p.write_text(raw if raw is not None else json.dumps(obj), encoding="utf-8")
    return p


def test_project_id_can_never_become_a_path(tmp_path):
    store = ProjectStore(tmp_path / "projects")
    evil = write(tmp_path, "evil.dnproj", {"id": "../../outside", "name": "x"})
    p = store.import_file(evil)
    assert S.ID.match(p.id)                                   # a fresh id, not the hostile one
    assert not (tmp_path / "outside.dnproj").exists()
    assert list((tmp_path / "projects").glob("*.dnproj")) == [store.path(p.id)]
    with pytest.raises(ValueError):
        store.path("../x")


def test_oversized_nan_and_deep_project_files_are_refused(tmp_path):
    store = ProjectStore(tmp_path / "projects")
    big = write(tmp_path, "big.dnproj", None, raw='{"name": "' + "a" * (S.MAX_PROJECT_BYTES + 10) + '"}')
    nan = write(tmp_path, "nan.dnproj", None, raw='{"name": "x", "inputs": {"price": NaN}}')
    deep = write(tmp_path, "deep.dnproj", None, raw='{"inputs": ' + "[" * 5000 + "]" * 5000 + "}")
    notdict = write(tmp_path, "list.dnproj", [1, 2, 3])
    for f in (big, nan, deep, notdict):
        with pytest.raises(ValueError):
            store.import_file(f)
    assert not list((tmp_path / "projects").glob("*.dnproj"))


def test_project_fields_are_checked_and_cleaned():
    p = Project.from_dict({"id": "abc", "name": '<a href="file:///etc">click</a>\u202e', "step": "9; rm -rf",
                           "reached": 99, "view": "javascript:", "ship": {"imo": 9577604, "name": "<img src=x>"},
                           "inputs": [1], "summary": "x"})
    assert "<" not in p.name and ">" not in p.name and "\u202e" not in p.name
    assert p.step == 0 and p.reached == 5 and p.view == "eu"
    assert "<" not in p.ship["name"] and p.inputs == {} and p.summary == {}


def test_a_damaged_project_in_the_folder_does_not_hide_the_others(tmp_path):
    store = ProjectStore(tmp_path)
    good = Project(name="good")
    store.save(good)
    (tmp_path / "0123456789ab.dnproj").write_text("{not json", encoding="utf-8")
    (tmp_path / "ffffffffffff.dnproj").write_text(json.dumps({"id": "aaaaaaaaaaaa"}), encoding="utf-8")
    assert [p.name for p in store.list()] == ["good"]            # wrong id inside a file: skipped


# ---------------------------------------------------------------- workbooks
def test_workbook_checks_refuse_bombs_and_fakes(tmp_path):
    fake = tmp_path / "fake.xlsx"
    fake.write_bytes(b"not a zip at all")
    with pytest.raises(S.UnsafeInput):
        S.check_workbook(fake)
    bomb = tmp_path / "bomb.xlsx"
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/sheet.xml", b"\0" * (60 * 1024 * 1024))    # inflates about a thousand times
    with pytest.raises(S.UnsafeInput, match="inflate"):
        S.check_workbook(bomb)
    slip = tmp_path / "slip.xlsx"
    with zipfile.ZipFile(slip, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("../../evil.txt", "x")
    with pytest.raises(S.UnsafeInput, match="unsafe"):
        S.check_workbook(slip)


# ---------------------------------------------------------------- accounts
def test_hostile_account_records_are_ignored_and_never_delete_outside(tmp_path):
    victim = tmp_path / "victim"
    victim.mkdir()
    (tmp_path / "accounts.json").write_text(json.dumps({"accounts": [
        {"id": "../victim", "username": "mallory", "salt": "", "hash": ""},
        {"id": "bbbbbbbbbbbb", "username": "x", "unknown_field": 1},
        "not a record"], "session": {"user": "../victim", "until": "garbage"}}), encoding="utf-8")
    store = A.AccountStore(tmp_path)
    assert store.accounts() == []                                  # nothing hostile is trusted
    assert store.remembered() is None
    assert victim.exists()


def test_unknown_user_costs_a_full_hash_and_long_passwords_are_refused(tmp_path, monkeypatch):
    calls = []
    real = A._hash
    monkeypatch.setattr(A, "_hash", lambda *a, **k: calls.append(1) or real(*a, **k))
    store = A.AccountStore(tmp_path)
    with pytest.raises(A.AccountError):
        store.login("nobody", "whatever")
    assert calls                                                   # same work as a wrong password
    with pytest.raises(A.AccountError, match="auth.err.long"):
        store.create("alice", "x" * 2000, "x" * 2000, accept_terms=True)


def test_old_password_hashes_are_upgraded_and_recovery_still_works(tmp_path, monkeypatch):
    store = A.AccountStore(tmp_path)
    monkeypatch.setitem(A.SCRYPT, "n", A.LEGACY_N)                 # an account made by an older version
    acc, code = store.create("alice", "correct horse", "correct horse", accept_terms=True)
    monkeypatch.setitem(A.SCRYPT, "n", 2 ** 15)                    # today's cost (smaller here, for speed)
    acc.kdf_n = acc.recovery_n = A.LEGACY_N
    store._save(acc)
    logged = store.login("alice", "correct horse")
    assert logged.kdf_n == 2 ** 15 and logged.recovery_n == A.LEGACY_N
    assert store.login("alice", "correct horse").id == acc.id      # the new hash works
    store.reset_password("alice", code, "battery staple", "battery staple")
    assert store.login("alice", "battery staple").id == acc.id


# ---------------------------------------------------------------- what the app shows and writes
def test_clean_text_removes_markup_and_direction_tricks():
    s = S.clean_text("<b>bold</b>\u202egnp.exe\x07 " + "x" * 500)
    assert "<" not in s and ">" not in s and "\u202e" not in s and "\x07" not in s and len(s) == 200


def test_names_never_become_excel_formulas():
    from openpyxl import Workbook

    from navigator.report.xlsx import safe_cell
    ws = Workbook().active
    cell = safe_cell(ws, 1, 1, '=HYPERLINK("http://evil","click")')
    assert cell.data_type == "s"
    assert safe_cell(ws, 2, 1, 42.0).data_type == "n"


def test_links_open_only_with_allowed_schemes(qapp):
    from navigator.ui.widgets import open_link
    for url in ("file:///etc/passwd", "javascript:alert(1)", "smb://host/share", "ms-settings:", "not a url"):
        assert open_link(url) is False
    assert open_link("https://example.org", schemes=()) is False


def test_report_text_never_starts_maths():
    import matplotlib

    from navigator.report import pdf  # noqa: F401 - sets the option
    assert matplotlib.rcParams["text.parse_math"] is False
