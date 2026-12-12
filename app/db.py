import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(os.environ.get("DB_PATH", str(Path(__file__).resolve().parent.parent / "inotify.db")))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    domain TEXT NOT NULL,
    keywords TEXT NOT NULL,           -- JSON list
    exclude_terms TEXT NOT NULL,      -- JSON list
    seed_papers TEXT NOT NULL,        -- JSON list of strings (titles or DOIs)
    sources TEXT NOT NULL,            -- JSON list: openalex, crossref, arxiv
    frequency TEXT NOT NULL DEFAULT 'daily',  -- daily | weekly
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    last_run_at TEXT
);

CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    external_id TEXT NOT NULL,        -- DOI or source-native id
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    venue TEXT,
    published_date TEXT,
    url TEXT,
    abstract TEXT,
    keyword_score REAL,
    llm_score REAL,
    reason TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, external_id)
);

CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES items(id),
    relevant INTEGER NOT NULL,        -- 1 or 0
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def row_to_user(row: sqlite3.Row) -> dict:
    d = dict(row)
    for field in ("keywords", "exclude_terms", "seed_papers", "sources"):
        d[field] = json.loads(d[field])
    return d


def upsert_user(email: str, domain: str, keywords: list[str], exclude_terms: list[str],
                 seed_papers: list[str], sources: list[str], frequency: str) -> dict:
    with get_conn() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            conn.execute(
                """UPDATE users SET domain=?, keywords=?, exclude_terms=?, seed_papers=?,
                   sources=?, frequency=? WHERE email=?""",
                (domain, json.dumps(keywords), json.dumps(exclude_terms), json.dumps(seed_papers),
                 json.dumps(sources), frequency, email),
            )
            user_id = existing["id"]
        else:
            cur = conn.execute(
                """INSERT INTO users (email, domain, keywords, exclude_terms, seed_papers, sources, frequency)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (email, domain, json.dumps(keywords), json.dumps(exclude_terms), json.dumps(seed_papers),
                 json.dumps(sources), frequency),
            )
            user_id = cur.lastrowid
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return row_to_user(row)


def get_user_by_email(email: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        return row_to_user(row) if row else None


def get_all_users() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM users").fetchall()
        return [row_to_user(r) for r in rows]


def update_last_run(user_id: int, when_iso: str):
    with get_conn() as conn:
        conn.execute("UPDATE users SET last_run_at = ? WHERE id = ?", (when_iso, user_id))


def existing_external_ids(user_id: int) -> set[str]:
    with get_conn() as conn:
        rows = conn.execute("SELECT external_id FROM items WHERE user_id = ?", (user_id,)).fetchall()
        return {r["external_id"] for r in rows}


def insert_items(user_id: int, items: list[dict]) -> list[int]:
    ids = []
    with get_conn() as conn:
        for it in items:
            try:
                cur = conn.execute(
                    """INSERT INTO items (user_id, external_id, source, title, venue, published_date,
                       url, abstract, keyword_score, llm_score, reason)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (user_id, it["external_id"], it["source"], it["title"], it.get("venue"),
                     it.get("published_date"), it.get("url"), it.get("abstract"),
                     it.get("keyword_score"), it.get("llm_score"), it.get("reason")),
                )
                ids.append(cur.lastrowid)
            except sqlite3.IntegrityError:
                continue  # duplicate external_id for this user, skip
    return ids


def get_items_for_user(user_id: int, limit: int = 50) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM items WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def add_feedback(item_id: int, relevant: bool):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO feedback (item_id, relevant) VALUES (?, ?)",
            (item_id, 1 if relevant else 0),
        )
