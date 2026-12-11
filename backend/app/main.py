import hashlib
import hmac
import json
import secrets
import uuid
from pathlib import Path
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .config import FRONTEND_DIR, APP_BASE_URL
from .database import connect, init_db, now_iso, json_load
from .schemas import CreateProjectRequest, ClientAnswerRequest, ReviewAnswerRequest
from .services.analyzer import analyse_message, manual_fallback_analysis
from .services.openrouter import AIProviderError
from .services.brief import compile_brief
from .services.rules import follow_up_questions_for_selection

app = FastAPI(title="BriefThread API", version="0.1.0", description="Evidence-first project scoping for freelancers")

def hash_owner_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def owner_token_matches(stored_hash: str, token: str) -> bool:
    return bool(stored_hash) and hmac.compare_digest(stored_hash, hash_owner_token(token))

@app.on_event("startup")
def startup():
    init_db()

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "BriefThread"}

@app.post("/api/projects")
async def create_project(payload: CreateProjectRequest):
    try:
        analysis = await analyse_message(payload.message)
    except AIProviderError:
        analysis = manual_fallback_analysis(payload.message)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    project_id = str(uuid.uuid4())
    owner_token = secrets.token_urlsafe(32)
    owner_token_hash = hash_owner_token(owner_token)
    share_token = secrets.token_urlsafe(32)
    share_token_hash = hash_owner_token(share_token)
    title = (payload.title or analysis.get("project_title") or "Untitled project").strip()[:120]
    questions = analysis.get("questions", [])
    with connect() as conn:
        conn.execute(
            "INSERT INTO projects (id,title,original_message,analysis_json,owner_token_hash,share_token_hash,status,created_at) VALUES (?,?,?,?,?,?,?,?)",
            (project_id, title, payload.message, json.dumps(analysis), owner_token_hash, share_token_hash, "analysed", now_iso()),
        )
        for index, question in enumerate(questions):
            conn.execute(
                "INSERT INTO questions (id,project_id,prompt,rationale,options_json,impact,sort_order) VALUES (?,?,?,?,?,?,?)",
                (str(uuid.uuid4()), project_id, question["prompt"], question.get("rationale", ""), json.dumps(question.get("options", [])), question.get("impact", "medium"), index),
            )
        conn.commit()
    created = get_project(project_id)
    # Raw tokens are returned only once; only their hashes are stored.
    created["owner_token"] = owner_token
    created["share_url"] = f"{APP_BASE_URL.rstrip('/')}/share/{share_token}"
    return created

def verify_owner(project_id: str, owner_token: str | None):
    if not owner_token:
        raise HTTPException(status_code=401, detail="Freelancer access token required.")
    with connect() as conn:
        row = conn.execute("SELECT owner_token_hash FROM projects WHERE id=?", (project_id,)).fetchone()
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
        raise HTTPException(status_code=404, detail="This client link is invalid or has been replaced.")
    return row["id"]

def load_project(project_id: str):
    with connect() as conn:
        row = conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found.")
        project = dict(row)
        project.pop("owner_token_hash", None)
        project.pop("share_token_hash", None)
        project["analysis"] = json_load(project.pop("analysis_json"), {})
        questions = conn.execute("SELECT * FROM questions WHERE project_id=? ORDER BY sort_order", (project_id,)).fetchall()
        project["questions"] = []
        for q in questions:
            item = dict(q)
            item["options"] = json_load(item.pop("options_json"), [])
            answers = conn.execute("SELECT id,client_name,answer,status,created_at FROM answers WHERE question_id=? ORDER BY created_at DESC", (item["id"],)).fetchall()
            item["answers"] = [dict(a) for a in answers]
            project["questions"].append(item)
        decisions = conn.execute("SELECT question_id,approved_answer,approved_at FROM decisions WHERE project_id=?", (project_id,)).fetchall()
        project["decisions"] = [dict(d) for d in decisions]
        return project

def get_project(project_id: str):
    return load_project(project_id)

@app.get("/api/projects/{project_id}")
def read_project(project_id: str, x_owner_token: str | None = Header(default=None)):
    verify_owner(project_id, x_owner_token)
    return get_project(project_id)

@app.get("/api/share/{share_token}")
def read_share(share_token: str):
    project_id = resolve_share_project_id(share_token)
    project = load_project(project_id)
    unanswered = [
        q for q in project["questions"]
        if not any(answer["status"] in ("pending", "approved") for answer in q["answers"])
    ]
    return {
        "project_title": project["title"],
        "summary": project["analysis"].get("summary", ""),
        "questions": [
            {"id": q["id"], "prompt": q["prompt"], "rationale": q["rationale"], "options": q["options"], "impact": q["impact"]}
            for q in unanswered
        ],
    }

@app.post("/api/share/{share_token}/answers/{question_id}")
def submit_client_answer(share_token: str, question_id: str, payload: ClientAnswerRequest):
    project_id = resolve_share_project_id(share_token)
    project = load_project(project_id)
    question = next((q for q in project["questions"] if q["id"] == question_id), None)
    if not question:
        raise HTTPException(status_code=404, detail="Question not found.")
    if any(answer["status"] in ("pending", "approved") for answer in question["answers"]):
        raise HTTPException(status_code=409, detail="This question already has an answer awaiting review or an approved decision.")
    answer_id = str(uuid.uuid4())
    with connect() as conn:
        conn.execute(
            "INSERT INTO answers (id,question_id,answer,client_name,status,created_at) VALUES (?,?,?,?,?,?)",
            (answer_id, question_id, payload.answer.strip(), payload.client_name.strip() or "Client", "pending", now_iso()),
        )
        conn.commit()
    return {"status": "pending_review", "message": "Your answer has been sent to the freelancer for review."}

@app.post("/api/projects/{project_id}/answers/{answer_id}/review")
def review_answer(project_id: str, answer_id: str, payload: ReviewAnswerRequest, x_owner_token: str | None = Header(default=None)):
    verify_owner(project_id, x_owner_token)
    project = load_project(project_id)
    with connect() as conn:
        row = conn.execute(
            """SELECT a.*, q.id AS qid, q.prompt AS question_prompt FROM answers a
               JOIN questions q ON q.id=a.question_id
               WHERE a.id=? AND q.project_id=?""",
            (answer_id, project_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Answer not found.")
        if payload.approved:
            approved_answer = (payload.edited_answer or row["answer"]).strip()
            if not approved_answer:
                raise HTTPException(status_code=400, detail="Approved answer cannot be empty.")
            conn.execute(
                """INSERT INTO decisions (id,project_id,question_id,answer_id,approved_answer,approved_at)
                   VALUES (?,?,?,?,?,?)
                   ON CONFLICT(question_id) DO UPDATE SET answer_id=excluded.answer_id,
                   approved_answer=excluded.approved_answer, approved_at=excluded.approved_at""",
                (str(uuid.uuid4()), project_id, row["qid"], answer_id, approved_answer, now_iso()),
            )
            conn.execute("UPDATE answers SET status='approved' WHERE id=?", (answer_id,))

            # Only an approved, recognised interpretation activates that branch's
            # dependent questions. Unselected branch questions are never created.
            for ambiguity in project["analysis"].get("ambiguous", []):
                expected_prompt = f"What do you mean by “{ambiguity['phrase']}”?"
                if row["question_prompt"].casefold() != expected_prompt.casefold():
                    continue
                followups = follow_up_questions_for_selection(
                    ambiguity["phrase"], approved_answer
                )
                priority_order = {"high": 0, "medium": 1, "low": 2}
                followups = sorted(
                    followups,
                    key=lambda item: priority_order.get(item.get("impact", "low"), 2),
                )
                next_order_row = conn.execute(
                    "SELECT COALESCE(MAX(sort_order), -1) + 1 AS next_order FROM questions WHERE project_id=?",
                    (project_id,),
                ).fetchone()
                next_order = next_order_row["next_order"]
                for followup in followups:
                    exists = conn.execute(
                        "SELECT id FROM questions WHERE project_id=? AND prompt=?",
                        (project_id, followup["prompt"]),
                    ).fetchone()
                    if exists:
                        continue
                    conn.execute(
                        "INSERT INTO questions (id,project_id,prompt,rationale,options_json,impact,sort_order) VALUES (?,?,?,?,?,?,?)",
                        (
                            str(uuid.uuid4()), project_id, followup["prompt"],
                            followup.get("rationale", ""), json.dumps(followup.get("options", [])),
                            followup.get("impact", "medium"), next_order,
                        ),
                    )
                    next_order += 1

                # Keep the full active question list ordered by explicit rule priority.
                ranked_rows = conn.execute(
                    "SELECT id, impact, sort_order FROM questions WHERE project_id=?",
                    (project_id,),
                ).fetchall()
                ranked_rows = sorted(
                    ranked_rows,
                    key=lambda item: (
                        priority_order.get(item["impact"], 2),
                        item["sort_order"],
                    ),
                )
                for position, item in enumerate(ranked_rows):
                    if item["sort_order"] != position:
                        conn.execute(
                            "UPDATE questions SET sort_order=? WHERE id=?",
                            (position, item["id"]),
                        )
                break
        else:
            conn.execute("UPDATE answers SET status='rejected' WHERE id=?", (answer_id,))
            conn.execute("DELETE FROM decisions WHERE answer_id=?", (answer_id,))
        conn.commit()
    return get_project(project_id)

@app.post("/api/projects/{project_id}/share-link/rotate")
def rotate_share_link(project_id: str, x_owner_token: str | None = Header(default=None)):
    verify_owner(project_id, x_owner_token)
    share_token = secrets.token_urlsafe(32)
    with connect() as conn:
        conn.execute(
            "UPDATE projects SET share_token_hash=? WHERE id=?",
            (hash_owner_token(share_token), project_id),
        )
        conn.commit()
    return {"share_url": f"{APP_BASE_URL.rstrip('/')}/share/{share_token}"}

@app.get("/api/projects/{project_id}/brief")
def read_brief(project_id: str, x_owner_token: str | None = Header(default=None)):
    verify_owner(project_id, x_owner_token)
    project = load_project(project_id)
    return {"markdown": compile_brief(project, project["questions"], project["decisions"])}

@app.get("/")
def index():
    return FileResponse(FRONTEND_DIR / "index.html")

@app.get("/share/{project_id}")
def share_page(project_id: str):
    return FileResponse(FRONTEND_DIR / "client.html")

app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
