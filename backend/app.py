import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from config import Config
from db import init_db
from evaluator import evaluate, feedback_for
from question_generator import (
    QuestionGenerationError,
    SUPPORTED_CATEGORIES,
    SUPPORTED_DIFFICULTIES,
    SUPPORTED_DOMAINS,
    SUPPORTED_ROLES,
    generate_followup_question,
    generate_personalized_questions,
    get_questions,
    normalize_config,
    normalize_personalized_config,
    save_generated_questions,
)
from resume_analyzer import ResumeAnalysisError, analyze_resume


app = Flask(
    __name__,
    template_folder="../frontend/templates",
    static_folder="../frontend/static",
)
app.config.from_object(Config)

ROLES = SUPPORTED_ROLES
DOMAINS = SUPPORTED_DOMAINS
CATEGORIES = SUPPORTED_CATEGORIES
DIFFICULTIES = SUPPORTED_DIFFICULTIES


def db():
    connection = sqlite3.connect(app.config["DATABASE"])
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def now():
    return datetime.now(timezone.utc).isoformat()


def api_error(message, status=400):
    return jsonify({"ok": False, "error": message}), status


def api_ok(data=None, status=200):
    payload = {"ok": True}
    if data is not None:
        payload.update(data)
    return jsonify(payload), status


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return api_error("Authentication required.", 401)
            return redirect(url_for("login_page"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return api_error("Authentication required.", 401)
        connection = db()
        user = connection.execute("SELECT is_admin FROM users WHERE user_id=?", (session["user_id"],)).fetchone()
        connection.close()
        if not user or not user["is_admin"]:
            return api_error("Administrator access required.", 403)
        return view(*args, **kwargs)
    return wrapped


def current_user():
    connection = db()
    user = connection.execute("SELECT * FROM users WHERE user_id=?", (session["user_id"],)).fetchone()
    connection.close()
    return user


def current_resume(user_id):
    connection = db()
    resume = connection.execute(
        """SELECT * FROM resumes
           WHERE user_id=? AND is_current=1 ORDER BY uploaded_at DESC LIMIT 1""",
        (user_id,),
    ).fetchone()
    connection.close()
    return resume


def resume_analysis_for(resume_id, user_id):
    connection = db()
    analysis = connection.execute(
        """SELECT a.analysis_json FROM resume_analysis a
           JOIN resumes r ON r.resume_id=a.resume_id
           WHERE a.resume_id=? AND r.user_id=?""",
        (resume_id, user_id),
    ).fetchone()
    connection.close()
    if not analysis:
        return None
    return json.loads(analysis["analysis_json"])


def resume_metadata(resume):
    if not resume:
        return None
    return {
        "resume_id": resume["resume_id"],
        "original_name": resume["original_name"],
        "file_type": resume["file_type"],
        "file_size": resume["file_size"],
        "uploaded_at": resume["uploaded_at"],
        "status": resume["status"],
    }


def interview_report(interview_id, user_id):
    connection = db()
    interview = connection.execute(
        "SELECT * FROM interviews WHERE interview_id=? AND user_id=?", (interview_id, user_id)
    ).fetchone()
    if not interview:
        connection.close()
        return None
    rows = connection.execute(
        """SELECT q.question_id, q.question_text,q.domain,q.category,q.difficulty,
                  q.evaluation_guidance,
                  gq.source,gq.topic,gq.question_type,r.answer_text,
                  f.relevance_score,f.clarity_score,f.completeness_score,f.suggestions
           FROM interview_questions iq
           JOIN questions q ON q.question_id=iq.question_id
           LEFT JOIN generated_questions gq ON gq.question_id=q.question_id
           LEFT JOIN responses r ON r.interview_id=iq.interview_id AND r.question_id=q.question_id
           LEFT JOIN feedback f ON f.response_id=r.response_id
           WHERE iq.interview_id=? ORDER BY iq.position""",
        (interview_id,),
    ).fetchall()
    record = connection.execute(
        "SELECT total_score FROM performance_records WHERE interview_id=?", (interview_id,)
    ).fetchone()
    connection.close()
    return {"interview": dict(interview), "questions": [dict(r) for r in rows], "total_score": record["total_score"] if record else None}


@app.before_request
def initialize():
    if not getattr(app, "_initialized", False):
        init_db(app.config["DATABASE"])
        app._initialized = True


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/login")
def login_page():
    if "user_id" in session:
        return redirect(url_for("dashboard_page"))
    return render_template("login.html")


@app.route("/register")
def register_page():
    if "user_id" in session:
        return redirect(url_for("dashboard_page"))
    return render_template("register.html")


@app.route("/dashboard")
@login_required
def dashboard_page():
    user = current_user()
    connection = db()
    stats = connection.execute(
        """SELECT COUNT(*) total,
                  COALESCE(AVG(pr.total_score), 0) average,
                  COALESCE(MAX(pr.total_score), 0) highest
           FROM interviews i LEFT JOIN performance_records pr ON pr.interview_id=i.interview_id
           WHERE i.user_id=? AND i.status='completed'""",
        (session["user_id"],),
    ).fetchone()
    recent = connection.execute(
        """SELECT i.interview_id, i.job_role, i.domain, i.difficulty, i.date, i.status,
                  pr.total_score FROM interviews i
           LEFT JOIN performance_records pr ON pr.interview_id=i.interview_id
           WHERE i.user_id=? ORDER BY i.date DESC LIMIT 5""",
        (session["user_id"],),
    ).fetchall()
    connection.close()
    return render_template("dashboard.html", user=user, stats=dict(stats), recent=[dict(r) for r in recent])


@app.route("/interview/setup")
@login_required
def setup_page():
    return render_template("interview_setup.html", roles=ROLES, domains=DOMAINS, categories=CATEGORIES, difficulties=DIFFICULTIES)


@app.route("/interview/<int:interview_id>")
@login_required
def interview_page(interview_id):
    report = interview_report(interview_id, session["user_id"])
    if not report:
        return redirect(url_for("history_page"))
    if report["interview"]["status"] == "completed":
        return redirect(url_for("report_page", interview_id=interview_id))
    return render_template("interview.html", interview=report["interview"], questions=report["questions"])


@app.route("/report/<int:interview_id>")
@login_required
def report_page(interview_id):
    report = interview_report(interview_id, session["user_id"])
    if not report or report["interview"]["status"] != "completed":
        return redirect(url_for("history_page"))
    return render_template("report.html", report=report)


@app.route("/history")
@login_required
def history_page():
    return render_template("history.html", roles=ROLES, difficulties=DIFFICULTIES)


@app.route("/analytics")
@login_required
def analytics_page():
    return render_template("analytics.html")


@app.route("/profile")
@login_required
def profile_page():
    return render_template("profile.html", user=current_user(), roles=ROLES)


@app.route("/admin")
@login_required
def admin_page():
    if not current_user()["is_admin"]:
        return redirect(url_for("dashboard_page"))
    connection = db()
    stats = {
        "users": connection.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "interviews": connection.execute("SELECT COUNT(*) FROM interviews").fetchone()[0],
        "questions": connection.execute("SELECT COUNT(*) FROM questions").fetchone()[0],
        "average": connection.execute("SELECT COALESCE(AVG(total_score),0) FROM performance_records").fetchone()[0],
    }
    connection.close()
    return render_template("admin/dashboard.html", stats=stats)


@app.route("/admin/users")
@login_required
def admin_users_page():
    if not current_user()["is_admin"]:
        return redirect(url_for("dashboard_page"))
    return render_template("admin/users.html")


@app.route("/admin/questions")
@login_required
def admin_questions_page():
    if not current_user()["is_admin"]:
        return redirect(url_for("dashboard_page"))
    return render_template("admin/questions.html", roles=ROLES, domains=DOMAINS, categories=CATEGORIES, difficulties=DIFFICULTIES)


@app.route("/admin/reports")
@login_required
def admin_reports_page():
    if not current_user()["is_admin"]:
        return redirect(url_for("dashboard_page"))
    return render_template("admin/reports.html")


@app.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    confirm = data.get("confirm_password") or ""
    if len(name) < 2 or "@" not in email or len(password) < 8 or password != confirm:
        return api_error("Provide a valid name, email, and matching password of at least 8 characters.")
    connection = db()
    try:
        cursor = connection.execute(
            "INSERT INTO users(name,email,password_hash) VALUES(?,?,?)",
            (name, email, generate_password_hash(password)),
        )
        connection.commit()
    except sqlite3.IntegrityError:
        connection.close()
        return api_error("An account with this email already exists.", 409)
    connection.close()
    session.clear()
    session["user_id"] = cursor.lastrowid
    session["name"] = name
    session.permanent = True
    return api_ok({"redirect": "/dashboard"}, 201)


@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    connection = db()
    user = connection.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    connection.close()
    if not user or not check_password_hash(user["password_hash"], password):
        return api_error("Invalid email or password.", 401)
    session.clear()
    session["user_id"] = user["user_id"]
    session["name"] = user["name"]
    session.permanent = True
    return api_ok({"redirect": "/admin" if user["is_admin"] else "/dashboard"})


@app.post("/api/logout")
def logout():
    session.clear()
    return api_ok({"redirect": "/"})


@app.get("/api/me")
def me():
    if "user_id" not in session:
        return api_error("Authentication required.", 401)
    user = current_user()
    return api_ok({"user": {"id": user["user_id"], "name": user["name"], "email": user["email"], "is_admin": bool(user["is_admin"])}})


@app.get("/api/profile")
@login_required
def profile_get():
    user = current_user()
    return api_ok({"profile": {"name": user["name"], "email": user["email"], "preferred_role": user["preferred_role"]}})


@app.put("/api/profile")
@login_required
def profile_put():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    preferred_role = (data.get("preferred_role") or "").strip()
    if len(name) < 2:
        return api_error("Name must have at least two characters.")
    connection = db()
    connection.execute("UPDATE users SET name=?, preferred_role=? WHERE user_id=?", (name, preferred_role, session["user_id"]))
    connection.commit()
    connection.close()
    session["name"] = name
    return api_ok({"message": "Profile updated."})


@app.post("/api/resume/upload")
@login_required
def resume_upload():
    file = request.files.get("resume")
    if not file or not file.filename:
        return api_error("A resume file is required.")
    original_name = secure_filename(file.filename)
    extension = Path(original_name).suffix.lower()
    if extension not in {".pdf", ".docx", ".txt"}:
        return api_error("Only PDF, DOCX and TXT resumes are supported.")
    try:
        file.stream.seek(0, 2)
        file_size = file.stream.tell()
        file.stream.seek(0)
    except (OSError, ValueError):
        return api_error("The resume file could not be read.", 422)
    if file_size <= 0:
        return api_error("The resume file is empty.", 422)
    if file_size > app.config["MAX_RESUME_SIZE"]:
        return api_error("The resume exceeds the maximum file size.", 413)

    upload_folder = Path(app.config["UPLOAD_FOLDER"])
    upload_folder.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}_{original_name}"
    stored_path = upload_folder / stored_name
    try:
        file.save(str(stored_path))
    except OSError:
        return api_error("The resume could not be stored.", 500)

    connection = db()
    old_resume = connection.execute(
        "SELECT resume_id,stored_path FROM resumes WHERE user_id=? AND is_current=1",
        (session["user_id"],),
    ).fetchone()
    connection.execute(
        "UPDATE resumes SET is_current=0 WHERE user_id=? AND is_current=1",
        (session["user_id"],),
    )
    try:
        cursor = connection.execute(
            """INSERT INTO resumes(
                   user_id,original_name,stored_name,stored_path,file_type,file_size,
                   uploaded_at,status,is_current)
               VALUES(?,?,?,?,?,?,?,?,1)""",
            (
                session["user_id"], original_name, stored_name, str(stored_path),
                extension, file_size, now(), "uploaded",
            ),
        )
        resume_id = cursor.lastrowid
        connection.commit()
    except sqlite3.Error:
        connection.close()
        try:
            os.remove(stored_path)
        except OSError:
            pass
        return api_error("The resume could not be saved.", 500)

    try:
        analysis = analyze_resume(stored_path)
        connection.execute(
            """INSERT INTO resume_analysis(resume_id,user_id,analysis_json,analyzed_at)
               VALUES(?,?,?,?)""",
            (resume_id, session["user_id"], json.dumps(analysis), now()),
        )
        connection.execute(
            "UPDATE resumes SET status='analyzed' WHERE resume_id=?", (resume_id,)
        )
        connection.commit()
    except (ResumeAnalysisError, OSError, ValueError, TypeError):
        connection.execute(
            "UPDATE resumes SET status='failed' WHERE resume_id=?", (resume_id,)
        )
        connection.commit()
        connection.close()
        try:
            os.remove(stored_path)
        except OSError:
            pass
        return api_error("The resume could not be analyzed. Check that it is readable.", 422)
    connection.close()

    if old_resume:
        try:
            os.remove(old_resume["stored_path"])
        except OSError:
            pass
    return api_ok({
        "resume": resume_metadata({
            "resume_id": resume_id,
            "original_name": original_name,
            "file_type": extension,
            "file_size": file_size,
            "uploaded_at": now(),
            "status": "analyzed",
        }),
        "analysis": analysis,
    }, 201)


@app.get("/api/resume")
@login_required
def resume_get():
    resume = current_resume(session["user_id"])
    if not resume:
        return api_ok({"resume": None, "analysis": None})
    analysis = resume_analysis_for(resume["resume_id"], session["user_id"])
    return api_ok({
        "resume": resume_metadata(resume),
        "analysis": analysis,
    })


@app.get("/api/resume/analysis")
@login_required
def resume_analysis_get():
    resume = current_resume(session["user_id"])
    if not resume:
        return api_ok({"analysis": None})
    analysis = resume_analysis_for(resume["resume_id"], session["user_id"])
    return api_ok({"analysis": analysis})


@app.post("/api/resume/analyze")
@login_required
def resume_analyze():
    data = request.get_json(silent=True) or {}
    resume_id = data.get("resume_id")
    connection = db()
    if resume_id:
        resume = connection.execute(
            "SELECT * FROM resumes WHERE resume_id=? AND user_id=?",
            (resume_id, session["user_id"]),
        ).fetchone()
    else:
        resume = connection.execute(
            """SELECT * FROM resumes
               WHERE user_id=? AND is_current=1 ORDER BY uploaded_at DESC LIMIT 1""",
            (session["user_id"],),
        ).fetchone()
    if not resume:
        connection.close()
        return api_error("Resume not found.", 404)
    try:
        analysis = analyze_resume(resume["stored_path"])
        connection.execute(
            """INSERT INTO resume_analysis(resume_id,user_id,analysis_json,analyzed_at)
               VALUES(?,?,?,?)
               ON CONFLICT(resume_id) DO UPDATE SET
               analysis_json=excluded.analysis_json, analyzed_at=excluded.analyzed_at""",
            (resume["resume_id"], session["user_id"], json.dumps(analysis), now()),
        )
        connection.execute(
            "UPDATE resumes SET status='analyzed' WHERE resume_id=?",
            (resume["resume_id"],),
        )
        connection.commit()
    except (ResumeAnalysisError, OSError, ValueError, TypeError):
        connection.execute(
            "UPDATE resumes SET status='failed' WHERE resume_id=?",
            (resume["resume_id"],),
        )
        connection.commit()
        connection.close()
        return api_error("The resume could not be analyzed.", 422)
    connection.close()
    return api_ok({"analysis": analysis})


@app.delete("/api/resume/<int:resume_id>")
@login_required
def resume_delete(resume_id):
    connection = db()
    resume = connection.execute(
        "SELECT * FROM resumes WHERE resume_id=? AND user_id=?",
        (resume_id, session["user_id"]),
    ).fetchone()
    if not resume:
        connection.close()
        return api_error("Resume not found.", 404)
    connection.execute("DELETE FROM resumes WHERE resume_id=?", (resume_id,))
    connection.commit()
    connection.close()
    try:
        os.remove(resume["stored_path"])
    except OSError:
        pass
    return api_ok({"message": "Resume deleted."})


@app.post("/api/start")
@login_required
def start():
    data = request.get_json(silent=True) or {}
    personalized = bool(
        data.get("interview_type") or data.get("resume_id") or data.get("count")
    )
    count = data.get("count", 5)
    duration = data.get("duration", 20)
    if not isinstance(count, int) or count < 1 or count > 10:
        return api_error("Question count must be between 1 and 10.")
    if not isinstance(duration, int) or duration < 15 or duration > 120:
        return api_error("Interview duration must be between 15 and 120 minutes.")
    try:
        if personalized:
            role, domain, category, difficulty = normalize_personalized_config(
                data.get("job_role"), data.get("domain"),
                data.get("interview_type"), data.get("difficulty"),
            )
        else:
            role, domain, category, difficulty = normalize_config(
                data.get("job_role"), data.get("domain"),
                data.get("category"), data.get("difficulty"),
            )
    except QuestionGenerationError as error:
        return api_error(str(error))

    resume_id = data.get("resume_id")
    resume_analysis = None
    connection = db()
    if personalized and resume_id:
        resume = connection.execute(
            "SELECT resume_id FROM resumes WHERE resume_id=? AND user_id=?",
            (resume_id, session["user_id"]),
        ).fetchone()
        if not resume:
            connection.close()
            return api_error("Resume not found.", 404)
        resume_analysis = resume_analysis_for(resume_id, session["user_id"])
        if not resume_analysis:
            connection.close()
            return api_error("The resume has not been analyzed.", 422)

    question_ids = data.get("question_ids")
    if question_ids:
        if (
            not isinstance(question_ids, list)
            or len(question_ids) != count
            or len(set(question_ids)) != count
        ):
            connection.close()
            return api_error(f"Exactly {count} unique question IDs are required.")
        try:
            question_ids = [int(question_id) for question_id in question_ids]
        except (TypeError, ValueError):
            connection.close()
            return api_error("Question IDs must be integers.")
        if len(set(question_ids)) != count:
            connection.close()
            return api_error(f"Exactly {count} unique question IDs are required.")
        placeholders = ",".join("?" for _ in question_ids)
        questions = connection.execute(
            f"""SELECT * FROM questions WHERE question_id IN ({placeholders})
                AND job_role=? AND domain=? AND category=? AND difficulty=?""",
            tuple(question_ids) + (role, domain, category, difficulty),
        ).fetchall()
        if len(questions) != count:
            connection.close()
            return api_error("Selected questions do not match this interview configuration.", 422)
        question_map = {row["question_id"]: row for row in questions}
        questions = [question_map[question_id] for question_id in question_ids]
    else:
        try:
            if personalized:
                generated = generate_personalized_questions(
                    connection, resume_analysis, role, domain, category,
                    difficulty, count=count, resume_id=resume_id,
                )
            else:
                generated = get_questions(
                    connection, role, domain, category, difficulty, count=count
                )
        except QuestionGenerationError as error:
            connection.close()
            return api_error(str(error), 422)
        questions = [
            connection.execute(
                "SELECT * FROM questions WHERE question_id=?", (item["question_id"],)
            ).fetchone()
            for item in generated["questions"]
        ]

    if len(questions) != count:
        connection.close()
        return api_error(f"Unable to prepare exactly {count} questions.", 422)
    cursor = connection.execute(
        """INSERT INTO interviews(
               user_id,job_role,domain,category,difficulty,date,status,
               resume_id,interview_type,question_count,duration_minutes)
           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (
            session["user_id"], role, domain, category, difficulty, now(),
            "in_progress", resume_id, category, count, duration,
        ),
    )
    interview_id = cursor.lastrowid
    connection.executemany(
        "INSERT INTO interview_questions(interview_id,question_id,position) VALUES(?,?,?)",
        [(interview_id, q["question_id"], position) for position, q in enumerate(questions, 1)],
    )
    connection.commit()
    connection.close()
    return api_ok({
        "interview_id": interview_id,
        "redirect": f"/interview/{interview_id}",
        "question_count": count,
    }, 201)


@app.post("/api/generate-questions")
@login_required
def generate_questions():
    data = request.get_json(silent=True) or {}
    count = data.get("count", 5)
    if count != 5:
        return api_error("Exactly five questions must be generated.")
    try:
        role, domain, category, difficulty = normalize_config(
            data.get("job_role"), data.get("domain"),
            data.get("category"), data.get("difficulty"),
        )
        result = get_questions(
            app.config["DATABASE"], role, domain, category, difficulty,
            count=5, use_llm=True,
        )
    except QuestionGenerationError as error:
        return api_error(str(error), 422)
    except sqlite3.Error:
        return api_error("The question database could not be accessed.", 500)
    return api_ok({
        "success": True,
        "generation_method": result["generation_method"],
        "questions": result["questions"],
    })


@app.post("/api/generate-personalized-questions")
@login_required
def generate_personalized_questions_api():
    data = request.get_json(silent=True) or {}
    count = data.get("count", 5)
    if not isinstance(count, int) or count < 1 or count > 10:
        return api_error("Question count must be between 1 and 10.")
    try:
        role, domain, interview_type, difficulty = normalize_personalized_config(
            data.get("job_role"), data.get("domain"),
            data.get("interview_type"), data.get("difficulty"),
        )
    except QuestionGenerationError as error:
        return api_error(str(error))

    resume_id = data.get("resume_id")
    resume_analysis = None
    if resume_id:
        connection = db()
        resume = connection.execute(
            "SELECT resume_id FROM resumes WHERE resume_id=? AND user_id=?",
            (resume_id, session["user_id"]),
        ).fetchone()
        connection.close()
        if not resume:
            return api_error("Resume not found.", 404)
        resume_analysis = resume_analysis_for(resume_id, session["user_id"])
        if not resume_analysis:
            return api_error("The resume has not been analyzed.", 422)
    try:
        result = generate_personalized_questions(
            app.config["DATABASE"], resume_analysis, role, domain,
            interview_type, difficulty, count=count,
            resume_id=resume_id, use_llm=True,
        )
    except QuestionGenerationError as error:
        return api_error(str(error), 422)
    except sqlite3.Error:
        return api_error("The question database could not be accessed.", 500)
    return api_ok({
        "success": True,
        "generation_method": result["generation_method"],
        "sources": result["sources"],
        "warning": result["warning"],
        "questions": result["questions"],
    })


@app.post("/api/answer")
@login_required
def answer():
    data = request.get_json(silent=True) or {}
    interview_id = data.get("interview_id")
    question_id = data.get("question_id")
    answer_text = (data.get("answer") or "").strip()
    if not answer_text:
        return api_error("Answer cannot be empty.")
    connection = db()
    interview = connection.execute(
        "SELECT * FROM interviews WHERE interview_id=? AND user_id=? AND status='in_progress'",
        (interview_id, session["user_id"]),
    ).fetchone()
    link = connection.execute(
        "SELECT 1 FROM interview_questions WHERE interview_id=? AND question_id=?", (interview_id, question_id)
    ).fetchone()
    question = connection.execute("SELECT * FROM questions WHERE question_id=?", (question_id,)).fetchone()
    if not interview or not link or not question:
        connection.close()
        return api_error("Invalid interview or question.", 404)
    scores = evaluate(answer_text, question["keywords"], question["evaluation_guidance"])
    suggestions = feedback_for(
        answer_text, scores, question["keywords"], question["evaluation_guidance"]
    )
    try:
        cursor = connection.execute(
            "INSERT INTO responses(interview_id,question_id,answer_text,input_type,submitted_at) VALUES(?,?,?,?,?)",
            (interview_id, question_id, answer_text, "text", now()),
        )
        connection.execute(
            "INSERT INTO feedback(response_id,relevance_score,clarity_score,completeness_score,suggestions) VALUES(?,?,?,?,?)",
            (cursor.lastrowid, scores["relevance"], scores["clarity"], scores["completeness"], suggestions),
        )
        connection.commit()
    except sqlite3.IntegrityError:
        connection.close()
        return api_error("This answer has already been submitted.", 409)
    connection.close()
    return api_ok({"scores": scores, "feedback": suggestions})


@app.post("/api/interview/answer")
@login_required
def interview_answer():
    return answer()


@app.get("/api/interview/questions")
@login_required
def interview_questions():
    interview_id = request.args.get("interview_id", type=int)
    if not interview_id:
        return api_error("An interview ID is required.")
    connection = db()
    interview = connection.execute(
        "SELECT interview_id FROM interviews WHERE interview_id=? AND user_id=?",
        (interview_id, session["user_id"]),
    ).fetchone()
    if not interview:
        connection.close()
        return api_error("Interview not found.", 404)
    rows = connection.execute(
        """SELECT q.question_id,q.question_text,q.domain,q.category,q.difficulty,
                  q.keywords,q.evaluation_guidance,gq.source,gq.generation_method,
                  gq.topic,gq.question_type
           FROM interview_questions iq
           JOIN questions q ON q.question_id=iq.question_id
           LEFT JOIN generated_questions gq ON gq.question_id=q.question_id
           WHERE iq.interview_id=? ORDER BY iq.position""",
        (interview_id,),
    ).fetchall()
    connection.close()
    return api_ok({"questions": [dict(row) for row in rows]})


@app.post("/api/generate-followup")
@login_required
def generate_followup():
    data = request.get_json(silent=True) or {}
    interview_id = data.get("interview_id")
    question_id = data.get("question_id")
    previous_answer = (data.get("answer") or "").strip()
    if not interview_id or not question_id or not previous_answer:
        return api_error("Interview, question and answer are required.")
    connection = db()
    interview = connection.execute(
        "SELECT * FROM interviews WHERE interview_id=? AND user_id=?",
        (interview_id, session["user_id"]),
    ).fetchone()
    if not interview:
        connection.close()
        return api_error("Interview not found.", 404)
    followup_count = connection.execute(
        "SELECT COUNT(*) FROM interview_followups WHERE interview_id=?",
        (interview_id,),
    ).fetchone()[0]
    max_followups = int(os.environ.get("MAX_FOLLOWUPS", "2"))
    if followup_count >= max_followups:
        connection.close()
        return api_ok({"followup": None, "reason": "Maximum follow-ups reached."})

    previous = connection.execute(
        """SELECT q.question_id,q.question_text,q.domain,q.category,q.difficulty,
                  q.keywords,q.evaluation_guidance,gq.topic,gq.source
           FROM questions q
           LEFT JOIN generated_questions gq ON gq.question_id=q.question_id
           WHERE q.question_id=?""",
        (question_id,),
    ).fetchone()
    link = connection.execute(
        "SELECT 1 FROM interview_questions WHERE interview_id=? AND question_id=?",
        (interview_id, question_id),
    ).fetchone()
    if not previous or not link:
        connection.close()
        return api_error("Previous interview question not found.", 404)

    resume_analysis = None
    if interview["resume_id"]:
        resume_analysis = resume_analysis_for(
            interview["resume_id"], session["user_id"]
        )
    try:
        followup = generate_followup_question(
            {
                "question": previous["question_text"],
                "domain": previous["domain"],
                "expected_keywords": [
                    word for word in previous["keywords"].split() if word
                ],
                "topic": previous["topic"] or previous["domain"],
            },
            previous_answer,
            resume_analysis,
            interview["job_role"],
            interview["domain"],
            interview["interview_type"],
            interview["difficulty"],
        )
    except QuestionGenerationError as error:
        connection.close()
        return api_error(str(error), 422)

    existing_texts = {
        " ".join(row["question_text"].lower().split())
        for row in connection.execute(
            """SELECT q.question_text FROM interview_questions iq
               JOIN questions q ON q.question_id=iq.question_id
               WHERE iq.interview_id=?""",
            (interview_id,),
        ).fetchall()
    }
    normalized = " ".join(followup["question"].lower().split())
    if normalized in existing_texts:
        connection.close()
        return api_ok({"followup": None, "reason": "A unique follow-up could not be generated."})

    saved = save_generated_questions(
        connection, [followup], resume_id=interview["resume_id"]
    )[0]
    position = connection.execute(
        "SELECT COALESCE(MAX(position),0)+1 FROM interview_questions WHERE interview_id=?",
        (interview_id,),
    ).fetchone()[0]
    connection.execute(
        "INSERT INTO interview_questions(interview_id,question_id,position) VALUES(?,?,?)",
        (interview_id, saved["question_id"], position),
    )
    connection.execute(
        """INSERT INTO interview_followups(
               interview_id,previous_question_id,previous_answer,
               followup_question_id,difficulty,created_at)
           VALUES(?,?,?,?,?,?)""",
        (
            interview_id, question_id, previous_answer,
            saved["question_id"], followup["difficulty"], now(),
        ),
    )
    connection.execute(
        """UPDATE interviews SET question_count=COALESCE(question_count,5)+1
           WHERE interview_id=?""",
        (interview_id,),
    )
    connection.commit()
    connection.close()
    return api_ok({
        "followup": {
            "question_id": saved["question_id"],
            "question": saved["question"],
            "domain": saved["domain"],
            "category": saved["category"],
            "difficulty": saved["difficulty"],
            "expected_keywords": saved["expected_keywords"],
            "evaluation_guidance": saved["evaluation_guidance"],
            "source": saved["source"],
            "generation_method": saved["generation_method"],
            "topic": saved["topic"],
            "question_type": saved["question_type"],
        },
    })


@app.post("/api/finish")
@login_required
def finish():
    data = request.get_json(silent=True) or {}
    interview_id = data.get("interview_id")
    connection = db()
    interview = connection.execute(
        "SELECT * FROM interviews WHERE interview_id=? AND user_id=?", (interview_id, session["user_id"])
    ).fetchone()
    if not interview:
        connection.close()
        return api_error("Interview not found.", 404)
    count = connection.execute(
        "SELECT COUNT(*) FROM responses WHERE interview_id=?", (interview_id,)
    ).fetchone()[0]
    required_count = interview["question_count"] or 5
    if count < required_count:
        connection.close()
        return api_error(
            f"Answer all {required_count} questions before finishing.", 400
        )
    average = connection.execute(
        """SELECT AVG((f.relevance_score+f.clarity_score+f.completeness_score)/3)
           FROM responses r JOIN feedback f ON f.response_id=r.response_id WHERE r.interview_id=?""",
        (interview_id,),
    ).fetchone()[0]
    connection.execute(
        "INSERT INTO performance_records(interview_id,total_score,completed_at) VALUES(?,?,?)",
        (interview_id, round(average, 1), now()),
    )
    connection.execute("UPDATE interviews SET status='completed' WHERE interview_id=?", (interview_id,))
    connection.commit()
    connection.close()
    return api_ok({"total_score": round(average, 1), "redirect": f"/report/{interview_id}"})


@app.get("/api/history")
@login_required
def history():
    connection = db()
    rows = connection.execute(
        """SELECT i.*, pr.total_score FROM interviews i LEFT JOIN performance_records pr
           ON pr.interview_id=i.interview_id WHERE i.user_id=? ORDER BY i.date DESC""",
        (session["user_id"],),
    ).fetchall()
    connection.close()
    return api_ok({"history": [dict(r) for r in rows]})


@app.get("/api/history/<int:interview_id>")
@login_required
def history_detail(interview_id):
    report = interview_report(interview_id, session["user_id"])
    if not report:
        return api_error("Interview not found.", 404)
    return api_ok({"report": report})


@app.get("/api/questions")
@login_required
def questions():
    connection = db()
    rows = connection.execute(
        """SELECT question_id,job_role,domain,category,difficulty,question_text,
                  keywords,evaluation_guidance,generation_method
           FROM questions ORDER BY question_id"""
    ).fetchall()
    connection.close()
    return api_ok({"questions": [dict(r) for r in rows]})


@app.get("/api/analytics")
@login_required
def analytics():
    connection = db()
    rows = connection.execute(
        """SELECT i.interview_id,i.date,i.domain,pr.total_score,
                  AVG(f.relevance_score) relevance,AVG(f.clarity_score) clarity,
                  AVG(f.completeness_score) completeness
           FROM interviews i JOIN performance_records pr ON pr.interview_id=i.interview_id
           JOIN responses r ON r.interview_id=i.interview_id
           JOIN feedback f ON f.response_id=r.response_id
           WHERE i.user_id=? GROUP BY i.interview_id ORDER BY i.date""",
        (session["user_id"],),
    ).fetchall()
    connection.close()
    return api_ok({"analytics": [dict(r) for r in rows]})


@app.get("/api/admin/users")
@admin_required
def admin_users():
    connection = db()
    rows = connection.execute(
        """SELECT u.user_id,u.name,u.email,u.preferred_role,u.is_admin,
                  COUNT(i.interview_id) interview_count
           FROM users u LEFT JOIN interviews i ON i.user_id=u.user_id GROUP BY u.user_id ORDER BY u.user_id"""
    ).fetchall()
    connection.close()
    return api_ok({"users": [dict(r) for r in rows]})


@app.get("/api/admin/questions")
@admin_required
def admin_questions():
    connection = db()
    rows = connection.execute("SELECT * FROM questions ORDER BY question_id").fetchall()
    connection.close()
    return api_ok({"questions": [dict(r) for r in rows]})


@app.post("/api/admin/questions")
@admin_required
def admin_question_create():
    data = request.get_json(silent=True) or {}
    fields = ["job_role", "domain", "category", "difficulty", "question_text", "keywords"]
    if any(not str(data.get(field) or "").strip() for field in fields):
        return api_error("All question fields are required.")
    connection = db()
    cursor = connection.execute(
        "INSERT INTO questions(job_role,domain,category,difficulty,question_text,keywords) VALUES(?,?,?,?,?,?)",
        tuple(data[f].strip() for f in fields),
    )
    connection.commit()
    connection.close()
    return api_ok({"question_id": cursor.lastrowid}, 201)


@app.put("/api/admin/questions/<int:question_id>")
@admin_required
def admin_question_update(question_id):
    data = request.get_json(silent=True) or {}
    fields = ["job_role", "domain", "category", "difficulty", "question_text", "keywords"]
    if any(not str(data.get(field) or "").strip() for field in fields):
        return api_error("All question fields are required.")
    connection = db()
    connection.execute(
        "UPDATE questions SET job_role=?,domain=?,category=?,difficulty=?,question_text=?,keywords=? WHERE question_id=?",
        tuple(data[f].strip() for f in fields) + (question_id,),
    )
    connection.commit()
    connection.close()
    return api_ok({"message": "Question updated."})


@app.delete("/api/admin/questions/<int:question_id>")
@admin_required
def admin_question_delete(question_id):
    connection = db()
    connection.execute("DELETE FROM questions WHERE question_id=?", (question_id,))
    connection.commit()
    connection.close()
    return api_ok({"message": "Question deleted."})


@app.get("/api/admin/reports")
@admin_required
def admin_reports():
    connection = db()
    result = {
        "users": connection.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "interviews": connection.execute("SELECT COUNT(*) FROM interviews").fetchone()[0],
        "completed": connection.execute("SELECT COUNT(*) FROM performance_records").fetchone()[0],
        "questions": connection.execute("SELECT COUNT(*) FROM questions").fetchone()[0],
        "average": connection.execute("SELECT COALESCE(AVG(total_score),0) FROM performance_records").fetchone()[0],
    }
    connection.close()
    return api_ok({"reports": result})


if __name__ == "__main__":
    init_db(app.config["DATABASE"])
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=os.environ.get("FLASK_DEBUG") == "1")
