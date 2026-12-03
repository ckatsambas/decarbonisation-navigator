"""Defences for everything the app reads from outside (decision 0025). Pure Python, no Qt.

Files a user opens can come from anyone: a project shared by e-mail, an EU MRV workbook from a mirror,
a settings file someone edited. Every such input passes through here before the app trusts it:

- `read_json` caps the size, refuses NaN and Infinity, and turns a too-deep document into a ValueError.
- `plain_json` keeps only JSON values within limits of depth, length and count, with finite numbers.
- `clean_text` makes a string safe to show: no control characters, no angle brackets (so Qt never
  renders it as rich text with links or images), and a sensible length.
- `safe_id` accepts only the ids the app itself makes, so an id can never become a path.
- `check_workbook` refuses files that are not a plain xlsx or that would inflate past a limit.
"""
from __future__ import annotations

import json
import math
import re
import zipfile
from pathlib import Path

MAX_PROJECT_BYTES = 8 * 1024 * 1024        # a project with every option filled in is well under 1 MB
MAX_DEPTH = 24
MAX_STRING = 20_000
MAX_ITEMS = 200_000
MAX_WORKBOOK_BYTES = 300 * 1024 * 1024     # EMSA's largest yearly file is about 40 MB
MAX_INFLATED_BYTES = 2 * 1024 * 1024 * 1024
MAX_RATIO = 250                            # a real xlsx compresses about 5 to 20 times
ID = re.compile(r"^[0-9a-f]{12}$")
_CONTROL = re.compile("[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\x7f\\u200b-\\u200f\\u202a-\\u202e\\u2066-\\u2069]")


class UnsafeInput(ValueError):
    """The input was refused; the message says why, in plain words."""


def _no_constants(name: str):
    raise UnsafeInput(f"'{name}' is not a number this app accepts")


def read_json(path: Path, max_bytes: int = MAX_PROJECT_BYTES):
    path = Path(path)
    size = path.stat().st_size
    if size > max_bytes:
        raise UnsafeInput(f"file is {size / 1e6:.1f} MB; the limit is {max_bytes / 1e6:.0f} MB")
    try:
        return json.loads(path.read_text(encoding="utf-8"), parse_constant=_no_constants)
    except RecursionError as e:
        raise UnsafeInput("file is nested too deeply") from e
    except UnicodeDecodeError as e:
        raise UnsafeInput("file is not UTF-8 text") from e


def plain_json(obj, depth: int = 0, budget: list[int] | None = None):
    """A copy that holds only plain JSON values within the limits; raises UnsafeInput otherwise."""
    budget = budget if budget is not None else [MAX_ITEMS]
    budget[0] -= 1
    if budget[0] < 0:
        raise UnsafeInput("file holds too many values")
    if depth > MAX_DEPTH:
        raise UnsafeInput("file is nested too deeply")
    if obj is None or isinstance(obj, bool):
        return obj
    if isinstance(obj, int):
        if abs(obj) > 10 ** 18:
            raise UnsafeInput("a number in the file is out of range")
        return obj
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise UnsafeInput("a number in the file is not finite")
        return obj
    if isinstance(obj, str):
        if len(obj) > MAX_STRING:
            raise UnsafeInput("a text in the file is too long")
        return obj
    if isinstance(obj, list):
        return [plain_json(v, depth + 1, budget) for v in obj]
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if not isinstance(k, str) or len(k) > 200:
                raise UnsafeInput("a key in the file is not valid")
            out[k] = plain_json(v, depth + 1, budget)
        return out
    raise UnsafeInput(f"unexpected value of type {type(obj).__name__}")


def clean_text(s, max_len: int = 200) -> str:
    """Safe to show anywhere in the interface or a report."""
    if s is None:
        return ""
    s = _CONTROL.sub("", str(s)).replace("<", "‹").replace(">", "›")
    s = " ".join(s.split())
    return s[:max_len]


def safe_id(value, make) -> str:
    """The id if it is one the app makes (12 hex characters), else a new one from `make()`."""
    return value if isinstance(value, str) and ID.match(value) else make()


def as_int(value, lo: int, hi: int, default: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return default
    return int(min(max(int(value), lo), hi))


def check_workbook(path: Path) -> None:
    """An xlsx is a zip of XML parts: refuse anything else, and any file that would inflate past the limits
    (a 'zip bomb')."""
    path = Path(path)
    size = path.stat().st_size
    if size > MAX_WORKBOOK_BYTES:
        raise UnsafeInput(f"{path.name} is {size / 1e6:.0f} MB; the limit is {MAX_WORKBOOK_BYTES / 1e6:.0f} MB")
    if not zipfile.is_zipfile(path):
        raise UnsafeInput(f"{path.name} is not an Excel workbook (.xlsx)")
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        if len(infos) > 5000:
            raise UnsafeInput(f"{path.name} has too many parts")
        total = sum(i.file_size for i in infos)
        packed = sum(i.compress_size for i in infos) or 1
        if total > MAX_INFLATED_BYTES or total / packed > MAX_RATIO:
            raise UnsafeInput(f"{path.name} would inflate to {total / 1e6:.0f} MB; refused")
        names = {i.filename for i in infos}
        if "[Content_Types].xml" not in names:
            raise UnsafeInput(f"{path.name} is not an Excel workbook (.xlsx)")
        for i in infos:
            if i.filename.startswith("/") or ".." in Path(i.filename).parts:
                raise UnsafeInput(f"{path.name} contains an unsafe part name")
