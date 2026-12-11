import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from collections.abc import Mapping

from .config import DATABASE_PATH, TURSO_AUTH_TOKEN, TURSO_DATABASE_URL


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def storage_mode() -> str:
    """Expose the configured persistence backend without revealing credentials."""
    return "turso_libsql" if TURSO_DATABASE_URL and TURSO_AUTH_TOKEN else "local_sqlite"


class DatabaseCursor:
    """Normalize SQLite/libSQL result rows to the mapping interface used by the app."""
    def __init__(self, cursor):
        self.cursor = cursor

    def _convert(self, row):
        if row is None:
            return None
        if isinstance(row, Mapping):
            return dict(row)
        columns = [item[0] for item in (self.cursor.description or [])]
        return dict(zip(columns, row))

    def fetchone(self):
        return self._convert(self.cursor.fetchone())

    def fetchall(self):
        return [self._convert(row) for row in self.cursor.fetchall()]


class DatabaseConnection:
    """Small compatibility wrapper for local SQLite and hosted Turso/libSQL."""
    def __init__(self, raw):
        self.raw = raw

    def execute(self, query, params=()):
        return DatabaseCursor(self.raw.execute(query, params))

    def commit(self):
        return self.raw.commit()

    def __enter__(self):
        self.raw.__enter__()
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            return self.raw.__exit__(exc_type, exc, tb)
        finally:
            self.raw.close()


def connect():
    if bool(TURSO_DATABASE_URL) != bool(TURSO_AUTH_TOKEN):
        raise RuntimeError("Both TURSO_DATABASE_URL and TURSO_AUTH_TOKEN must be configured.")

    if TURSO_DATABASE_URL:
        import libsql
        # Do not issue SQLite connection PRAGMAs over Turso's remote Hrana
        # protocol. In particular, PRAGMA foreign_keys is connection-local and
        # may be rejected by remote gateways as a write operation.
        raw = libsql.connect(
            database=TURSO_DATABASE_URL,
            auth_token=TURSO_AUTH_TOKEN,
        )
        return DatabaseConnection(raw)

    # Local SQLite remains available for development and automated tests.
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    raw = sqlite3.connect(DATABASE_PATH, timeout=15)
    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys = ON")
    raw.execute("PRAGMA busy_timeout = 15000")
    return DatabaseConnection(raw)


def _columns(conn: DatabaseConnection, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def init_db():
    statements = [
        """CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            original_message TEXT NOT NULL,
            analysis_json TEXT NOT NULL,
            owner_token_hash TEXT,
            share_token_hash TEXT,
            owner_id TEXT,
            status TEXT NOT NULL DEFAULT 'analysed',
            created_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS questions (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            prompt TEXT NOT NULL,
            rationale TEXT NOT NULL,
            options_json TEXT NOT NULL,
            impact TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1,
            branch_phrase TEXT,
            branch_label TEXT
        )""",
        """CREATE TABLE IF NOT EXISTS answers (
            id TEXT PRIMARY KEY,
            question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
            answer TEXT NOT NULL,
            client_name TEXT NOT NULL DEFAULT 'Client',
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS decisions (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
            answer_id TEXT NOT NULL REFERENCES answers(id) ON DELETE CASCADE,
            approved_answer TEXT NOT NULL,
            approved_at TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 1,
            UNIQUE(question_id)
        )""",
        """CREATE TABLE IF NOT EXISTS decision_history (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
            answer_id TEXT REFERENCES answers(id) ON DELETE SET NULL,
            client_name TEXT NOT NULL,
            reviewed_by TEXT NOT NULL DEFAULT 'Freelancer',
            submitted_answer TEXT NOT NULL,
            approved_answer TEXT,
            status TEXT NOT NULL,
            version INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            reviewed_at TEXT NOT NULL
        )""",
    ]

    with connect() as conn:
        for statement in statements:
            conn.execute(statement)

        project_columns = _columns(conn, "projects")
        if "owner_token_hash" not in project_columns:
            conn.execute("ALTER TABLE projects ADD COLUMN owner_token_hash TEXT")
        if "share_token_hash" not in project_columns:
            conn.execute("ALTER TABLE projects ADD COLUMN share_token_hash TEXT")
        if "owner_id" not in project_columns:
            conn.execute("ALTER TABLE projects ADD COLUMN owner_id TEXT")

        question_columns = _columns(conn, "questions")
        if "active" not in question_columns:
            conn.execute("ALTER TABLE questions ADD COLUMN active INTEGER NOT NULL DEFAULT 1")
        if "branch_phrase" not in question_columns:
            conn.execute("ALTER TABLE questions ADD COLUMN branch_phrase TEXT")
        if "branch_label" not in question_columns:
            conn.execute("ALTER TABLE questions ADD COLUMN branch_label TEXT")

        decision_columns = _columns(conn, "decisions")
        if "version" not in decision_columns:
            conn.execute("ALTER TABLE decisions ADD COLUMN version INTEGER NOT NULL DEFAULT 1")

        history_columns = _columns(conn, "decision_history")
        if "reviewed_by" not in history_columns:
            conn.execute("ALTER TABLE decision_history ADD COLUMN reviewed_by TEXT NOT NULL DEFAULT 'Freelancer'")

        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_projects_owner_created "
            "ON projects(owner_id, created_at)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_questions_project_active "
            "ON questions(project_id, active, sort_order)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_answers_question_status "
            "ON answers(question_id, status)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_history_question_version "
            "ON decision_history(question_id, version)"
        )
        conn.commit()


def json_load(value, fallback=None):
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return fallback if fallback is not None else {}
