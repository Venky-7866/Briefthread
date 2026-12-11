import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import DATABASE_PATH


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect():
    """Open the SQLite database selected in the Round 1 architecture."""
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    return SQLiteConnection(conn)


class SQLiteConnection:
    """Context-managed SQLite connection with deterministic cleanup."""
    def __init__(self, raw: sqlite3.Connection):
        self.raw = raw

    def execute(self, query, params=()):
        return self.raw.execute(query, params)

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


def _columns(conn: SQLiteConnection, table: str) -> set[str]:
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

        # Backward-compatible SQLite migrations for existing Round 2 databases.
        project_columns = _columns(conn, "projects")
        if "owner_token_hash" not in project_columns:
            conn.execute("ALTER TABLE projects ADD COLUMN owner_token_hash TEXT")
        if "share_token_hash" not in project_columns:
            conn.execute("ALTER TABLE projects ADD COLUMN share_token_hash TEXT")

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
