# InterviewAI

A complete Flask + SQLite mock interview system with rule-based answer evaluation, real interview history, analytics and administrator management.

## Run locally

```powershell
cd "D:\ai interview"
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r others\requirements.txt
py backend\app.py
```

Open `http://127.0.0.1:5000`.

The SQLite database and resume tables are created automatically at `backend/database/mockinterview.db`. Copy `others/.env.example` to `backend/.env` and set a long random `SECRET_KEY` for production use.

## Create an administrator

```powershell
py backend\create_admin.py admin@example.com "strong-password" --name "Administrator"
```

## Run tests

```powershell
py -m pytest -q others\tests
```

## Evaluation

The evaluator uses keyword stemming and matching for relevance, sentence/filler analysis for clarity, and answer length for completeness. It is a deterministic rule-based engine, not a trained machine-learning model or LLM.

## Question generation

The backend uses a three-level engine:

1. A seeded SQLite bank with 306 domain-specific questions.
2. Deterministic topic/template generation when exact bank coverage is insufficient.
3. Optional OpenAI-compatible JSON generation when `LLM_API_KEY` is configured.

The generator always returns exactly five unique questions matching the selected role, domain, category and difficulty. LLM failures automatically fall back to template generation. Set `LLM_API_KEY`, `LLM_MODEL`, and optionally `LLM_API_URL` in `.env` to enable AI generation.

## Resume-based interviews

Candidates can upload PDF, DOCX or TXT resumes from the dashboard. The server extracts text, analyzes skills/projects/experience without inventing missing information, stores the resume under `backend/uploads/resumes`, and uses the analysis for personalized questions.

The personalized engine prioritizes:

1. Resume-based LLM questions when `LLM_API_KEY` is configured.
2. Resume-based Python template questions.
3. Job-role-based Python questions.
4. Curated SQLite question-bank questions.

The full workflow works without an API key. Set `LLM_API_KEY` only when optional AI generation is desired. `LLM_PROVIDER`, `LLM_MODEL`, and `LLM_API_URL` control the provider.

Resume upload limits and adaptive follow-up limits are configurable:

```text
UPLOAD_FOLDER=uploads/resumes
MAX_RESUME_SIZE=5242880
MAX_FOLLOWUPS=2
```

## Main routes

- `/` landing page
- `/register`, `/login`
- `/dashboard`, `/interview/setup`, `/history`, `/analytics`, `/profile`
- `/admin`, `/admin/users`, `/admin/questions`, `/admin/reports`

API endpoints are exposed under `/api`, including authentication, interview lifecycle, history, analytics and protected administrator operations.

Resume and personalization endpoints include:

- `POST /api/resume/upload`
- `GET /api/resume`
- `GET /api/resume/analysis`
- `POST /api/resume/analyze`
- `POST /api/generate-personalized-questions`
- `POST /api/generate-followup`
- `GET /api/interview/questions`
- `POST /api/interview/answer`
