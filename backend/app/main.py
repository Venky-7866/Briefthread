import hashlib
import hmac
import json
import secrets
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .config import FRONTEND_DIR
from .database import connect, init_db, now_iso, json_load, storage_mode
from .schemas import (
    ClientAnswerRequest,
    CreateProjectRequest,
    ReviewAnswerRequest,
    UpdateQuestionRequest,
)
from .services.analyzer import analyse_message, manual_fallback_analysis
from .services.brief import compile_brief
from .services.openrouter import AIProviderError
from .services.rules import get_branch_selection

class _RequestBodyTooLarge(Exception):
    pass


class RequestProtectionMiddleware:
    """Add browser security headers and cap mutating API request bodies."""

    MAX_API_BODY_BYTES = 128 * 1024

    SECURITY_HEADERS = (
        (b"x-content-type-options", b"nosniff"),
        (b"x-frame-options", b"DENY"),
        (b"referrer-policy", b"no-referrer"),
        (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
        (
            b"content-security-policy",
            b"default-src 'self'; base-uri 'self'; object-src 'none'; "
            b"frame-ancestors 'none'; form-action 'self'; script-src 'self'; "
            b"style-src 'self' https://fonts.googleapis.com; "
            b"font-src 'self' https://fonts.gstatic.com data:; "
            b"img-src 'self' data:; connect-src 'self'",
        ),
        (b"cross-origin-opener-policy", b"same-origin"),
    )

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        method = scope.get("method", "GET")
        limit_body = path.startswith("/api/") and method in {"POST", "PUT", "PATCH", "DELETE"}

        async def secure_send(message):
            if message["type"] == "http.response.start":
                current_headers = list(message.get("headers", []))
                existing = {name.lower() for name, _ in current_headers}
                current_headers.extend(
                    (name, value)
                    for name, value in self.SECURITY_HEADERS
                    if name not in existing
                )
                if (path.startswith("/share/") or path.startswith("/api/")) and b"cache-control" not in existing:
                    current_headers.append((b"cache-control", b"no-store"))
                message = {**message, "headers": current_headers}
            await send(message)

        async def send_error(status: int, detail: str):
            body = json.dumps({"detail": detail}).encode("utf-8")
            await secure_send({
                "type": "http.response.start",
                "status": status,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            })
            await secure_send({"type": "http.response.body", "body": body})

        if not limit_body:
            await self.app(scope, receive, secure_send)
            return

        headers = {name.lower(): value for name, value in scope.get("headers", [])}
        raw_length = headers.get(b"content-length")
        if raw_length:
            try:
                declared_length = int(raw_length)
            except ValueError:
                await send_error(400, "Invalid Content-Length header.")
                return
            if declared_length > self.MAX_API_BODY_BYTES:
                await send_error(413, "Request body exceeds the 128 KiB API limit.")
                return

        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.MAX_API_BODY_BYTES:
                    raise _RequestBodyTooLarge
            return message

        try:
            await self.app(scope, limited_receive, secure_send)
        except _RequestBodyTooLarge:
            await send_error(413, "Request body exceeds the 128 KiB API limit.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="BriefThread API",
    version="0.2.0",
    description="Evidence-first project scoping for freelancers",
    lifespan=lifespan,
)

app.add_middleware(RequestProtectionMiddleware)


@app.get("/api/health")
def health(response: Response):
    response.headers["Cache-Control"] = "no-store"
    active_storage = storage_mode()
    try:
        with connect() as conn:
            conn.execute("SELECT 1").fetchone()
    except Exception:
        response.status_code = 503
        return {
            "status": "degraded",
            "service": "BriefThread",
            "database": "unavailable",
            "storage_mode": active_storage,
        }
    return {
        "status": "ok",
        "service": "BriefThread",
        "database": "connected",
        "storage_mode": active_storage,
        "storage_note": (
            "Hosted Turso/libSQL is configured."
            if active_storage == "turso_libsql"
            else "Local SQLite is active; persistence depends on the host filesystem."
        ),
    }


def hash_owner_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def owner_token_matches(stored_hash: str, token: str) -> bool:
    return bool(stored_hash) and hmac.compare_digest(stored_hash, hash_owner_token(token))


def verify_owner(project_id: str, owner_token: str | None):
    if not owner_token:
        raise HTTPException(status_code=401, detail="Freelancer access token required.")
    with connect() as conn:
        row = conn.execute(
            "SELECT owner_token_hash FROM projects WHERE id=?",
            (project_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Project not found.")
    stored_hash = row["owner_token_hash"] or ""
    if not owner_token_matches(stored_hash, owner_token):
        raise HTTPException(status_code=403, detail="Invalid freelancer access token.")


def resolve_share_project_id(share_token: str) -> str:
    with connect() as conn:
        row = conn.execute(
            "SELECT id FROM projects WHERE share_token_hash=?",
            (hash_owner_token(share_token),),
        ).fetchone()
    if not row:
        raise HTTPException(
            status_code=404,
            detail="This client link is invalid or has been replaced.",
        )
    return row["id"]


def _branch_phrase_for_question(analysis: dict, question: dict) -> str | None:
    for ambiguity in analysis.get("ambiguous", []):
        expected = f"What do you mean by “{ambiguity['phrase']}”?"
        if question.get("prompt", "").casefold() == expected.casefold():
            return ambiguity["phrase"]
    return None


def _next_decision_version(conn, question_id: str) -> int:
    row = conn.execute(
        "SELECT COALESCE(MAX(version), 0) + 1 AS next_version "
        "FROM decision_history WHERE question_id=?",
        (question_id,),
    ).fetchone()
    return int(row["next_version"])


def _append_decision_history(
    conn,
    *,
    project_id: str,
    question_id: str,
    answer_id: str | None,
    status: str,
    approved_answer: str | None = None,
) -> int:
    version = _next_decision_version(conn, question_id)
    answer = None
    if answer_id:
        answer = conn.execute(
            "SELECT client_name, answer, created_at FROM answers WHERE id=?",
            (answer_id,),
        ).fetchone()

    conn.execute(
        """INSERT INTO decision_history
           (id,project_id,question_id,answer_id,client_name,reviewed_by,submitted_answer,
            approved_answer,status,version,created_at,reviewed_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            str(uuid.uuid4()),
            project_id,
            question_id,
            answer_id,
            answer["client_name"] if answer else "Client",
            "Freelancer (owner-token review)",
            answer["answer"] if answer else "",
            approved_answer,
            status,
            version,
            answer["created_at"] if answer else now_iso(),
            now_iso(),
        ),
    )
    return version


def _retire_branch_questions(conn, project_id: str, branch_phrase: str):
    """Deactivate the old branch and supersede its open/current answers and decisions."""
    children = conn.execute(
        """SELECT id FROM questions
           WHERE project_id=? AND branch_phrase=? AND branch_label IS NOT NULL""",
        (project_id, branch_phrase),
    ).fetchall()

    for child in children:
        question_id = child["id"]
        current = conn.execute(
            "SELECT answer_id, approved_answer FROM decisions WHERE question_id=?",
            (question_id,),
        ).fetchone()
        if current:
            _append_decision_history(
                conn,
                project_id=project_id,
                question_id=question_id,
                answer_id=current["answer_id"],
                status="superseded",
                approved_answer=current["approved_answer"],
            )
            conn.execute("DELETE FROM decisions WHERE question_id=?", (question_id,))

        conn.execute(
            """UPDATE answers SET status='superseded'
               WHERE question_id=? AND status IN ('pending','approved')""",
            (question_id,),
        )
        conn.execute("UPDATE questions SET active=0 WHERE id=?", (question_id,))


def load_project(project_id: str):
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM projects WHERE id=?",
            (project_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found.")

        project = dict(row)
        project.pop("owner_token_hash", None)
        project.pop("share_token_hash", None)
        project["analysis"] = json_load(project.pop("analysis_json"), {})
        questions = conn.execute(
            "SELECT * FROM questions WHERE project_id=? ORDER BY sort_order, id",
            (project_id,),
        ).fetchall()
        project["questions"] = []
        for question in questions:
            item = dict(question)
            item["options"] = json_load(item.pop("options_json"), [])
            answers = conn.execute(
                """SELECT id,client_name,answer,status,created_at
                   FROM answers WHERE question_id=? ORDER BY created_at, id""",
                (item["id"],),
            ).fetchall()
            item["answers"] = [dict(answer) for answer in answers]
            project["questions"].append(item)

        decisions = conn.execute(
            """SELECT question_id,answer_id,approved_answer,approved_at,version
               FROM decisions WHERE project_id=? ORDER BY approved_at, question_id""",
            (project_id,),
        ).fetchall()
        project["decisions"] = [dict(decision) for decision in decisions]

        history = conn.execute(
            """SELECT question_id,answer_id,client_name,reviewed_by,submitted_answer,
                      approved_answer,status,version,created_at,reviewed_at
               FROM decision_history WHERE project_id=?
               ORDER BY question_id,version""",
            (project_id,),
        ).fetchall()
        project["decision_history"] = [dict(event) for event in history]
        return project


def get_project(project_id: str):
    return load_project(project_id)


@app.post("/api/projects")
async def create_project(payload: CreateProjectRequest, response: Response):
    try:
        analysis = await analyse_message(payload.message)
    except AIProviderError:
        analysis = manual_fallback_analysis(payload.message)
    except ValueError:
        # A malformed model response is not allowed to become trusted analysis.
        analysis = manual_fallback_analysis(payload.message)

    project_id = str(uuid.uuid4())
    owner_token = secrets.token_urlsafe(32)
    share_token = secrets.token_urlsafe(32)
    title = (payload.title or analysis.get("project_title") or "Untitled project").strip()[:120]
    if not title:
        title = "Untitled project"

    with connect() as conn:
        conn.execute(
            """INSERT INTO projects
               (id,title,original_message,analysis_json,owner_token_hash,share_token_hash,status,created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (
                project_id,
                title,
                payload.message,
                json.dumps(analysis),
                hash_owner_token(owner_token),
                hash_owner_token(share_token),
                "analysed",
                now_iso(),
            ),
        )
        for index, question in enumerate(analysis.get("questions", [])):
            branch_phrase = _branch_phrase_for_question(analysis, question)
            conn.execute(
                """INSERT INTO questions
                   (id,project_id,prompt,rationale,options_json,impact,sort_order,active,branch_phrase,branch_label)
                   VALUES (?,?,?,?,?,?,?,1,?,NULL)""",
                (
                    str(uuid.uuid4()),
                    project_id,
                    question["prompt"],
                    question.get("rationale", ""),
                    json.dumps(question.get("options", [])),
                    question.get("impact", "medium"),
                    index,
                    branch_phrase,
                ),
            )
        conn.commit()

    response.headers["Cache-Control"] = "no-store"
    created = get_project(project_id)
    created["owner_token"] = owner_token
    # The browser combines this path with its own origin, avoiding a stale hard-coded host.
    created["share_path"] = f"/share/{share_token}"
    return created


@app.get("/api/projects/{project_id}")
def read_project(
    project_id: str,
    response: Response,
    x_owner_token: str | None = Header(default=None),
):
    verify_owner(project_id, x_owner_token)
    response.headers["Cache-Control"] = "no-store"
    return get_project(project_id)


@app.get("/api/share/{share_token}")
def read_share(share_token: str, response: Response):
    project_id = resolve_share_project_id(share_token)
    project = load_project(project_id)
    response.headers["Cache-Control"] = "no-store"
    unanswered = [
        question
        for question in project["questions"]
        if question["active"]
        and not any(
            answer["status"] in ("pending", "approved")
            for answer in question["answers"]
        )
    ]
    return {
        "project_title": project["title"],
        "summary": project["analysis"].get("summary", ""),
        "analysis_mode": project["analysis"].get("analysis_mode", "ai_candidate"),
        "analysis_warning": project["analysis"].get("analysis_warning", ""),
        "questions": [
            {
                "id": question["id"],
                "prompt": question["prompt"],
                "rationale": question["rationale"],
                "options": question["options"],
                "impact": question["impact"],
            }
            for question in unanswered
        ],
    }


@app.post("/api/share/{share_token}/answers/{question_id}")
def submit_client_answer(
    share_token: str,
    question_id: str,
    payload: ClientAnswerRequest,
):
    project_id = resolve_share_project_id(share_token)
    answer_id = str(uuid.uuid4())

    # One immediate write transaction prevents two simultaneous client submissions
    # from both passing the pending-answer check.
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        question = conn.execute(
            "SELECT id,active FROM questions WHERE id=? AND project_id=?",
            (question_id, project_id),
        ).fetchone()
        if not question or not question["active"]:
            raise HTTPException(status_code=404, detail="Active question not found.")

        existing = conn.execute(
            """SELECT id FROM answers
               WHERE question_id=? AND status IN ('pending','approved')
               LIMIT 1""",
            (question_id,),
        ).fetchone()
        if existing:
            raise HTTPException(
                status_code=409,
                detail="This question already has an answer awaiting review or an approved decision.",
            )

        conn.execute(
            """INSERT INTO answers
               (id,question_id,answer,client_name,status,created_at)
               VALUES (?,?,?,?,?,?)""",
            (
                answer_id,
                question_id,
                payload.answer,
                payload.client_name,
                "pending",
                now_iso(),
            ),
        )
        conn.commit()

    return {
        "status": "pending_review",
        "message": "Your answer has been sent to the freelancer for review.",
    }


@app.post("/api/projects/{project_id}/answers/{answer_id}/review")
def review_answer(
    project_id: str,
    answer_id: str,
    payload: ReviewAnswerRequest,
    response: Response,
    x_owner_token: str | None = Header(default=None),
):
    verify_owner(project_id, x_owner_token)
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            """SELECT a.*, q.id AS qid, q.prompt AS question_prompt,
                      q.branch_phrase, q.branch_label, q.active AS question_active
               FROM answers a
               JOIN questions q ON q.id=a.question_id
               WHERE a.id=? AND q.project_id=?""",
            (answer_id, project_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Answer not found.")
        if row["status"] != "pending":
            raise HTTPException(
                status_code=409,
                detail="Only pending client answers can be reviewed. Reopen an approved decision to request a new answer.",
            )
        if not row["question_active"]:
            raise HTTPException(status_code=409, detail="This question is no longer active.")

        if payload.approved:
            approved_answer = (payload.edited_answer or row["answer"]).strip()
            if not approved_answer:
                raise HTTPException(status_code=400, detail="Approved answer cannot be empty.")

            version = _append_decision_history(
                conn,
                project_id=project_id,
                question_id=row["qid"],
                answer_id=answer_id,
                status="approved",
                approved_answer=approved_answer,
            )
            conn.execute(
                """INSERT INTO decisions
                   (id,project_id,question_id,answer_id,approved_answer,approved_at,version)
                   VALUES (?,?,?,?,?,?,?)
                   ON CONFLICT(question_id) DO UPDATE SET
                     answer_id=excluded.answer_id,
                     approved_answer=excluded.approved_answer,
                     approved_at=excluded.approved_at,
                     version=excluded.version""",
                (
                    str(uuid.uuid4()),
                    project_id,
                    row["qid"],
                    answer_id,
                    approved_answer,
                    now_iso(),
                    version,
                ),
            )
            conn.execute(
                "UPDATE answers SET status='approved' WHERE id=?",
                (answer_id,),
            )

            # Replacing a branch retires its old dependencies before activating the new branch.
            if row["branch_phrase"] and row["branch_label"] is None:
                _retire_branch_questions(conn, project_id, row["branch_phrase"])
                selection = get_branch_selection(row["branch_phrase"], approved_answer)
                if selection:
                    priority_order = {"high": 0, "medium": 1, "low": 2}
                    followups = sorted(
                        selection.get("follow_up_questions", []),
                        key=lambda item: priority_order.get(item.get("impact", "low"), 2),
                    )
                    for followup_index, followup in enumerate(followups):
                        existing = conn.execute(
                            """SELECT id FROM questions
                               WHERE project_id=? AND branch_phrase=? AND prompt=?""",
                            (project_id, row["branch_phrase"], followup["prompt"]),
                        ).fetchone()
                        if existing:
                            conn.execute(
                                """UPDATE questions
                                   SET active=1,branch_label=?,rationale=?,options_json=?,impact=?
                                   WHERE id=?""",
                                (
                                    selection["label"],
                                    followup.get("rationale", ""),
                                    json.dumps(followup.get("options", [])),
                                    followup.get("impact", "medium"),
                                    existing["id"],
                                ),
                            )
                        else:
                            next_order = conn.execute(
                                "SELECT COALESCE(MAX(sort_order),-1)+1 AS next_order "
                                "FROM questions WHERE project_id=?",
                                (project_id,),
                            ).fetchone()["next_order"]
                            conn.execute(
                                """INSERT INTO questions
                                   (id,project_id,prompt,rationale,options_json,impact,sort_order,
                                    active,branch_phrase,branch_label)
                                   VALUES (?,?,?,?,?,?,?,1,?,?)""",
                                (
                                    str(uuid.uuid4()),
                                    project_id,
                                    followup["prompt"],
                                    followup.get("rationale", ""),
                                    json.dumps(followup.get("options", [])),
                                    followup.get("impact", "medium"),
                                    next_order + followup_index,
                                    row["branch_phrase"],
                                    selection["label"],
                                ),
                            )

            # Re-order all active questions by explainable rule priority.
            priority_order = {"high": 0, "medium": 1, "low": 2}
            active_rows = conn.execute(
                "SELECT id,impact,sort_order FROM questions WHERE project_id=? AND active=1",
                (project_id,),
            ).fetchall()
            active_rows = sorted(
                active_rows,
                key=lambda item: (
                    priority_order.get(item["impact"], 2),
                    item["sort_order"],
                ),
            )
            for position, item in enumerate(active_rows):
                if item["sort_order"] != position:
                    conn.execute(
                        "UPDATE questions SET sort_order=? WHERE id=?",
                        (position, item["id"]),
                    )
        else:
            _append_decision_history(
                conn,
                project_id=project_id,
                question_id=row["qid"],
                answer_id=answer_id,
                status="rejected",
            )
            conn.execute(
                "UPDATE answers SET status='rejected' WHERE id=?",
                (answer_id,),
            )

        conn.commit()

    response.headers["Cache-Control"] = "no-store"
    return get_project(project_id)


@app.post("/api/projects/{project_id}/decisions/{question_id}/reopen")
def reopen_decision(
    project_id: str,
    question_id: str,
    response: Response,
    x_owner_token: str | None = Header(default=None),
):
    verify_owner(project_id, x_owner_token)
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        question = conn.execute(
            "SELECT * FROM questions WHERE id=? AND project_id=?",
            (question_id, project_id),
        ).fetchone()
        if not question:
            raise HTTPException(status_code=404, detail="Question not found.")

        current = conn.execute(
            "SELECT answer_id,approved_answer FROM decisions WHERE question_id=?",
            (question_id,),
        ).fetchone()
        if not current:
            raise HTTPException(status_code=409, detail="There is no approved decision to reopen.")

        _append_decision_history(
            conn,
            project_id=project_id,
            question_id=question_id,
            answer_id=current["answer_id"],
            status="reopened",
            approved_answer=current["approved_answer"],
        )
        conn.execute(
            "UPDATE answers SET status='superseded' WHERE id=?",
            (current["answer_id"],),
        )
        conn.execute("DELETE FROM decisions WHERE question_id=?", (question_id,))
        conn.execute("UPDATE questions SET active=1 WHERE id=?", (question_id,))

        if question["branch_phrase"] and question["branch_label"] is None:
            _retire_branch_questions(conn, project_id, question["branch_phrase"])

        conn.commit()

    response.headers["Cache-Control"] = "no-store"
    return get_project(project_id)


@app.patch("/api/projects/{project_id}/questions/{question_id}")
def update_question(
    project_id: str,
    question_id: str,
    payload: UpdateQuestionRequest,
    response: Response,
    x_owner_token: str | None = Header(default=None),
):
    verify_owner(project_id, x_owner_token)
    with connect() as conn:
        question = conn.execute(
            """SELECT active,branch_phrase,branch_label,options_json,sort_order
               FROM questions WHERE id=? AND project_id=?""",
            (question_id, project_id),
        ).fetchone()
        if not question or not question["active"]:
            raise HTTPException(status_code=404, detail="Active question not found.")

        # Deterministic root interpretation choices must remain aligned with the rule library.
        options_json = (
            question["options_json"]
            if question["branch_phrase"] and question["branch_label"] is None
            else json.dumps(payload.options)
        )
        conn.execute(
            """UPDATE questions SET prompt=?,rationale=?,options_json=?,impact=?
               WHERE id=? AND project_id=?""",
            (
                payload.prompt,
                payload.rationale.strip(),
                options_json,
                payload.impact,
                question_id,
                project_id,
            ),
        )

        priority_order = {"high": 0, "medium": 1, "low": 2}
        active_rows = conn.execute(
            "SELECT id,impact,sort_order FROM questions WHERE project_id=? AND active=1",
            (project_id,),
        ).fetchall()
        active_rows = sorted(
            active_rows,
            key=lambda item: (priority_order.get(item["impact"], 2), item["sort_order"]),
        )
        for position, item in enumerate(active_rows):
            if item["sort_order"] != position:
                conn.execute("UPDATE questions SET sort_order=? WHERE id=?", (position, item["id"]))
        conn.commit()
    response.headers["Cache-Control"] = "no-store"
    return get_project(project_id)


@app.delete("/api/projects/{project_id}/questions/{question_id}")
def remove_question(
    project_id: str,
    question_id: str,
    response: Response,
    x_owner_token: str | None = Header(default=None),
):
    verify_owner(project_id, x_owner_token)
    with connect() as conn:
        question = conn.execute(
            "SELECT branch_phrase,branch_label,active FROM questions WHERE id=? AND project_id=?",
            (question_id, project_id),
        ).fetchone()
        if not question or not question["active"]:
            raise HTTPException(status_code=404, detail="Active question not found.")

        related_question_ids = [question_id]
        if question["branch_phrase"] and question["branch_label"] is None:
            child_rows = conn.execute(
                "SELECT id FROM questions WHERE project_id=? AND branch_phrase=? AND branch_label IS NOT NULL",
                (project_id, question["branch_phrase"]),
            ).fetchall()
            related_question_ids.extend(item["id"] for item in child_rows)

        for related_id in related_question_ids:
            current = conn.execute(
                "SELECT answer_id,approved_answer FROM decisions WHERE question_id=?",
                (related_id,),
            ).fetchone()
            if current:
                _append_decision_history(
                    conn,
                    project_id=project_id,
                    question_id=related_id,
                    answer_id=current["answer_id"],
                    status="removed",
                    approved_answer=current["approved_answer"],
                )
                conn.execute("DELETE FROM decisions WHERE question_id=?", (related_id,))
            conn.execute(
                """UPDATE answers SET status='superseded'
                   WHERE question_id=? AND status IN ('pending','approved')""",
                (related_id,),
            )
            conn.execute("UPDATE questions SET active=0 WHERE id=?", (related_id,))

        conn.commit()

    response.headers["Cache-Control"] = "no-store"
    return get_project(project_id)


@app.post("/api/projects/{project_id}/share-link/rotate")
def rotate_share_link(
    project_id: str,
    response: Response,
    x_owner_token: str | None = Header(default=None),
):
    verify_owner(project_id, x_owner_token)
    share_token = secrets.token_urlsafe(32)
    with connect() as conn:
        conn.execute(
            "UPDATE projects SET share_token_hash=? WHERE id=?",
            (hash_owner_token(share_token), project_id),
        )
        conn.commit()
    response.headers["Cache-Control"] = "no-store"
    share_path = f"/share/{share_token}"
    return {"share_path": share_path}


@app.get("/api/projects/{project_id}/brief")
def read_brief(
    project_id: str,
    response: Response,
    x_owner_token: str | None = Header(default=None),
):
    verify_owner(project_id, x_owner_token)
    project = load_project(project_id)
    response.headers["Cache-Control"] = "no-store"
    return {
        "markdown": compile_brief(
            project,
            [question for question in project["questions"] if question["active"]],
            project["decisions"],
        )
    }


@app.get("/")
def index():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/share/{share_token}")
def share_page(share_token: str):
    return FileResponse(FRONTEND_DIR / "client.html")


app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
