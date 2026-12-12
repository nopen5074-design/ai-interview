import sqlite3
import tempfile
import io
import sys
from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app import app
from db import init_db
import question_generator


@pytest.fixture
def client():
    temp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    temp.close()
    app.config.update(TESTING=True, DATABASE=temp.name, SECRET_KEY="test")
    upload_dir = tempfile.TemporaryDirectory()
    app.config.update(UPLOAD_FOLDER=upload_dir.name, MAX_RESUME_SIZE=5*1024*1024)
    app._initialized = False
    init_db(temp.name)
    with app.test_client() as test_client:
        yield test_client
    upload_dir.cleanup()


def register(client, email="candidate@example.com"):
    return client.post("/api/register", json={
        "name": "Test Candidate", "email": email, "password": "password123",
        "confirm_password": "password123",
    })


def test_registration_login_and_duplicate(client):
    assert register(client).status_code == 201
    assert register(client).status_code == 409
    client.post("/api/logout", json={})
    assert client.post("/api/login", json={"email":"candidate@example.com","password":"password123"}).status_code == 200
    assert client.post("/api/login", json={"email":"candidate@example.com","password":"wrong"}).status_code == 401


def test_protected_route_and_interview_workflow(client):
    assert client.get("/dashboard").status_code == 302
    register(client)
    setup = client.post("/api/start", json={
        "job_role":"Software Developer","domain":"Python","category":"Technical Interview","difficulty":"Beginner"
    })
    assert setup.status_code == 201
    interview_id = setup.get_json()["interview_id"]
    history = client.get("/api/history")
    assert history.status_code == 200
    assert history.get_json()["history"][0]["interview_id"] == interview_id
    for question in client.get(f"/api/history/{interview_id}").get_json()["report"]["questions"]:
        result = client.post("/api/answer", json={
            "interview_id":interview_id, "question_id":question["question_id"],
            "answer":"A list is mutable and a tuple is immutable. Lists can change, tuples cannot."
        })
        assert result.status_code == 200
    finish = client.post("/api/finish", json={"interview_id":interview_id})
    assert finish.status_code == 200
    assert finish.get_json()["total_score"] >= 0


def test_empty_answer_and_admin_authorization(client):
    register(client)
    setup = client.post("/api/start", json={
        "job_role":"Software Developer","domain":"Python","category":"Technical Interview","difficulty":"Beginner"
    })
    interview_id = setup.get_json()["interview_id"]
    question_id = client.get(f"/api/history/{interview_id}").get_json()["report"]["questions"][0]["question_id"]
    assert client.post("/api/answer", json={"interview_id":interview_id,"question_id":question_id,"answer":" "}).status_code == 400
    assert client.get("/api/admin/users").status_code == 403


def test_admin_question_management(client):
    connection = sqlite3.connect(app.config["DATABASE"])
    connection.execute(
        "INSERT INTO users(name,email,password_hash,is_admin) VALUES(?,?,?,1)",
        ("Admin","admin@example.com",generate_password_hash("password123")),
    )
    connection.commit()
    connection.close()
    client.post("/api/login", json={"email":"admin@example.com","password":"password123"})
    created = client.post("/api/admin/questions", json={
        "job_role":"Software Developer","domain":"Python","category":"Technical Interview",
        "difficulty":"Beginner","question_text":"What is a module?","keywords":"module import file"
    })
    assert created.status_code == 201
    question_id = created.get_json()["question_id"]
    assert client.put(f"/api/admin/questions/{question_id}", json={
        "job_role":"Software Developer","domain":"Python","category":"Technical Interview",
        "difficulty":"Beginner","question_text":"What is a Python module?","keywords":"module import file"
    }).status_code == 200
    assert client.delete(f"/api/admin/questions/{question_id}", json={}).status_code == 200


@pytest.mark.parametrize("config", [
    {"job_role":"Python Developer","domain":"Python","category":"Technical","difficulty":"Intermediate"},
    {"job_role":"Java Developer","domain":"Java","category":"Technical","difficulty":"Beginner"},
    {"job_role":"Machine Learning Engineer","domain":"Machine Learning","category":"Technical","difficulty":"Advanced"},
    {"job_role":"Frontend Developer","domain":"React","category":"Technical","difficulty":"Intermediate"},
    {"job_role":"HR Interview","domain":"Behavioural","category":"Behavioural","difficulty":"Beginner"},
])
def test_generation_configurations(client, monkeypatch, config):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    register(client)
    result = client.post("/api/generate-questions", json={**config, "count":5})
    assert result.status_code == 200
    payload = result.get_json()
    assert payload["success"] is True
    assert len(payload["questions"]) == 5
    assert len({q["question"] for q in payload["questions"]}) == 5
    assert all(q["expected_keywords"] for q in payload["questions"])
    assert all(q["evaluation_guidance"] for q in payload["questions"])
    assert all(q["difficulty"] == config["difficulty"] for q in payload["questions"])


def test_question_bank_and_dynamic_fallback(client, monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    connection = sqlite3.connect(app.config["DATABASE"])
    assert connection.execute("SELECT COUNT(*) FROM questions").fetchone()[0] >= 300
    connection.close()
    register(client)
    result = client.post("/api/generate-questions", json={
        "job_role":"Software Developer","domain":"Java","category":"Technical",
        "difficulty":"Beginner","count":5,
    })
    assert result.status_code == 200
    assert result.get_json()["generation_method"] == "dynamic"
    assert len(result.get_json()["questions"]) == 5


def test_llm_failure_falls_back_to_dynamic(client, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    def fail(*args, **kwargs):
        raise question_generator.QuestionGenerationError("LLM unavailable")
    monkeypatch.setattr(question_generator, "generate_llm_questions", fail)
    result = question_generator.get_questions(
        app.config["DATABASE"], "Software Developer", "Java",
        "Technical", "Beginner", count=5, use_llm=True,
    )
    assert result["generation_method"] == "dynamic"
    assert len(result["questions"]) == 5


def create_pdf():
    text = "Jane Doe\nTECHNICAL SKILLS\nPython, Flask, SQLite, React\nPROJECTS\nAI Mock Interview System - Automated interview platform using Python and Flask\nEXPERIENCE\nSoftware Intern - Acme"
    stream = f"BT /F1 12 Tf 72 720 Td ({text.replace(chr(10), ') Tj 0 -20 Td (')}) Tj ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(stream.encode())} >>\nstream\n{stream}\nendstream",
    ]
    pdf = "%PDF-1.4\n"
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(pdf.encode()))
        pdf += f"{index} 0 obj\n{obj}\nendobj\n"
    xref = len(pdf.encode())
    pdf += "xref\n0 6\n0000000000 65535 f \n"
    for offset in offsets[1:]:
        pdf += f"{offset:010d} 00000 n \n"
    pdf += f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF"
    return pdf.encode("latin-1")


def test_resume_upload_analysis_and_personalized_interview(client, monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    register(client)
    upload = client.post("/api/resume/upload", data={
        "resume": (io.BytesIO(create_pdf()), "resume.pdf"),
    }, content_type="multipart/form-data")
    assert upload.status_code == 201
    resume = upload.get_json()["resume"]
    analysis = upload.get_json()["analysis"]
    assert "Python" in analysis["skills"]
    assert analysis["projects"]
    assert "AI Mock Interview System" in analysis["projects"][0]["name"]

    generated = client.post("/api/generate-personalized-questions", json={
        "job_role":"Python Developer","domain":"Python","interview_type":"Resume-Based",
        "difficulty":"Intermediate","count":5,"resume_id":resume["resume_id"],
    })
    assert generated.status_code == 200
    payload = generated.get_json()
    assert len(payload["questions"]) == 5
    assert all(q["source"] == "Resume" for q in payload["questions"])
    assert len({q["question"] for q in payload["questions"]}) == 5

    start = client.post("/api/start", json={
        "job_role":"Python Developer","domain":"Python","interview_type":"Resume-Based",
        "difficulty":"Intermediate","count":5,"duration":20,"resume_id":resume["resume_id"],
        "question_ids":[q["question_id"] for q in payload["questions"]],
    })
    assert start.status_code == 201
    interview_id = start.get_json()["interview_id"]
    questions = client.get(
        f"/api/interview/questions?interview_id={interview_id}"
    ).get_json()["questions"]
    assert len(questions) == 5

    first_answer = client.post("/api/interview/answer", json={
        "interview_id":interview_id,
        "question_id":questions[0]["question_id"],
        "answer":"I used Python and Flask to build the project. The project uses SQLite for storage.",
    })
    assert first_answer.status_code == 200
    followup = client.post("/api/generate-followup", json={
        "interview_id":interview_id,
        "question_id":questions[0]["question_id"],
        "answer":"I used Python and Flask to build the project. The project uses SQLite for storage.",
    })
    assert followup.status_code == 200
    assert followup.get_json()["followup"] is not None

    updated = client.get(
        f"/api/interview/questions?interview_id={interview_id}"
    ).get_json()["questions"]
    assert len(updated) == 6
    for question in updated[1:]:
        answer = client.post("/api/interview/answer", json={
            "interview_id":interview_id,
            "question_id":question["question_id"],
            "answer":"I explained the purpose, architecture, technology choices and concrete result.",
        })
        assert answer.status_code == 200
    finish = client.post("/api/finish", json={"interview_id":interview_id})
    assert finish.status_code == 200


def test_resume_validation_and_unauthorized_access(client):
    register(client)
    invalid = client.post("/api/resume/upload", data={
        "resume": (io.BytesIO(b"not a pdf"), "broken.pdf"),
    }, content_type="multipart/form-data")
    assert invalid.status_code == 422
    empty = client.post("/api/resume/upload", data={
        "resume": (io.BytesIO(b""), "empty.txt"),
    }, content_type="multipart/form-data")
    assert empty.status_code == 422

    valid = client.post("/api/resume/upload", data={
        "resume": (io.BytesIO(b"Jane Doe\nSKILLS\nPython"), "resume.txt"),
    }, content_type="multipart/form-data")
    assert valid.status_code == 201
    resume_id = valid.get_json()["resume"]["resume_id"]
    client.post("/api/logout", json={})
    register(client, "other@example.com")
    assert client.post("/api/resume/analyze", json={"resume_id":resume_id}).status_code == 404


def test_missing_resume_uses_job_role_questions(client, monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    register(client)
    result = client.post("/api/generate-personalized-questions", json={
        "job_role":"Custom Backend Role","domain":"Python","interview_type":"Technical",
        "difficulty":"Beginner","count":5,
    })
    assert result.status_code == 200
    payload = result.get_json()
    assert payload["warning"]
    assert len(payload["questions"]) == 5
    assert all(q["source"] == "Job Role" for q in payload["questions"])


def test_resume_llm_failure_falls_back_to_dynamic(client, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setattr(question_generator, "_call_llm_json", lambda prompt: None)
    analysis = {
        "skills":["Python","Flask"],
        "projects":[{
            "name":"Interview Platform",
            "technologies":["Python","Flask"],
            "description":"A web interview platform",
        }],
        "work_experience":[],
        "internships":[],
        "education":[],
        "certifications":[],
        "achievements":[],
    }
    result = question_generator.generate_personalized_questions(
        app.config["DATABASE"], analysis, "Python Developer", "Python",
        "Resume-Based", "Intermediate", count=5, use_llm=True,
    )
    assert result["generation_method"] == "resume_dynamic"
    assert len(result["questions"]) == 5
    assert all(q["source"] == "Resume" for q in result["questions"])
