import hashlib
import json
import os
import re
import sqlite3
import urllib.error
import urllib.request
from pathlib import Path


SUPPORTED_ROLES = [
    "Software Developer", "Python Developer", "Java Developer", "Frontend Developer",
    "Backend Developer", "Full Stack Developer", "Data Analyst", "Data Scientist",
    "Machine Learning Engineer", "AI Engineer", "Database Administrator",
    "DevOps Engineer", "Cybersecurity Analyst", "HR Interview",
    "Software Engineer", "AI/ML Engineer",
]
SUPPORTED_DOMAINS = [
    "Python", "Java", "C Programming", "Data Structures", "Algorithms", "DBMS",
    "Operating Systems", "Computer Networks", "HTML/CSS/JavaScript", "React",
    "Node.js", "Artificial Intelligence", "Machine Learning", "SQL",
    "Data Science", "Human Resources", "Communication Skills",
]
SUPPORTED_CATEGORIES = [
    "Technical Interview", "HR Interview", "Behavioural Interview",
    "Resume-Based", "Mixed",
]
SUPPORTED_DIFFICULTIES = ["Beginner", "Intermediate", "Advanced"]


DOMAIN_TOPICS = {
    "Python": [
        ("Python data types", "data type list tuple dictionary set", "list"),
        ("Python functions", "function parameter argument return scope", "class"),
        ("Exception handling", "try except finally raise exception", "function"),
        ("Decorators", "decorator wrapper function higher-order", "generator"),
        ("Generators", "generator yield iterator lazy memory", "decorator"),
        ("Memory management", "memory reference garbage collector object", "generator"),
    ],
    "Java": [
        ("Java classes and objects", "class object instance constructor", "interface"),
        ("Inheritance", "inheritance extends superclass polymorphism", "composition"),
        ("Interfaces", "interface implementation abstraction contract", "inheritance"),
        ("Collections framework", "collection list set map hash", "array"),
        ("Exception handling", "exception checked unchecked try catch", "collection"),
        ("Multithreading", "thread synchronization lock concurrency", "exception"),
    ],
    "C Programming": [
        ("Pointers", "pointer address dereference memory", "array"),
        ("Memory allocation", "malloc calloc realloc free heap", "pointer"),
        ("Structures", "struct union member data", "array"),
        ("Recursion", "recursion base case stack", "loop"),
        ("File handling", "file fopen fread fwrite stream", "pointer"),
        ("Preprocessor directives", "define include macro conditional", "file"),
    ],
    "Data Structures": [
        ("Arrays", "array index contiguous access", "linked list"),
        ("Linked lists", "linked list node pointer traversal", "array"),
        ("Stacks", "stack lifo push pop", "queue"),
        ("Queues", "queue fifo enqueue dequeue", "stack"),
        ("Trees", "tree node root traversal binary", "graph"),
        ("Hash tables", "hash table key bucket collision", "tree"),
    ],
    "Algorithms": [
        ("Binary search", "binary search sorted logarithmic", "linear search"),
        ("Sorting algorithms", "sort comparison merge quick", "search"),
        ("Greedy algorithms", "greedy local optimal choice", "dynamic programming"),
        ("Dynamic programming", "dynamic programming state memoization", "greedy"),
        ("Graph traversal", "graph breadth depth queue stack", "tree"),
        ("Complexity analysis", "time complexity space complexity big-o", "algorithm"),
    ],
    "DBMS": [
        ("Relational models", "relation table row column key", "normalization"),
        ("Normalization", "normalization functional dependency redundancy", "index"),
        ("Primary and foreign keys", "primary key foreign key constraint", "index"),
        ("Transactions", "transaction acid commit rollback", "normalization"),
        ("Indexes", "index b-tree lookup write", "transaction"),
        ("Concurrency control", "lock isolation serializable deadlock", "transaction"),
    ],
    "Operating Systems": [
        ("Processes", "process program execution memory", "thread"),
        ("Threads", "thread concurrency synchronization", "process"),
        ("CPU scheduling", "scheduler round robin priority", "process"),
        ("Virtual memory", "virtual memory paging page table", "cache"),
        ("Deadlocks", "deadlock mutual exclusion circular wait", "scheduling"),
        ("File systems", "file system inode directory allocation", "memory"),
    ],
    "Computer Networks": [
        ("OSI model", "osi layer protocol encapsulation", "tcp ip"),
        ("TCP and UDP", "tcp udp connection reliability", "ip"),
        ("IP addressing", "ip address subnet mask cidr", "routing"),
        ("Routing", "routing table router shortest path", "ip"),
        ("DNS", "dns resolver domain name cache", "http"),
        ("Network security", "firewall encryption tls authentication", "dns"),
    ],
    "HTML/CSS/JavaScript": [
        ("Semantic HTML", "html semantic accessibility structure", "css"),
        ("CSS layout", "css flexbox grid responsive", "html"),
        ("DOM manipulation", "dom selector event node", "javascript"),
        ("JavaScript closures", "closure scope lexical function", "prototype"),
        ("Promises", "promise asynchronous then catch", "callback"),
        ("Web accessibility", "accessibility aria keyboard contrast", "semantic html"),
    ],
    "React": [
        ("Components", "component props jsx render", "state"),
        ("State management", "state setState reducer context", "props"),
        ("Hooks", "hook useState useEffect dependency", "component"),
        ("Context API", "context provider consumer global", "props"),
        ("React performance", "memoization virtual dom render", "hook"),
        ("Routing", "router route navigation params", "component"),
    ],
    "Node.js": [
        ("Event loop", "event loop callback asynchronous", "thread"),
        ("Modules", "module require import export", "event loop"),
        ("Express middleware", "express middleware request response next", "router"),
        ("Streams", "stream buffer pipe backpressure", "event loop"),
        ("Error handling", "error async try catch middleware", "stream"),
        ("Authentication", "authentication token session jwt", "middleware"),
    ],
    "SQL": [
        ("SELECT queries", "select where order filter", "join"),
        ("Joins", "join inner left outer table", "select"),
        ("Aggregations", "group having count sum average", "join"),
        ("Subqueries", "subquery nested exists", "join"),
        ("Window functions", "window row_number rank partition", "aggregation"),
        ("Query optimization", "index explain plan optimize", "window"),
    ],
    "Artificial Intelligence": [
        ("Intelligent agents", "agent environment percept action", "search"),
        ("Search algorithms", "search heuristic a-star breadth", "agent"),
        ("Knowledge representation", "knowledge representation ontology rule", "search"),
        ("Natural language processing", "nlp tokenization embedding language", "knowledge"),
        ("Expert systems", "expert system rule inference knowledge", "knowledge"),
        ("AI ethics", "ethics bias fairness transparency", "agent"),
    ],
    "Machine Learning": [
        ("Supervised learning", "supervised labeled training prediction", "unsupervised"),
        ("Unsupervised learning", "unsupervised clustering dimensionality", "supervised"),
        ("Overfitting", "overfitting validation regularization", "underfitting"),
        ("Gradient descent", "gradient descent learning rate loss", "optimization"),
        ("Cross-validation", "cross-validation fold validation", "overfitting"),
        ("Model evaluation", "precision recall f1 confusion matrix", "validation"),
    ],
    "Data Science": [
        ("Data cleaning", "clean missing duplicate outlier", "visualization"),
        ("Exploratory analysis", "eda distribution correlation insight", "cleaning"),
        ("Feature engineering", "feature encoding scaling selection", "eda"),
        ("Data visualization", "visualization chart story insight", "feature"),
        ("Statistical inference", "statistic hypothesis p-value confidence", "eda"),
        ("Experiment design", "experiment hypothesis control sample", "inference"),
    ],
    "Human Resources": [
        ("Self introduction", "experience education skills goals", "strength"),
        ("Career motivation", "motivation role goals company", "self"),
        ("Strengths", "strength example evidence value", "weakness"),
        ("Weaknesses", "weakness improvement learning", "strength"),
        ("Teamwork", "team collaboration communication role", "leadership"),
        ("Career goals", "goal learning growth contribution", "motivation"),
    ],
    "Communication Skills": [
        ("Conflict resolution", "conflict listen compromise resolution", "teamwork"),
        ("Leadership", "leadership influence decision responsibility", "teamwork"),
        ("Time management", "priority deadline planning focus", "leadership"),
        ("Team collaboration", "collaboration communication contribution", "conflict"),
        ("Handling feedback", "feedback listen improve action", "leadership"),
        ("Problem solving", "problem situation task action result", "feedback"),
    ],
}


DIFFICULTY_PATTERNS = {
    "Beginner": [
        "What is {concept}? Explain its purpose and give a simple example.",
        "Describe {concept} and when you would use it.",
        "How would you explain {concept} to a beginner?",
        "Identify the main components of {concept}.",
        "Give a practical example that demonstrates {concept}.",
        "What problem does {concept} solve?",
    ],
    "Intermediate": [
        "Explain {concept} and compare it with {comparison}.",
        "How would you implement {concept} in a practical project?",
        "Describe the internal behavior of {concept} and one important trade-off.",
        "How would you troubleshoot a scenario where {concept} is misused?",
        "Design a small solution that uses {concept}; justify your choices.",
        "What edge cases should you consider when using {concept}?",
    ],
    "Advanced": [
        "Design a scalable solution using {concept}; justify architecture, failure handling and trade-offs.",
        "Analyze performance, correctness and observability implications of {concept} in production.",
        "How would you optimize {concept} under concurrency, scale or reliability constraints?",
        "Evaluate when {concept} is inappropriate and propose an alternative.",
        "Discuss failure modes, recovery and monitoring for {concept}.",
        "Explain a complex real-world scenario involving {concept} and defend your design.",
    ],
}


DOMAIN_ROLE = {
    "Python": "Python Developer",
    "Java": "Java Developer",
    "C Programming": "Software Developer",
    "Data Structures": "Full Stack Developer",
    "Algorithms": "Full Stack Developer",
    "DBMS": "Database Administrator",
    "Operating Systems": "DevOps Engineer",
    "Computer Networks": "Cybersecurity Analyst",
    "HTML/CSS/JavaScript": "Frontend Developer",
    "React": "Frontend Developer",
    "Node.js": "Backend Developer",
    "SQL": "Data Analyst",
    "Artificial Intelligence": "AI Engineer",
    "Machine Learning": "Machine Learning Engineer",
    "Data Science": "Data Scientist",
    "Human Resources": "HR Interview",
    "Communication Skills": "HR Interview",
}


ROLE_TOPICS = {
    "Python Developer": ["Python", "Flask", "Django", "REST APIs", "SQL"],
    "Java Developer": ["Java", "Spring", "object-oriented programming", "concurrency", "SQL"],
    "Full Stack Developer": ["frontend architecture", "backend APIs", "databases", "authentication", "deployment"],
    "Software Engineer": ["data structures", "algorithms", "system design", "testing", "code quality"],
    "Software Developer": ["data structures", "algorithms", "debugging", "testing", "architecture"],
    "AI/ML Engineer": ["machine learning", "model evaluation", "feature engineering", "deployment", "MLOps"],
    "Data Analyst": ["SQL", "data cleaning", "visualization", "statistics", "business insights"],
    "Backend Developer": ["REST APIs", "databases", "authentication", "caching", "security"],
    "Frontend Developer": ["React", "JavaScript", "CSS", "accessibility", "performance"],
    "Data Scientist": ["machine learning", "statistics", "feature engineering", "model evaluation", "data visualization"],
}


class QuestionGenerationError(Exception):
    pass


def normalize_config(job_role, domain, category, difficulty):
    domain_aliases = {"Behavioural": "Communication Skills", "HR": "Human Resources"}
    category_aliases = {
        "Technical": "Technical Interview",
        "HR": "HR Interview",
        "Behavioural": "Behavioural Interview",
    }
    normalized = (
        str(job_role or "").strip(),
        domain_aliases.get(str(domain or "").strip(), str(domain or "").strip()),
        category_aliases.get(str(category or "").strip(), str(category or "").strip()),
        str(difficulty or "").strip(),
    )
    if normalized[0] not in SUPPORTED_ROLES:
        raise QuestionGenerationError("Unsupported job role.")
    if normalized[1] not in SUPPORTED_DOMAINS:
        raise QuestionGenerationError("Unsupported professional domain.")
    if normalized[2] not in SUPPORTED_CATEGORIES:
        raise QuestionGenerationError("Unsupported interview category.")
    if normalized[3] not in SUPPORTED_DIFFICULTIES:
        raise QuestionGenerationError("Unsupported difficulty.")
    return normalized


def normalize_personalized_config(job_role, domain, interview_type, difficulty):
    role = str(job_role or "").strip()
    domain_aliases = {"Behavioural": "Communication Skills", "HR": "Human Resources"}
    type_aliases = {
        "Resume": "Resume-Based",
        "Resume-Based": "Resume-Based",
        "Technical": "Technical Interview",
        "HR": "HR Interview",
        "Behavioural": "Behavioural Interview",
        "Mixed": "Mixed",
    }
    normalized_domain = domain_aliases.get(str(domain or "").strip(), str(domain or "").strip())
    normalized_type = type_aliases.get(str(interview_type or "").strip(), str(interview_type or "").strip())
    normalized_difficulty = str(difficulty or "").strip()
    if len(role) < 2:
        raise QuestionGenerationError("A job role is required.")
    if normalized_domain not in SUPPORTED_DOMAINS:
        raise QuestionGenerationError("Unsupported professional domain.")
    if normalized_type not in SUPPORTED_CATEGORIES:
        raise QuestionGenerationError("Unsupported interview type.")
    if normalized_difficulty not in SUPPORTED_DIFFICULTIES:
        raise QuestionGenerationError("Unsupported difficulty.")
    return role, normalized_domain, normalized_type, normalized_difficulty


def _question_record(question, config):
    role, domain, category, difficulty = config
    return {
        "job_role": role,
        "domain": domain,
        "category": category,
        "difficulty": difficulty,
        "question": str(question["question"]).strip(),
        "expected_keywords": question["expected_keywords"],
        "evaluation_guidance": question["evaluation_guidance"],
        "generation_method": question.get("generation_method", "dynamic"),
    }


def generate_template_questions(job_role, domain, category, difficulty, count=5):
    config = normalize_config(job_role, domain, category, difficulty)
    role, normalized_domain, normalized_category, normalized_difficulty = config
    topics = DOMAIN_TOPICS[normalized_domain]
    seed = f"{role}|{normalized_domain}|{normalized_category}|{normalized_difficulty}"
    offset = int(hashlib.sha256(seed.encode()).hexdigest(), 16) % len(topics)
    ordered = topics[offset:] + topics[:offset]
    patterns = DIFFICULTY_PATTERNS[normalized_difficulty]
    questions = []
    for position, (concept, keywords, comparison) in enumerate(ordered[:count]):
        pattern = patterns[position % len(patterns)]
        question = pattern.format(concept=concept, comparison=comparison)
        questions.append({
            "job_role": role,
            "domain": normalized_domain,
            "category": normalized_category,
            "difficulty": normalized_difficulty,
            "question": question,
            "expected_keywords": [item.strip() for item in keywords.split() if item.strip()],
            "evaluation_guidance": (
                f"Check whether the candidate defines {concept}, explains why it matters, "
                "and provides a relevant example or trade-off."
            ),
            "generation_method": "dynamic",
        })
    return questions


def _personalized_record(question, config, source, generation_method, topic,
                         question_type="Main"):
    role, domain, category, difficulty = config
    return {
        "job_role": role,
        "domain": domain,
        "category": category,
        "difficulty": difficulty,
        "question": str(question["question"]).strip(),
        "expected_keywords": question["expected_keywords"],
        "evaluation_guidance": question["evaluation_guidance"],
        "source": source,
        "generation_method": generation_method,
        "topic": topic,
        "question_type": question_type,
    }


def generate_resume_questions(resume_analysis, job_role, domain, interview_type,
                              difficulty, count=5):
    config = normalize_personalized_config(
        job_role, domain, interview_type, difficulty
    )
    analysis = resume_analysis or {}
    candidates = []
    for skill in analysis.get("skills", []):
        candidates.append({
            "question": f"Explain {skill} and describe how you have used it in practice.",
            "expected_keywords": [skill.lower(), "example", "use"],
            "evaluation_guidance": (
                f"Check for a clear definition of {skill}, a practical example, "
                "and the reason it was used."
            ),
            "topic": skill,
        })
    for project in analysis.get("projects", []):
        name = str(project.get("name", "")).strip()
        technologies = project.get("technologies", [])
        if not name:
            continue
        tech_text = ", ".join(technologies[:4])
        candidates.append({
            "question": f"Explain the architecture of your project '{name}'.",
            "expected_keywords": [name.lower(), *[tech.lower() for tech in technologies]],
            "evaluation_guidance": (
                f"Look for the purpose, components, data flow and technology choices "
                f"used in {name}."
            ),
            "topic": name,
        })
        candidates.append({
            "question": f"What challenge did you face while developing '{name}', and how did you solve it?",
            "expected_keywords": ["challenge", "solution", "result", name.lower()],
            "evaluation_guidance": (
                f"Check for a concrete challenge in {name}, the action taken, "
                "the result and lessons learned."
            ),
            "topic": name,
        })
        if tech_text:
            candidates.append({
                "question": f"Why did you choose {tech_text} for '{name}'?",
                "expected_keywords": [tech.lower() for tech in technologies]
                + ["choice", "trade-off", "reason"],
                "evaluation_guidance": (
                    f"Check whether the candidate explains why each technology "
                    f"was appropriate for {name}."
                ),
                "topic": name,
            })
    for experience in analysis.get("work_experience", []) + analysis.get("internships", []):
        title = str(experience.get("title", "")).strip()
        organization = str(experience.get("organization", "")).strip()
        if not title:
            continue
        context = f" at {organization}" if organization else ""
        candidates.append({
            "question": f"Describe your responsibilities as {title}{context} and the impact of your work.",
            "expected_keywords": [title.lower(), "responsibility", "impact", "result"],
            "evaluation_guidance": (
                "Look for specific responsibilities, actions, measurable impact "
                "and a concrete result."
            ),
            "topic": title,
        })
    for education in analysis.get("education", []):
        if str(education).strip():
            candidates.append({
                "question": f"How did your education in '{education}' prepare you for {job_role}?",
                "expected_keywords": [str(education).lower(), "knowledge", "application", "skill"],
                "evaluation_guidance": (
                    "Check for relevant subjects, practical application and "
                    "how the education supports the target role."
                ),
                "topic": str(education),
            })
    questions = []
    for candidate in candidates:
        questions.append(_personalized_record(
            candidate, config, "Resume", "resume_dynamic", candidate["topic"]
        ))
    return remove_duplicate_questions(questions)[:count]


def generate_job_role_questions(job_role, domain, interview_type, difficulty, count=5):
    config = normalize_personalized_config(
        job_role, domain, interview_type, difficulty
    )
    role, normalized_domain, _, normalized_difficulty = config
    topics = ROLE_TOPICS.get(role)
    if not topics:
        topics = [topic for topic, _, _ in DOMAIN_TOPICS[normalized_domain]]
    patterns = {
        "Beginner": [
            "What is {topic}, and when would a {role} use it?",
            "Explain {topic} with a simple example from a {role} project.",
        ],
        "Intermediate": [
            "How would you apply {topic} in a real {role} project?",
            "What trade-offs should a {role} consider when using {topic}?",
        ],
        "Advanced": [
            "Design a production-ready solution using {topic}; justify architecture and trade-offs.",
            "How would you scale, monitor and recover a {role} system that depends on {topic}?",
        ],
    }
    questions = []
    for position in range(count):
        topic = topics[position % len(topics)]
        pattern = patterns[normalized_difficulty][position // len(topics)]
        question = pattern.format(
            topic=topic, role=role
        )
        questions.append(_personalized_record({
            "question": question,
            "expected_keywords": [
                word.lower() for word in str(topic).replace("-", " ").split()
            ] + ["example", "trade-off"],
            "evaluation_guidance": (
                f"Check whether the candidate explains {topic}, applies it to "
                f"{role}, and gives a relevant example or trade-off."
            ),
        }, config, "Job Role", "job_role_dynamic", topic))
    return questions


def validate_personalized_questions(questions, job_role, domain, interview_type,
                                    difficulty, count=5):
    config = normalize_personalized_config(
        job_role, domain, interview_type, difficulty
    )
    valid = []
    for item in questions or []:
        if not isinstance(item, dict):
            continue
        text = str(item.get("question", "")).strip()
        keywords = item.get("expected_keywords", [])
        guidance = str(item.get("evaluation_guidance", "")).strip()
        topic = str(item.get("topic", "")).strip()
        source = str(item.get("source", "")).strip()
        if not text or not guidance or not topic or not source:
            continue
        if not isinstance(keywords, list) or not keywords:
            continue
        keywords = [str(word).strip() for word in keywords if str(word).strip()]
        if not keywords:
            continue
        if str(item.get("domain", config[1])).strip() != config[1]:
            continue
        if str(item.get("category", config[2])).strip() != config[2]:
            continue
        if str(item.get("difficulty", config[3])).strip() != config[3]:
            continue
        valid.append(_personalized_record({
            **item,
            "question": text,
            "expected_keywords": keywords,
            "evaluation_guidance": guidance,
        }, config, source, item.get("generation_method", "dynamic"),
        topic, item.get("question_type", "Main")))
    return remove_duplicate_questions(valid)[:count]


def generate_resume_llm_questions(resume_analysis, job_role, domain,
                                  interview_type, difficulty, count=5):
    config = normalize_personalized_config(
        job_role, domain, interview_type, difficulty
    )
    resume_payload = {
        "skills": resume_analysis.get("skills", []),
        "programming_languages": resume_analysis.get("programming_languages", []),
        "frameworks_and_tools": resume_analysis.get("frameworks_and_tools", []),
        "projects": [
            {
                "name": project.get("name", ""),
                "technologies": project.get("technologies", []),
                "description": project.get("description", ""),
            }
            for project in resume_analysis.get("projects", [])
        ],
        "internships": resume_analysis.get("internships", []),
        "work_experience": resume_analysis.get("work_experience", []),
        "education": resume_analysis.get("education", []),
        "certifications": resume_analysis.get("certifications", []),
        "achievements": resume_analysis.get("achievements", []),
    }
    prompt = (
        "You are an experienced interviewer. Generate exactly "
        f"{count} unique interview questions using only the structured resume data below.\n"
        f"Job role: {config[0]}\nDomain: {config[1]}\n"
        f"Interview type: {config[2]}\nDifficulty: {config[3]}\n"
        f"Resume data: {json.dumps(resume_payload, ensure_ascii=False)}\n"
        "Ask about actual skills, projects, technologies, experience and education. "
        "Do not ask about information absent from the resume. Do not include answers. "
        "Return JSON with a top-level 'questions' array. Every item must contain "
        "'question', 'topic', 'expected_keywords', 'evaluation_guidance', "
        "'category', 'difficulty', 'source', 'question_type'."
    )
    parsed = _call_llm_json(prompt)
    if not parsed:
        return []
    raw_questions = parsed.get("questions", []) if isinstance(parsed, dict) else parsed
    questions = []
    for item in raw_questions:
        if not isinstance(item, dict):
            continue
        questions.append({
            "job_role": config[0],
            "domain": config[1],
            "category": config[2],
            "difficulty": config[3],
            "question": item.get("question", ""),
            "topic": item.get("topic", ""),
            "expected_keywords": item.get("expected_keywords", []),
            "evaluation_guidance": item.get("evaluation_guidance", ""),
            "source": "Resume",
            "generation_method": "llm_resume",
            "question_type": "Main",
        })
    return validate_personalized_questions(
        questions, *config, count=count
    )


def generate_personalized_questions(database, resume_analysis, job_role, domain,
                                    interview_type, difficulty, count=5,
                                    resume_id=None, use_llm=True):
    config = normalize_personalized_config(
        job_role, domain, interview_type, difficulty
    )
    if not isinstance(count, int) or count < 1 or count > 10:
        raise QuestionGenerationError("Question count must be between 1 and 10.")
    connection, should_close = _connection(database)
    selected = []
    sources = []
    warning = ""
    try:
        if resume_analysis:
            if use_llm and os.environ.get("LLM_API_KEY", "").strip():
                llm_questions = generate_resume_llm_questions(
                    resume_analysis, *config, count=count
                )
                llm_questions = remove_duplicate_questions(llm_questions)
                if llm_questions:
                    saved = save_generated_questions(
                        connection, llm_questions, resume_id=resume_id
                    )
                    selected.extend(saved)
                    sources.append("Resume")
            if len(selected) < count:
                resume_questions = generate_resume_questions(
                    resume_analysis, *config, count=count - len(selected)
                )
                resume_questions = remove_duplicate_questions(
                    resume_questions,
                    [item["question"] for item in selected],
                )
                if resume_questions:
                    saved = save_generated_questions(
                        connection, resume_questions, resume_id=resume_id
                    )
                    selected.extend(saved)
                    sources.append("Resume")
        else:
            warning = "No resume was selected; job-role questions are being used."

        if len(selected) < count:
            role_questions = generate_job_role_questions(
                *config, count=count - len(selected)
            )
            role_questions = remove_duplicate_questions(
                role_questions,
                [item["question"] for item in selected],
            )
            if role_questions:
                saved = save_generated_questions(connection, role_questions)
                selected.extend(saved)
                sources.append("Job Role")

        if len(selected) < count:
            if config[2] in ("Resume-Based", "Mixed"):
                rows = connection.execute(
                    """SELECT question_id,question_text,keywords,evaluation_guidance,
                              generation_method FROM questions
                       WHERE domain=? AND difficulty=? ORDER BY question_id""",
                    (config[1], config[3]),
                ).fetchall()
            else:
                rows = connection.execute(
                    """SELECT question_id,question_text,keywords,evaluation_guidance,
                              generation_method FROM questions
                       WHERE domain=? AND category=? AND difficulty=? ORDER BY question_id""",
                    (config[1], config[2], config[3]),
                ).fetchall()
            bank_questions = []
            for row in rows:
                bank_questions.append({
                    "job_role": config[0],
                    "domain": config[1],
                    "category": config[2],
                    "difficulty": config[3],
                    "question": row["question_text"],
                    "expected_keywords": [
                        word for word in row["keywords"].split() if word
                    ],
                    "evaluation_guidance": row["evaluation_guidance"],
                    "source": "Database",
                    "generation_method": "database",
                    "topic": config[1],
                    "question_type": "Main",
                })
            bank_questions = remove_duplicate_questions(
                bank_questions,
                [item["question"] for item in selected],
            )
            if bank_questions:
                saved = save_generated_questions(
                    connection, bank_questions[:count - len(selected)]
                )
                selected.extend(saved)
                sources.append("Database")

        if len(selected) != count:
            raise QuestionGenerationError(
                "Unable to generate the requested number of personalized questions."
            )
        selected = remove_duplicate_questions(selected)
        generation_method = (
            "llm_resume" if any(q["generation_method"] == "llm_resume" for q in selected)
            else "resume_dynamic" if any(q["generation_method"] == "resume_dynamic" for q in selected)
            else "job_role_dynamic"
        )
        return {
            "questions": selected,
            "generation_method": generation_method,
            "sources": list(dict.fromkeys(sources)),
            "warning": warning,
        }
    finally:
        if should_close:
            connection.close()


def generate_followup_question(previous_question, previous_answer, resume_analysis,
                               job_role, domain, interview_type, difficulty):
    config = normalize_personalized_config(
        job_role, domain, interview_type, difficulty
    )
    answer = str(previous_answer or "").strip()
    if not answer:
        raise QuestionGenerationError("A previous answer is required.")
    expected = previous_question.get("expected_keywords", [])
    if isinstance(expected, str):
        expected = [word.strip() for word in expected.split() if word.strip()]
    answer_tokens = {
        token.lower()
        for token in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", answer.lower())
    }
    missing = [
        keyword for keyword in expected
        if keyword.lower() not in answer_tokens
    ]
    topic = str(previous_question.get("topic") or previous_question.get("domain") or config[1])
    words = len(answer.split())
    if words >= 40 and len(missing) <= 1:
        adjusted_difficulty = "Advanced"
    elif words < 15 or len(missing) >= 3:
        adjusted_difficulty = "Beginner"
    else:
        adjusted_difficulty = config[3]
    adjusted_config = (
        config[0], config[1], config[2], adjusted_difficulty
    )
    if missing:
        question = (
            f"Your answer mentioned {topic}. Can you explain "
            f"{missing[0]} and relate it to your response?"
        )
        keywords = [missing[0], topic]
    elif words < 25:
        question = (
            f"Can you expand on {topic} with a concrete example and the result?"
        )
        keywords = [topic, "example", "result"]
    else:
        question = (
            f"What would you change in your approach to {topic}, and why?"
        )
        keywords = [topic, "trade-off", "reason"]
    source = "Resume" if resume_analysis else "Job Role"
    return _personalized_record({
        "question": question,
        "expected_keywords": keywords,
        "evaluation_guidance": (
            f"Check for a clear explanation of {topic}, a concrete example "
            "and a direct relationship to the previous answer."
        ),
    }, adjusted_config, source, "adaptive_dynamic", topic, "Follow-up")


def _strip_json_fence(content):
    content = content.strip()
    if content.startswith("```"):
        content = content.split("\n", 1)[-1]
        if content.endswith("```"):
            content = content.rsplit("```", 1)[0]
    return content


def _call_llm_json(prompt):
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if not api_key:
        return None
    provider = os.environ.get("LLM_PROVIDER", "openai").strip().lower()
    default_url = (
        "https://api.openai.com/v1/chat/completions"
        if provider == "openai"
        else os.environ.get("LLM_API_URL", "").strip()
    )
    api_url = os.environ.get("LLM_API_URL", default_url).strip()
    if not api_url:
        return None
    model = os.environ.get("LLM_MODEL", "gpt-4o-mini").strip()
    payload = json.dumps({
        "model": model,
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "Return valid JSON only."},
            {"role": "user", "content": prompt},
        ],
    }).encode("utf-8")
    request = urllib.request.Request(
        api_url,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            result = json.loads(response.read().decode("utf-8"))
        content = result["choices"][0]["message"]["content"]
        parsed = json.loads(_strip_json_fence(content))
        return parsed
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError,
            TypeError, ValueError, OSError):
        return None


def generate_llm_questions(job_role, domain, category, difficulty, count=5):
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if not api_key:
        return []
    config = normalize_config(job_role, domain, category, difficulty)
    role, normalized_domain, normalized_category, normalized_difficulty = config
    provider = os.environ.get("LLM_PROVIDER", "openai").strip().lower()
    default_url = (
        "https://api.openai.com/v1/chat/completions"
        if provider == "openai"
        else os.environ.get("LLM_API_URL", "").strip()
    )
    api_url = os.environ.get("LLM_API_URL", default_url).strip()
    if not api_url:
        return []
    model = os.environ.get("LLM_MODEL", "gpt-4o-mini").strip()
    prompt = (
        "You are an experienced technical interviewer. Generate exactly "
        f"{count} unique and realistic interview questions based on this configuration:\n"
        f"Job role: {role}\nDomain: {normalized_domain}\n"
        f"Category: {normalized_category}\nDifficulty: {normalized_difficulty}\n"
        "Questions must test actual knowledge, practical understanding, problem-solving "
        "and professional communication. Avoid generic or unrelated questions. Return "
        "structured JSON with a top-level 'questions' array. Every item must contain "
        "'question', 'domain', 'category', 'difficulty', 'expected_keywords' and "
        "'evaluation_guidance'. Do not include answers."
    )
    payload = json.dumps({
        "model": model,
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "Return valid JSON only."},
            {"role": "user", "content": prompt},
        ],
    }).encode("utf-8")
    request = urllib.request.Request(
        api_url,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            result = json.loads(response.read().decode("utf-8"))
        content = result["choices"][0]["message"]["content"]
        parsed = json.loads(_strip_json_fence(content))
        raw_questions = parsed.get("questions", []) if isinstance(parsed, dict) else parsed
        questions = []
        for item in raw_questions:
            if not isinstance(item, dict):
                continue
            keywords = item.get("expected_keywords", [])
            if isinstance(keywords, str):
                keywords = [word.strip() for word in keywords.split(",") if word.strip()]
            questions.append({
                "job_role": role,
                "domain": normalized_domain,
                "category": normalized_category,
                "difficulty": normalized_difficulty,
                "question": item.get("question", ""),
                "expected_keywords": keywords,
                "evaluation_guidance": item.get("evaluation_guidance", ""),
                "generation_method": "llm",
            })
        return validate_generated_questions(questions, *config, count=count)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError,
            TypeError, ValueError, OSError):
        return []


def validate_generated_questions(questions, job_role, domain, category, difficulty, count=5):
    config = normalize_config(job_role, domain, category, difficulty)
    valid = []
    for item in questions or []:
        if not isinstance(item, dict):
            continue
        question = str(item.get("question", "")).strip()
        keywords = item.get("expected_keywords", [])
        guidance = str(item.get("evaluation_guidance", "")).strip()
        if not question or not guidance or not isinstance(keywords, list):
            continue
        keywords = [str(word).strip() for word in keywords if str(word).strip()]
        if not keywords:
            continue
        if str(item.get("domain", config[1])).strip() != config[1]:
            continue
        if str(item.get("category", config[2])).strip() != config[2]:
            continue
        if str(item.get("difficulty", config[3])).strip() != config[3]:
            continue
        valid.append(_question_record({
            **item,
            "question": question,
            "expected_keywords": keywords,
            "evaluation_guidance": guidance,
        }, config))
    return remove_duplicate_questions(valid)[:count]


def remove_duplicate_questions(questions, previous_questions=None):
    seen = {
        " ".join(str(item).lower().split())
        for item in (previous_questions or [])
    }
    output = []
    for item in questions or []:
        text = str(item.get("question", "")).strip()
        normalized = " ".join(text.lower().split())
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        output.append(item)
    return output


def _connection(database):
    if isinstance(database, sqlite3.Connection):
        database.row_factory = sqlite3.Row
        return database, False
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection, True


def save_generated_questions(database, questions, resume_id=None):
    connection, should_close = _connection(database)
    saved = []
    try:
        for item in questions:
            existing = connection.execute(
                """SELECT question_id FROM questions
                   WHERE job_role=? AND domain=? AND category=? AND difficulty=? AND question_text=?""",
                (
                    item["job_role"], item["domain"], item["category"],
                    item["difficulty"], item["question"],
                ),
            ).fetchone()
            if existing:
                question_id = existing["question_id"]
            else:
                cursor = connection.execute(
                    """INSERT INTO questions(job_role,domain,category,difficulty,question_text,
                       keywords,evaluation_guidance,generation_method)
                       VALUES(?,?,?,?,?,?,?,?)""",
                    (
                        item["job_role"], item["domain"], item["category"],
                        item["difficulty"], item["question"],
                        " ".join(item["expected_keywords"]),
                        item["evaluation_guidance"], item.get("generation_method", "dynamic"),
                    ),
                )
                question_id = cursor.lastrowid
            connection.execute(
                """INSERT OR IGNORE INTO generated_questions(
                       question_id,resume_id,source,generation_method,topic,question_type)
                   VALUES(?,?,?,?,?,?)""",
                (
                    question_id,
                    resume_id,
                    item.get("source", "Database"),
                    item.get("generation_method", "dynamic"),
                    item.get("topic", item["domain"]),
                    item.get("question_type", "Main"),
                ),
            )
            saved.append({
                "question_id": question_id,
                "question": item["question"],
                "domain": item["domain"],
                "category": item["category"],
                "difficulty": item["difficulty"],
                "expected_keywords": item["expected_keywords"],
                "evaluation_guidance": item["evaluation_guidance"],
                "generation_method": item.get("generation_method", "dynamic"),
                "source": item.get("source", "Database"),
                "topic": item.get("topic", item["domain"]),
                "question_type": item.get("question_type", "Main"),
                "resume_id": resume_id,
            })
        connection.commit()
        return saved
    finally:
        if should_close:
            connection.close()


def build_question_bank():
    bank = []
    for domain, topics in DOMAIN_TOPICS.items():
        role = DOMAIN_ROLE[domain]
        category = (
            "HR Interview" if domain == "Human Resources"
            else "Behavioural Interview" if domain == "Communication Skills"
            else "Technical Interview"
        )
        for difficulty in SUPPORTED_DIFFICULTIES:
            patterns = DIFFICULTY_PATTERNS[difficulty]
            for position, (concept, keywords, comparison) in enumerate(topics):
                question = patterns[position].format(concept=concept, comparison=comparison)
                bank.append({
                    "job_role": role,
                    "domain": domain,
                    "category": category,
                    "difficulty": difficulty,
                    "question": question,
                    "expected_keywords": [word for word in keywords.split() if word],
                    "evaluation_guidance": (
                        f"Check whether the candidate defines {concept}, explains its purpose, "
                        "and provides a relevant example or trade-off."
                    ),
                    "generation_method": "database",
                })
    return bank


def get_questions(database, job_role, domain, category, difficulty, count=5,
                  previous_questions=None, use_llm=True):
    config = normalize_config(job_role, domain, category, difficulty)
    if not isinstance(count, int) or count < 1:
        raise QuestionGenerationError("Question count must be a positive integer.")
    connection, should_close = _connection(database)
    try:
        rows = connection.execute(
            """SELECT question_id,question_text,keywords,evaluation_guidance,generation_method
               FROM questions
               WHERE job_role=? AND domain=? AND category=? AND difficulty=?
               ORDER BY question_id""",
            config,
        ).fetchall()
        database_questions = []
        for row in rows:
            database_questions.append({
                "question_id": row["question_id"],
                "question": row["question_text"],
                "domain": config[1],
                "category": config[2],
                "difficulty": config[3],
                "expected_keywords": [word for word in row["keywords"].split() if word],
                "evaluation_guidance": row["evaluation_guidance"] or (
                    "Define the concept, explain its purpose, and provide a relevant example."
                ),
                "generation_method": row["generation_method"] or "database",
            })
        selected = remove_duplicate_questions(database_questions, previous_questions)
        selected = selected[:count]
        if len(selected) == count:
            return {"questions": selected, "generation_method": "database"}

        needed = count - len(selected)
        generated = []
        if use_llm and os.environ.get("LLM_API_KEY", "").strip():
            try:
                generated = generate_llm_questions(*config, count=needed)
            except (QuestionGenerationError, OSError, ValueError, TypeError, KeyError):
                generated = []
            generated = validate_generated_questions(generated, *config, count=needed)
            generated = remove_duplicate_questions(generated, [
                item["question"] for item in selected
            ] + (previous_questions or []))
            if generated:
                saved = save_generated_questions(connection, generated)
                selected.extend(saved[:needed])

        if len(selected) < count:
            needed = count - len(selected)
            template = generate_template_questions(*config, count=needed + 2)
            template = validate_generated_questions(template, *config, count=needed + 2)
            template = remove_duplicate_questions(template, [
                item["question"] for item in selected
            ] + (previous_questions or []))
            saved = save_generated_questions(connection, template[:needed])
            selected.extend(saved)

        if len(selected) != count:
            raise QuestionGenerationError("Unable to generate the requested questions.")
        method = "llm" if any(q["generation_method"] == "llm" for q in selected) else "dynamic"
        if len(selected) == count and all(q["generation_method"] == "database" for q in selected):
            method = "database"
        return {"questions": selected, "generation_method": method}
    finally:
        if should_close:
            connection.close()
