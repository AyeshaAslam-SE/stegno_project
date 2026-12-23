"""Tamper-evident activity log (SQLite).

An identical event repeated within 3 seconds is logged once (stops a held key from flooding the log).
Each row stores hash = SHA-256(previous row's hash + this row's fields), so
editing or deleting an old row breaks every hash after it. verify_chain()
detects that. It never stores messages or passwords.
"""
import hashlib
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


DUPLICATE_WINDOW = 3  # seconds: an identical event right after the previous one is not logged again


def home() -> Path:
    p = Path(os.environ.get("STEGNO_HOME") or Path.home() / ".stegno")
    p.mkdir(parents=True, exist_ok=True)
    return p


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(home() / "history.db")
    c.execute(
        "CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, "
        "op TEXT, status TEXT, file TEXT, detail TEXT, out_sha256 TEXT, prev_hash TEXT, hash TEXT)"
    )
    return c


def _digest(prev: str, ts: str, op: str, status: str, file: str, detail: str, sha: str) -> str:
    return hashlib.sha256("|".join([prev, ts, op, status, file, detail, sha]).encode()).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def log_event(op: str, status: str, file: str, detail: str = "", out_sha256: str = "") -> None:
    """Append one event. Logging problems must never break the real operation."""
    try:
        c = _conn()
        with c:
            row = c.execute("SELECT hash,ts,op,status,file,detail,out_sha256 FROM events ORDER BY id DESC LIMIT 1").fetchone()
            prev = row[0] if row else "0" * 64
            now = datetime.now(timezone.utc)
            ts = now.strftime("%Y-%m-%d %H:%M:%S")
            name = os.path.basename(file)
            if row and tuple(row[2:]) == (op, status, name, detail, out_sha256):
                last = datetime.strptime(row[1], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                if (now - last).total_seconds() < DUPLICATE_WINDOW:   # same event repeated: log it once
                    c.close()
                    return
            c.execute(
                "INSERT INTO events (ts,op,status,file,detail,out_sha256,prev_hash,hash) VALUES (?,?,?,?,?,?,?,?)",
                (ts, op, status, name, detail, out_sha256, prev,
                 _digest(prev, ts, op, status, name, detail, out_sha256)),
            )
        c.close()
    except Exception:
        pass


def read_events(limit: int = 500) -> list[dict]:
    c = _conn()
    rows = c.execute(
        "SELECT id,ts,op,status,file,detail,out_sha256 FROM events ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    c.close()
    keys = ("id", "ts", "op", "status", "file", "detail", "out_sha256")
    return [dict(zip(keys, r)) for r in rows]


def verify_chain() -> tuple[bool, int, int | None]:
    """Return (ok, number_of_events, id_of_first_bad_row)."""
    c = _conn()
    rows = c.execute(
        "SELECT id,ts,op,status,file,detail,out_sha256,prev_hash,hash FROM events ORDER BY id"
    ).fetchall()
    c.close()
    prev = "0" * 64
    for r in rows:
        id_, ts, op, status, file, detail, sha, prev_hash, h = r
        if prev_hash != prev or _digest(prev, ts, op, status, file, detail, sha) != h:
            return False, len(rows), id_
        prev = h
    return True, len(rows), None


def clear() -> None:
    c = _conn()
    with c:
        c.execute("DELETE FROM events")
    c.close()
