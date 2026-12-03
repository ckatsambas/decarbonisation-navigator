"""Local accounts (decision 0015): pure Python, no Qt, nothing leaves the computer.

- Passwords and recovery codes are stored only as scrypt hashes (n = 2^17, r = 8, p = 1, 16-byte salt;
  accounts made with the older n = 2^14 are re-hashed at their next sign-in, decision 0025).
- A recovery code, shown once at sign-up, is the only way to reset a forgotten password.
- After five wrong passwords an account is locked for 30 seconds (then 60, 120, …).
- "Keep me signed in" stores the user's id with an expiry date (30 days) in the same file.
- Each account has its own projects folder and preferences (language, theme, animations, tour seen).
- A guest works in a separate folder that is emptied when a new guest session starts.
- The first account created takes over projects made before accounts existed.

File: <data folder>/accounts.json, written atomically.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import shutil
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from .projects import default_dir, now
from .safety import ID, clean_text

TERMS_VERSION = "1.0"
SCRYPT = {"n": 2 ** 17, "r": 8, "p": 1, "dklen": 32, "maxmem": 256 * 1024 * 1024}     # OWASP 2024
LEGACY_N = 2 ** 14
MAX_PASSWORD = 1024                       # a longer secret is refused, so hashing cannot be used to stall the app
USERNAME = re.compile(r"^[a-z0-9][a-z0-9._-]{2,31}$")
MIN_PASSWORD = 8
LOCK_AFTER = 5
LOCK_SECONDS = 30
SESSION_DAYS = 30
GUEST = "guest"


class AccountError(ValueError):
    """A problem the user can fix; `code` is a translation key suffix (e.g. 'auth.err.password')."""

    def __init__(self, code: str, **fmt):
        super().__init__(code)
        self.code, self.fmt = code, fmt


def _hash(secret: str, salt: bytes, n: int | None = None) -> str:
    return hashlib.scrypt(secret[:MAX_PASSWORD].encode("utf-8"), salt=salt, **{**SCRYPT, "n": n or SCRYPT["n"]}).hex()


def _new_hash(secret: str) -> tuple[str, str]:
    salt = secrets.token_bytes(16)
    return salt.hex(), _hash(secret, salt)


def _check(secret: str, salt_hex: str, digest: str, n: int | None = None) -> bool:
    try:
        salt = bytes.fromhex(salt_hex)
    except (TypeError, ValueError):
        salt = b"\0" * 16                                 # a damaged record still costs a full hash, then fails
    return hmac.compare_digest(_hash(secret, salt, n), digest or "")


_DUMMY = (secrets.token_bytes(16).hex(), "")              # unknown user names take as long as wrong passwords


def recovery_code() -> str:
    """12 characters in three groups, without look-alike letters (e.g. 7KQM-2XRW-9DPA)."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    raw = "".join(secrets.choice(alphabet) for _ in range(12))
    return "-".join(raw[i:i + 4] for i in (0, 4, 8))


def password_strength(pw: str) -> int:
    """0–4: length and variety (for the meter; the only hard rule is the minimum length)."""
    if len(pw) < MIN_PASSWORD:
        return 0
    kinds = sum(bool(re.search(p, pw)) for p in (r"[a-zα-ω]", r"[A-ZΑ-Ω]", r"\d", r"[^\w\s]"))
    score = 1 + (len(pw) >= 12) + (kinds >= 3) + (kinds == 4 and len(pw) >= 14)
    return min(score, 4)


@dataclass
class Account:
    id: str
    username: str
    display_name: str
    salt: str = ""
    hash: str = ""
    recovery_salt: str = ""
    recovery_hash: str = ""
    created: str = field(default_factory=now)
    last_login: str = ""
    terms_version: str = ""
    terms_accepted: str = ""
    prefs: dict = field(default_factory=dict)       # language, theme, animations, tour_done
    failed: int = 0
    locked_until: str = ""
    lock_level: int = 0
    kdf_n: int = LEGACY_N                           # scrypt cost of the password hash
    recovery_n: int = LEGACY_N                      # scrypt cost of the recovery-code hash

    @property
    def is_guest(self) -> bool:
        return self.id == GUEST

    @property
    def needs_terms(self) -> bool:
        return self.terms_version != TERMS_VERSION

    def public(self) -> dict:
        return {"id": self.id, "username": self.username, "display_name": self.display_name}


class AccountStore:
    def __init__(self, folder: Path | None = None):
        self.folder = Path(folder) if folder else default_dir().parent
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / "accounts.json"
        self.data = self._read()

    # ------------------------------------------------------------------ file
    def _read(self) -> dict:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        d.setdefault("format", 1)
        d.setdefault("accounts", [])
        d.setdefault("session", None)
        d.setdefault("setup_done", False)
        d.setdefault("guest", {})
        if not isinstance(d.get("accounts"), list):
            d["accounts"] = []
        return d

    def _write(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            tmp.chmod(0o600)                              # only this user may read the hashes (POSIX)
        except OSError:
            pass
        tmp.replace(self.path)

    def _accounts(self) -> list[Account]:
        """Records that are not well formed are skipped, never trusted (an edited file must not crash
        the app, and an id must never become a path)."""
        known = set(Account.__dataclass_fields__)
        out = []
        for a in self.data["accounts"]:
            if not isinstance(a, dict) or not isinstance(a.get("id"), str) or not ID.match(a["id"]) \
                    or not isinstance(a.get("username"), str) or not USERNAME.match(a["username"]):
                continue
            try:
                acc = Account(**{k: v for k, v in a.items() if k in known})
            except TypeError:
                continue
            acc.display_name = clean_text(acc.display_name, 60)
            acc.prefs = acc.prefs if isinstance(acc.prefs, dict) else {}
            out.append(acc)
        return out

    def _save(self, acc: Account) -> None:
        rows = [a for a in self.data["accounts"] if a["id"] != acc.id]
        rows.append(asdict(acc))
        self.data["accounts"] = rows
        self._write()

    # ------------------------------------------------------------------ queries
    @property
    def setup_done(self) -> bool:
        return bool(self.data.get("setup_done"))

    def mark_setup_done(self) -> None:
        self.data["setup_done"] = True
        self._write()

    def accounts(self) -> list[Account]:
        return sorted(self._accounts(), key=lambda a: a.last_login or a.created, reverse=True)

    def find(self, username: str) -> Account | None:
        u = username.strip().lower()
        return next((a for a in self._accounts() if a.username == u), None)

    def get(self, account_id: str) -> Account | None:
        if account_id == GUEST:
            return self.guest()
        return next((a for a in self._accounts() if a.id == account_id), None)

    def projects_dir(self, acc: Account) -> Path:
        if not acc.is_guest and not ID.match(acc.id):
            raise ValueError("invalid account id")
        d = self.folder / ("guest" if acc.is_guest else f"users/{acc.id}") / "projects"
        d.mkdir(parents=True, exist_ok=True, mode=0o700)
        return d

    # ------------------------------------------------------------------ sign up / in
    def create(self, username: str, password: str, confirm: str, display_name: str = "",
               accept_terms: bool = False) -> tuple[Account, str]:
        """New account; returns it with its recovery code (shown to the user once)."""
        u = username.strip().lower()
        if not USERNAME.match(u):
            raise AccountError("auth.err.username")
        if self.find(u) is not None:
            raise AccountError("auth.err.taken")
        if len(password) < MIN_PASSWORD:
            raise AccountError("auth.err.short", n=MIN_PASSWORD)
        if len(password) > MAX_PASSWORD:
            raise AccountError("auth.err.long", n=MAX_PASSWORD)
        if password != confirm:
            raise AccountError("auth.err.mismatch")
        if not accept_terms:
            raise AccountError("auth.err.terms")
        first = not self._accounts()
        salt, digest = _new_hash(password)
        code = recovery_code()
        rsalt, rdigest = _new_hash(code)
        acc = Account(uuid.uuid4().hex[:12], u, clean_text(display_name, 60) or u, salt, digest, rsalt, rdigest,
                      terms_version=TERMS_VERSION, terms_accepted=now(), last_login=now(), kdf_n=SCRYPT["n"],
                      recovery_n=SCRYPT["n"])
        self._save(acc)
        if first:
            self._adopt_legacy(acc)
        return acc, code

    def login(self, username: str, password: str, at: datetime | None = None) -> Account:
        at = at or datetime.now().astimezone()
        acc = self.find(username)
        if acc is None:
            _check(password, *_DUMMY)                     # same cost as a known name: no guessing names by time
            raise AccountError("auth.err.unknown")
        if acc.locked_until and datetime.fromisoformat(acc.locked_until) > at:
            left = int((datetime.fromisoformat(acc.locked_until) - at).total_seconds()) + 1
            raise AccountError("auth.err.locked", s=left)
        if not _check(password, acc.salt, acc.hash, acc.kdf_n):
            acc.failed += 1
            if acc.failed >= LOCK_AFTER:
                seconds = LOCK_SECONDS * 2 ** acc.lock_level
                acc.locked_until = (at + timedelta(seconds=seconds)).isoformat(timespec="seconds")
                acc.lock_level += 1
                acc.failed = 0
                self._save(acc)
                raise AccountError("auth.err.locked", s=seconds)
            self._save(acc)
            raise AccountError("auth.err.password", left=LOCK_AFTER - acc.failed)
        acc.failed, acc.lock_level, acc.locked_until = 0, 0, ""
        acc.last_login = now()
        if acc.kdf_n != SCRYPT["n"]:                     # upgrade the password hash to today's cost
            acc.salt, acc.hash = _new_hash(password)
            acc.kdf_n = SCRYPT["n"]                       # the recovery code keeps its own cost (recovery_n)
        self._save(acc)
        return acc

    def accept_terms(self, acc: Account) -> Account:
        acc.terms_version, acc.terms_accepted = TERMS_VERSION, now()
        if acc.is_guest:
            self.data["guest"]["terms_version"] = TERMS_VERSION
            self._write()
        else:
            self._save(acc)
        return acc

    def reset_password(self, username: str, code: str, password: str, confirm: str) -> tuple[Account, str]:
        """With the recovery code; a new recovery code replaces the used one."""
        acc = self.find(username)
        if acc is None:
            raise AccountError("auth.err.unknown")
        if not _check(code.strip().upper(), acc.recovery_salt, acc.recovery_hash, acc.recovery_n):
            raise AccountError("auth.err.code")
        if len(password) < MIN_PASSWORD:
            raise AccountError("auth.err.short", n=MIN_PASSWORD)
        if len(password) > MAX_PASSWORD:
            raise AccountError("auth.err.long", n=MAX_PASSWORD)
        if password != confirm:
            raise AccountError("auth.err.mismatch")
        acc.salt, acc.hash = _new_hash(password)
        new_code = recovery_code()
        acc.recovery_salt, acc.recovery_hash = _new_hash(new_code)
        acc.kdf_n = acc.recovery_n = SCRYPT["n"]
        acc.failed, acc.lock_level, acc.locked_until = 0, 0, ""
        self._save(acc)
        return acc, new_code

    def change_password(self, acc: Account, old: str, password: str, confirm: str) -> None:
        if not _check(old, acc.salt, acc.hash, acc.kdf_n):
            raise AccountError("auth.err.password", left=LOCK_AFTER)
        if len(password) < MIN_PASSWORD:
            raise AccountError("auth.err.short", n=MIN_PASSWORD)
        if len(password) > MAX_PASSWORD:
            raise AccountError("auth.err.long", n=MAX_PASSWORD)
        if password != confirm:
            raise AccountError("auth.err.mismatch")
        acc.salt, acc.hash = _new_hash(password)
        acc.kdf_n = SCRYPT["n"]
        self._save(acc)

    def delete(self, acc: Account, password: str) -> None:
        if not ID.match(acc.id):
            raise ValueError("invalid account id")
        if not _check(password, acc.salt, acc.hash, acc.kdf_n):
            raise AccountError("auth.err.password", left=LOCK_AFTER)
        self.data["accounts"] = [a for a in self.data["accounts"] if a["id"] != acc.id]
        if (self.data.get("session") or {}).get("user") == acc.id:
            self.data["session"] = None
        self._write()
        shutil.rmtree(self.folder / f"users/{acc.id}", ignore_errors=True)

    # ------------------------------------------------------------------ guest
    def guest(self) -> Account:
        g = self.data.get("guest", {})
        return Account(GUEST, GUEST, "", terms_version=g.get("terms_version", ""), prefs=dict(g.get("prefs", {})))

    def start_guest(self, accept_terms: bool) -> Account:
        if not accept_terms:
            raise AccountError("auth.err.terms")
        shutil.rmtree(self.folder / "guest", ignore_errors=True)       # every guest session starts empty
        self.data["guest"] = {**self.data.get("guest", {}), "terms_version": TERMS_VERSION}
        self._write()
        return self.guest()

    # ------------------------------------------------------------------ preferences and session
    def set_prefs(self, acc: Account, **prefs) -> Account:
        acc.prefs.update(prefs)
        if acc.is_guest:
            self.data["guest"]["prefs"] = acc.prefs
            self._write()
        else:
            self._save(acc)
        return acc

    def remember(self, acc: Account | None, at: datetime | None = None) -> None:
        if acc is None or acc.is_guest:
            self.data["session"] = None
        else:
            at = at or datetime.now().astimezone()
            self.data["session"] = {"user": acc.id, "until": (at + timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds")}
        self._write()

    def remembered(self, at: datetime | None = None) -> Account | None:
        s = self.data.get("session")
        if not s:
            return None
        at = at or datetime.now().astimezone()
        try:
            until = datetime.fromisoformat(str(s.get("until")))
        except (AttributeError, ValueError):
            until = at - timedelta(seconds=1)              # a damaged session simply ends
        if until.tzinfo is None or until < at or until > at + timedelta(days=SESSION_DAYS + 1):
            self.data["session"] = None
            self._write()
            return None
        return self.get(s["user"])

    # ------------------------------------------------------------------ before accounts existed
    def _adopt_legacy(self, acc: Account) -> int:
        """Move projects saved before accounts existed into the first account's folder."""
        legacy = self.folder / "projects"
        if not legacy.is_dir() or legacy.resolve() == self.projects_dir(acc).resolve():
            return 0
        n = 0
        for f in legacy.glob("*.dnproj"):
            target = self.projects_dir(acc) / f.name
            if not target.exists():
                shutil.move(str(f), str(target))
                n += 1
        return n
