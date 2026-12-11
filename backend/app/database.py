import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .config import DATABASE_PATH, DATABASE_URL

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

class ConnectionAdapter:
    """Small DB adapter so the app can use SQLite locally and PostgreSQL in deployment."""
    def __init__(self, raw, postgres: bool):
        self.raw = raw
        self.postgres = postgres

    def execute(self, query, params=()):
        if self.postgres:
            query = query.replace("?", "%s")
        return self.raw.execute(query, params)

    def commit(self):
        return self.raw.commit()

    def close(self):
        return self.raw.close()

    def __enter__(self):
        self.raw.__enter__()
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            return self.raw.__exit__(exc_type, exc, tb)
        finally:
            self.raw.close()

def connect():
    if DATABASE_URL:
        import psycopg
        from psycopg.rows import dict_row
        raw = psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10)
        return ConnectionAdapter(raw, postgres=True)

    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    raw = sqlite3.connect(DATABASE_PATH)
    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys = ON")
    return ConnectionAdapter(raw, postgres=False)

def init_db():
    statements = [
        """CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, original_message TEXT NOT NULL,
            analysis_json TEXT NOT NULL, owner_token_hash TEXT NOT NULL, share_token_hash TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'analysed', created_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS questions (
            id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            prompt TEXT NOT NULL, rationale TEXT NOT NULL, options_json TEXT NOT NULL,
            impact TEXT NOT NULL, sort_order INTEGER NOT NULL DEFAULT 0
        )""",
        """CREATE TABLE IF NOT EXISTS answers (
            id TEXT PRIMARY KEY, question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
            answer TEXT NOT NULL, client_name TEXT NOT NULL DEFAULT 'Client',
            status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS decisions (
            id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
            answer_id TEXT NOT NULL REFERENCES answers(id) ON DELETE CASCADE,
            approved_answer TEXT NOT NULL, approved_at TEXT NOT NULL, UNIQUE(question_id)
        )""",
    ]
    with connect() as conn:
        for statement in statements:
            conn.execute(statement)
        # Backward-compatible migration for databases created before owner tokens.
        if conn.postgres:
            columns = conn.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_name='projects'"
            ).fetchall()
            names = {row["column_name"] for row in columns}
        else:
            columns = conn.execute("PRAGMA table_info(projects)").fetchall()
            names = {row["name"] for row in columns}
        if "owner_token_hash" not in names:
            conn.execute("ALTER TABLE projects ADD COLUMN owner_token_hash TEXT")
        if "share_token_hash" not in names:
            conn.execute("ALTER TABLE projects ADD COLUMN share_token_hash TEXT")
        conn.commit()

def row_dict(row):
    return dict(row) if row else None

def json_load(value, fallback=None):
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return fallback if fallback is not None else {}
