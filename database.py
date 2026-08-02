"""
database.py
-----------
Minimal SQLite-backed complaint store. Kept dependency-free (stdlib
sqlite3) so the prototype runs anywhere without a DB server.
"""

import sqlite3
import datetime
import os

DB_PATH = os.environ.get(
    "GRIEVANCE_DB_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "grievance.db"),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS complaints (
    id TEXT PRIMARY KEY,
    text TEXT NOT NULL,
    language TEXT,
    category TEXT,
    urgency TEXT,
    ward INTEGER,
    location TEXT,
    status TEXT DEFAULT 'Registered',
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    state TEXT,       -- JSON blob of partial complaint being built
    created_at TEXT
);
"""

# Rough SLA in days per category, used to show an expected resolution date
SLA_DAYS = {
    "water": 3, "roads": 10, "garbage": 2, "electricity": 2,
    "drainage": 5, "streetlight": 5, "stray_animals": 7, "other": 7,
}


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


def _next_id(conn):
    row = conn.execute("SELECT COUNT(*) as c FROM complaints").fetchone()
    n = row["c"] + 1
    today = datetime.date.today().strftime("%Y%m%d")
    return f"NMC-{today}-{n:04d}"


def create_complaint(text, language, category, urgency, ward, location):
    conn = get_conn()
    complaint_id = _next_id(conn)
    now = datetime.datetime.now().isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO complaints (id, text, language, category, urgency, ward, "
        "location, status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (complaint_id, text, language, category, urgency, ward, location,
         "Registered", now, now),
    )
    conn.commit()
    conn.close()
    return complaint_id


def get_complaint(complaint_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM complaints WHERE id=?", (complaint_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_status(complaint_id, status):
    conn = get_conn()
    now = datetime.datetime.now().isoformat(timespec="seconds")
    conn.execute("UPDATE complaints SET status=?, updated_at=? WHERE id=?",
                 (status, now, complaint_id))
    conn.commit()
    conn.close()


def all_complaints():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM complaints ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def stats():
    conn = get_conn()
    by_category = conn.execute(
        "SELECT category, COUNT(*) as n FROM complaints GROUP BY category"
    ).fetchall()
    by_ward = conn.execute(
        "SELECT ward, COUNT(*) as n FROM complaints WHERE ward IS NOT NULL GROUP BY ward"
    ).fetchall()
    by_status = conn.execute(
        "SELECT status, COUNT(*) as n FROM complaints GROUP BY status"
    ).fetchall()
    by_urgency = conn.execute(
        "SELECT urgency, COUNT(*) as n FROM complaints GROUP BY urgency"
    ).fetchall()
    total = conn.execute("SELECT COUNT(*) as n FROM complaints").fetchone()["n"]
    conn.close()
    return {
        "total": total,
        "by_category": [dict(r) for r in by_category],
        "by_ward": [dict(r) for r in by_ward],
        "by_status": [dict(r) for r in by_status],
        "by_urgency": [dict(r) for r in by_urgency],
    }
