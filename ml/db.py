"""Escalations in SQLite. Path from SHIFTWATCH_DB (read on every call)."""
import os, sqlite3
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
NEXT = {"open": "acknowledged", "acknowledged": "closed"}

def _path():
    return os.environ.get("SHIFTWATCH_DB", os.path.join(os.path.dirname(__file__), "shiftwatch.db"))

def _conn():
    c = sqlite3.connect(_path())
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS escalations(
        id INTEGER PRIMARY KEY AUTOINCREMENT, line_id TEXT NOT NULL, action_id TEXT NOT NULL,
        owner TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open', created_at TEXT NOT NULL)""")
    return c

def create(line_id, action_id, owner):
    now = datetime.now(IST).replace(microsecond=0).isoformat()
    with _conn() as c:
        cur = c.execute("INSERT INTO escalations(line_id,action_id,owner,status,created_at) VALUES(?,?,?,?,?)",
                        (line_id, action_id, owner, "open", now))
        return get(cur.lastrowid, c)

def get(esc_id, c=None):
    c = c or _conn()
    row = c.execute("SELECT * FROM escalations WHERE id=?", (esc_id,)).fetchone()
    return dict(row) if row else None

def list_all():
    with _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM escalations ORDER BY id DESC")]

def set_status(esc_id, status):
    """Returns (escalation|None, error|None). Only forward: open -> acknowledged -> closed."""
    with _conn() as c:
        cur = get(esc_id, c)
        if not cur:
            return None, "not_found"
        if NEXT.get(cur["status"]) != status:
            return cur, "bad_transition"
        c.execute("UPDATE escalations SET status=? WHERE id=?", (status, esc_id))
        return get(esc_id, c), None
