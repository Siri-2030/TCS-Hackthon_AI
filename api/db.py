import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
_SCHEMA = """CREATE TABLE IF NOT EXISTS escalations (
  id INTEGER PRIMARY KEY AUTOINCREMENT, line_id TEXT NOT NULL, action_id TEXT NOT NULL,
  owner TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open', created_at TEXT NOT NULL)"""


def _conn():
    path = os.environ.get("ESCALATION_DB") or str(Path(__file__).with_name("risk.db"))
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _conn() as c:
        c.execute(_SCHEMA)


def list_all():
    with _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM escalations ORDER BY id DESC")]


def get(esc_id):
    with _conn() as c:
        r = c.execute("SELECT * FROM escalations WHERE id=?", (esc_id,)).fetchone()
    return dict(r) if r else None


def create(line_id, action_id, owner):
    """Returns (row, created). A repeat of a still-active escalation returns the existing row."""
    with _conn() as c:
        dup = c.execute("SELECT id FROM escalations WHERE line_id=? AND action_id=? AND status!='closed'",
                        (line_id, action_id)).fetchone()
        if dup:
            return get(dup["id"]), False
        now = datetime.now(IST).isoformat(timespec="seconds")
        cur = c.execute("INSERT INTO escalations(line_id,action_id,owner,status,created_at) VALUES(?,?,?,'open',?)",
                        (line_id, action_id, owner, now))
        new_id = cur.lastrowid
    return get(new_id), True


def set_status(esc_id, status):
    with _conn() as c:
        c.execute("UPDATE escalations SET status=? WHERE id=?", (status, esc_id))
    return get(esc_id)
