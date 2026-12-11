import sqlite3

from backend.app import database


def test_legacy_sqlite_database_migrates_without_losing_project_data(tmp_path, monkeypatch):
    db_path = tmp_path / "legacy-briefthread.db"
    monkeypatch.setattr(database, "DATABASE_PATH", str(db_path))

    # Recreate the pre-token/pre-branch/pre-version SQLite schema.
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE projects (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            original_message TEXT NOT NULL,
            analysis_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'analysed',
            created_at TEXT NOT NULL
        );
        CREATE TABLE questions (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            prompt TEXT NOT NULL,
            rationale TEXT NOT NULL,
            options_json TEXT NOT NULL,
            impact TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE answers (
            id TEXT PRIMARY KEY,
            question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
            answer TEXT NOT NULL,
            client_name TEXT NOT NULL DEFAULT 'Client',
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL
        );
        CREATE TABLE decisions (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
            answer_id TEXT NOT NULL REFERENCES answers(id) ON DELETE CASCADE,
            approved_answer TEXT NOT NULL,
            approved_at TEXT NOT NULL,
            UNIQUE(question_id)
        );
        """
    )
    conn.execute(
        "INSERT INTO projects VALUES (?,?,?,?,?,?)",
        ("p1", "Bakery", "Build a bakery website.", "{}", "analysed", "2026-12-10T00:00:00+00:00"),
    )
    conn.execute(
        "INSERT INTO questions VALUES (?,?,?,?,?,?,?)",
        ("q1", "p1", "Order flow?", "Affects scope.", "[]", "high", 0),
    )
    conn.execute(
        "INSERT INTO answers VALUES (?,?,?,?,?,?)",
        ("a1", "q1", "Manual order request", "Client", "approved", "2026-12-10T00:01:00+00:00"),
    )
    conn.execute(
        "INSERT INTO decisions VALUES (?,?,?,?,?,?)",
        ("d1", "p1", "q1", "a1", "Manual order request", "2026-12-10T00:02:00+00:00"),
    )
    conn.commit()
    conn.close()

    database.init_db()
    database.init_db()  # Migration must be safe to run more than once.

    with database.connect() as migrated:
        project = migrated.execute("SELECT * FROM projects WHERE id='p1'").fetchone()
        question = migrated.execute("SELECT * FROM questions WHERE id='q1'").fetchone()
        decision = migrated.execute("SELECT * FROM decisions WHERE id='d1'").fetchone()
        history_columns = {
            row["name"] for row in migrated.execute("PRAGMA table_info(decision_history)").fetchall()
        }

        assert project["title"] == "Bakery"
        assert project["original_message"] == "Build a bakery website."
        assert "owner_token_hash" in project.keys()
        assert "share_token_hash" in project.keys()

        assert question["prompt"] == "Order flow?"
        assert question["active"] == 1
        assert question["branch_phrase"] is None
        assert question["branch_label"] is None

        assert decision["approved_answer"] == "Manual order request"
        assert decision["version"] == 1
        assert "reviewed_by" in history_columns

def test_turso_connection_does_not_issue_sqlite_pragmas(monkeypatch):
    class FakeRemoteConnection:
        def __init__(self):
            self.executed = []

        def execute(self, query, params=()):
            self.executed.append(query)
            return object()

        def close(self):
            pass

    fake_raw = FakeRemoteConnection()
    fake_libsql = type("FakeLibsql", (), {
        "connect": staticmethod(lambda **kwargs: fake_raw)
    })

    import sys
    monkeypatch.setitem(sys.modules, "libsql", fake_libsql)
    monkeypatch.setattr(database, "TURSO_DATABASE_URL", "libsql://example.turso.io")
    monkeypatch.setattr(database, "TURSO_AUTH_TOKEN", "test-token")

    connection = database.connect()

    assert connection.raw is fake_raw
    assert fake_raw.executed == []
