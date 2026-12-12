import sqlite3
from pathlib import Path

from question_generator import build_question_bank


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    preferred_role TEXT DEFAULT '',
    is_admin INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS interviews (
    interview_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    job_role TEXT NOT NULL,
    domain TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Technical Interview',
    difficulty TEXT NOT NULL,
    date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'in_progress',
    resume_id INTEGER,
    interview_type TEXT NOT NULL DEFAULT 'Technical',
    question_count INTEGER NOT NULL DEFAULT 5,
    duration_minutes INTEGER NOT NULL DEFAULT 20,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS questions (
    question_id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_role TEXT NOT NULL,
    domain TEXT NOT NULL,
    category TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    question_text TEXT NOT NULL,
    keywords TEXT NOT NULL DEFAULT '',
    evaluation_guidance TEXT NOT NULL DEFAULT '',
    generation_method TEXT NOT NULL DEFAULT 'database'
);
CREATE TABLE IF NOT EXISTS interview_questions (
    interview_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    position INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (interview_id, question_id),
    FOREIGN KEY (interview_id) REFERENCES interviews(interview_id) ON DELETE CASCADE,
    FOREIGN KEY (question_id) REFERENCES questions(question_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS responses (
    response_id INTEGER PRIMARY KEY AUTOINCREMENT,
    interview_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    answer_text TEXT NOT NULL,
    input_type TEXT NOT NULL DEFAULT 'text',
    submitted_at TEXT NOT NULL,
    UNIQUE(interview_id, question_id),
    FOREIGN KEY (interview_id) REFERENCES interviews(interview_id) ON DELETE CASCADE,
    FOREIGN KEY (question_id) REFERENCES questions(question_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS feedback (
    feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
    response_id INTEGER UNIQUE NOT NULL,
    relevance_score REAL NOT NULL,
    clarity_score REAL NOT NULL,
    completeness_score REAL NOT NULL,
    suggestions TEXT NOT NULL,
    FOREIGN KEY (response_id) REFERENCES responses(response_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS performance_records (
    record_id INTEGER PRIMARY KEY AUTOINCREMENT,
    interview_id INTEGER UNIQUE NOT NULL,
    total_score REAL NOT NULL,
    completed_at TEXT NOT NULL,
    FOREIGN KEY (interview_id) REFERENCES interviews(interview_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS resumes (
    resume_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    original_name TEXT NOT NULL,
    stored_name TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    file_type TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    uploaded_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'uploaded',
    is_current INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS resume_analysis (
    analysis_id INTEGER PRIMARY KEY AUTOINCREMENT,
    resume_id INTEGER UNIQUE NOT NULL,
    user_id INTEGER NOT NULL,
    analysis_json TEXT NOT NULL,
    analyzed_at TEXT NOT NULL,
    FOREIGN KEY (resume_id) REFERENCES resumes(resume_id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS generated_questions (
    generated_question_id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER UNIQUE NOT NULL,
    resume_id INTEGER,
    source TEXT NOT NULL,
    generation_method TEXT NOT NULL,
    topic TEXT NOT NULL DEFAULT '',
    question_type TEXT NOT NULL DEFAULT 'Main',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (question_id) REFERENCES questions(question_id) ON DELETE CASCADE,
    FOREIGN KEY (resume_id) REFERENCES resumes(resume_id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS interview_followups (
    followup_id INTEGER PRIMARY KEY AUTOINCREMENT,
    interview_id INTEGER NOT NULL,
    previous_question_id INTEGER NOT NULL,
    previous_answer TEXT NOT NULL,
    followup_question_id INTEGER NOT NULL,
    difficulty TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (interview_id) REFERENCES interviews(interview_id) ON DELETE CASCADE,
    FOREIGN KEY (previous_question_id) REFERENCES questions(question_id) ON DELETE CASCADE,
    FOREIGN KEY (followup_question_id) REFERENCES questions(question_id) ON DELETE CASCADE
);
"""


QUESTIONS = [
    ("Software Developer", "Python", "Technical Interview", "Beginner", "Explain the difference between a list and a tuple in Python.", "list tuple mutable immutable sequence"),
    ("Software Developer", "Python", "Technical Interview", "Beginner", "What is a Python function and why do we use it?", "function def parameter argument return"),
    ("Software Developer", "Python", "Technical Interview", "Beginner", "How do loops help when processing repeated data?", "loop for while iteration repeat"),
    ("Software Developer", "Python", "Technical Interview", "Intermediate", "How would you handle exceptions in Python?", "try except finally exception error"),
    ("Software Developer", "Python", "Technical Interview", "Advanced", "Explain Python decorators and give a practical use case.", "decorator function wrapper higher-order closure"),
    ("Python Developer", "Python", "Technical Interview", "Beginner", "What are Python dictionaries and when would you use one?", "dictionary key value hash mapping"),
    ("Python Developer", "Python", "Technical Interview", "Intermediate", "What is the difference between a shallow copy and a deep copy?", "copy shallow deep nested object reference"),
    ("Python Developer", "Python", "Technical Interview", "Advanced", "Explain generators and the yield keyword.", "generator yield iterator lazy memory"),
    ("Data Analyst", "SQL", "Technical Interview", "Beginner", "What is the difference between WHERE and HAVING?", "where having group aggregate filter"),
    ("Data Analyst", "SQL", "Technical Interview", "Intermediate", "Explain INNER JOIN and LEFT JOIN with an example.", "join inner left rows matching table"),
    ("Data Analyst", "SQL", "Technical Interview", "Advanced", "How would you optimize a slow SQL query?", "index explain plan query optimization select"),
    ("Data Scientist", "Machine Learning", "Technical Interview", "Beginner", "What is supervised learning?", "supervised labeled training target prediction"),
    ("Data Scientist", "Machine Learning", "Technical Interview", "Intermediate", "Explain overfitting and two ways to prevent it.", "overfitting training validation regularization cross-validation"),
    ("Data Scientist", "Machine Learning", "Technical Interview", "Advanced", "Compare bagging and boosting.", "bagging boosting ensemble variance bias"),
    ("Machine Learning Engineer", "Machine Learning", "Technical Interview", "Beginner", "What is a confusion matrix?", "confusion matrix true false positive negative"),
    ("Machine Learning Engineer", "Machine Learning", "Technical Interview", "Intermediate", "Explain the bias-variance tradeoff.", "bias variance tradeoff underfitting overfitting"),
    ("Machine Learning Engineer", "Machine Learning", "Technical Interview", "Advanced", "How would you deploy and monitor a machine learning model?", "deploy api monitoring drift latency version"),
    ("Frontend Developer", "HTML/CSS/JavaScript", "Technical Interview", "Beginner", "What is the difference between var, let and const?", "var let const scope hoisting reassignment"),
    ("Frontend Developer", "HTML/CSS/JavaScript", "Technical Interview", "Intermediate", "Explain event bubbling and event delegation.", "event bubbling propagation delegation target"),
    ("Frontend Developer", "React", "Technical Interview", "Advanced", "How do React hooks manage state and side effects?", "hook state effect dependency render"),
    ("Backend Developer", "Node.js", "Technical Interview", "Beginner", "What is the Node.js event loop?", "event loop asynchronous callback non-blocking"),
    ("Backend Developer", "Node.js", "Technical Interview", "Intermediate", "How do middleware and routing work in Express?", "middleware express request response next routing"),
    ("Backend Developer", "DBMS", "Technical Interview", "Advanced", "Explain database transactions and ACID properties.", "transaction acid atomic consistency isolation durability"),
    ("Full Stack Developer", "Data Structures", "Technical Interview", "Beginner", "What is a stack and where is it used?", "stack lifo push pop function call"),
    ("Full Stack Developer", "Algorithms", "Technical Interview", "Intermediate", "Explain binary search and its time complexity.", "binary search sorted log n divide"),
    ("Full Stack Developer", "Algorithms", "Technical Interview", "Advanced", "Compare breadth-first and depth-first search.", "breadth depth first search queue stack graph"),
    ("Database Administrator", "DBMS", "Technical Interview", "Beginner", "What is normalization?", "normalization redundant dependency table"),
    ("Database Administrator", "DBMS", "Technical Interview", "Intermediate", "Explain database indexes and their tradeoffs.", "index lookup faster write storage"),
    ("Database Administrator", "DBMS", "Technical Interview", "Advanced", "How would you recover a database after a failure?", "backup restore recovery transaction log"),
    ("DevOps Engineer", "Operating Systems", "Technical Interview", "Beginner", "What is a process and a thread?", "process thread memory execution concurrency"),
    ("DevOps Engineer", "Operating Systems", "Technical Interview", "Intermediate", "Explain containerization and how it differs from a virtual machine.", "container image namespace process vm operating system"),
    ("DevOps Engineer", "Operating Systems", "Technical Interview", "Advanced", "How would you design a reliable CI/CD pipeline?", "ci cd pipeline build test deploy rollback"),
    ("Cybersecurity Analyst", "Computer Networks", "Technical Interview", "Beginner", "What is the difference between HTTP and HTTPS?", "http https encryption tls certificate"),
    ("Cybersecurity Analyst", "Computer Networks", "Technical Interview", "Intermediate", "Explain a man-in-the-middle attack.", "man-in-the-middle interception encryption certificate"),
    ("Cybersecurity Analyst", "Computer Networks", "Technical Interview", "Advanced", "How would you investigate a suspected security breach?", "logs incident response evidence containment forensic"),
    ("Software Developer", "Human Resources", "HR Interview", "Beginner", "Tell me about yourself.", "experience education skills goals strength"),
    ("Software Developer", "Communication Skills", "Behavioural Interview", "Intermediate", "Describe a challenge you faced and how you handled it.", "challenge situation task action result learn"),
    ("Software Developer", "Communication Skills", "Behavioural Interview", "Advanced", "Tell me about a time you disagreed with a teammate.", "disagreement communication listening collaboration resolution"),
]


def connect_db(database):
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db(database):
    Path(database).parent.mkdir(parents=True, exist_ok=True)
    connection = connect_db(database)
    try:
        connection.executescript(SCHEMA)
        interview_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(interviews)").fetchall()
        }
        migration_columns = {
            "resume_id": "INTEGER",
            "interview_type": "TEXT NOT NULL DEFAULT 'Technical'",
            "question_count": "INTEGER NOT NULL DEFAULT 5",
            "duration_minutes": "INTEGER NOT NULL DEFAULT 20",
        }
        for column, definition in migration_columns.items():
            if column not in interview_columns:
                connection.execute(
                    f"ALTER TABLE interviews ADD COLUMN {column} {definition}"
                )
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(questions)").fetchall()}
        if "evaluation_guidance" not in columns:
            connection.execute(
                "ALTER TABLE questions ADD COLUMN evaluation_guidance TEXT NOT NULL DEFAULT ''"
            )
        if "generation_method" not in columns:
            connection.execute(
                "ALTER TABLE questions ADD COLUMN generation_method TEXT NOT NULL DEFAULT 'database'"
            )
        connection.execute(
            "UPDATE questions SET evaluation_guidance=? WHERE evaluation_guidance=''",
            ("Define the concept, explain its purpose, and provide a relevant example.",),
        )
        connection.execute(
            "UPDATE questions SET generation_method='database' WHERE generation_method=''"
        )
        bank = build_question_bank()
        for item in bank:
            exists = connection.execute(
                """SELECT 1 FROM questions
                   WHERE job_role=? AND domain=? AND category=? AND difficulty=? AND question_text=?""",
                (
                    item["job_role"], item["domain"], item["category"],
                    item["difficulty"], item["question"],
                ),
            ).fetchone()
            if not exists:
                connection.execute(
                    """INSERT INTO questions(job_role,domain,category,difficulty,question_text,
                       keywords,evaluation_guidance,generation_method)
                       VALUES(?,?,?,?,?,?,?,?)""",
                    (
                        item["job_role"], item["domain"], item["category"],
                        item["difficulty"], item["question"],
                        " ".join(item["expected_keywords"]),
                        item["evaluation_guidance"], item["generation_method"],
                    ),
                )
        connection.commit()
    finally:
        connection.close()
