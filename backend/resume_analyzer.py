import re
import zipfile
from pathlib import Path

from pypdf.errors import PdfReadError, PdfStreamError


class ResumeAnalysisError(Exception):
    pass


SKILL_CATALOG = {
    "Python": ["python"],
    "Java": ["java"],
    "C": [r"\bc\b"],
    "C++": [r"\bc\+\+\b"],
    "C#": [r"\bc#\b"],
    "JavaScript": ["javascript", r"\bjs\b"],
    "TypeScript": ["typescript"],
    "SQL": [r"\bsql\b"],
    "HTML": [r"\bhtml\b"],
    "CSS": [r"\bcss\b"],
    "React": ["react", "reactjs"],
    "Node.js": [r"node\.js", "nodejs"],
    "Flask": ["flask"],
    "Django": ["django"],
    "Express": ["express.js", "express"],
    "Spring": ["spring boot", "spring"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "MongoDB": ["mongodb"],
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "SQLite": ["sqlite"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Git": [r"\bgit\b"],
    "AWS": [r"\baws\b"],
    "Azure": ["azure"],
    "GCP": ["google cloud", "gcp"],
    "Linux": ["linux"],
    "REST API": ["rest api", "restful"],
    "Machine Learning": ["machine learning", r"\bml\b"],
    "Artificial Intelligence": ["artificial intelligence", r"\bai\b"],
    "NLP": ["natural language processing", r"\bnlp\b"],
    "Data Analysis": ["data analysis", "data analytics"],
    "Data Science": ["data science"],
    "Power BI": ["power bi"],
    "Tableau": ["tableau"],
}


PROGRAMMING_LANGUAGES = {
    "Python", "Java", "C", "C++", "C#", "JavaScript", "TypeScript", "SQL",
    "HTML", "CSS",
}
FRAMEWORKS_AND_TOOLS = set(SKILL_CATALOG) - PROGRAMMING_LANGUAGES


SECTION_HEADINGS = [
    "education", "academic background", "technical skills", "skills",
    "projects", "project experience", "experience", "work experience",
    "internships", "internship", "certifications", "certificates",
    "achievements", "accomplishments",
]


def extract_resume_text(file_path):
    path = Path(file_path)
    extension = path.suffix.lower()
    try:
        if extension == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(str(path))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif extension == ".docx":
            from docx import Document

            document = Document(str(path))
            paragraphs = [paragraph.text for paragraph in document.paragraphs]
            for table in document.tables:
                for row in table.rows:
                    paragraphs.append(" ".join(cell.text for cell in row.cells))
            text = "\n".join(paragraphs)
        elif extension == ".txt":
            text = path.read_text(encoding="utf-8")
        else:
            raise ResumeAnalysisError("Unsupported resume file type.")
    except ResumeAnalysisError:
        raise
    except (OSError, UnicodeError, ValueError, RuntimeError, TypeError,
            KeyError, zipfile.BadZipFile, PdfReadError, PdfStreamError) as error:
        raise ResumeAnalysisError("The resume could not be read.") from error
    if not text or not text.strip():
        raise ResumeAnalysisError("The resume file is empty.")
    return text.strip()


def _extract_section(text, heading_names):
    heading_pattern = "|".join(
        re.escape(name) for name in sorted(heading_names, key=len, reverse=True)
    )
    pattern = re.compile(
        rf"(?im)^\s*(?:{heading_pattern})\s*:?\s*$"
    )
    match = pattern.search(text)
    if not match:
        return ""
    start = match.end()
    next_heading = re.compile(
        r"(?im)^\s*(?:"
        + "|".join(re.escape(name) for name in SECTION_HEADINGS)
        + r")\s*:?\s*$"
    )
    next_match = next_heading.search(text, start)
    return text[start:next_match.start() if next_match else len(text)].strip()


def _clean_lines(text):
    return [
        line.strip(" \t-*•")
        for line in text.splitlines()
        if line.strip(" \t-*•")
    ]


def _detect_skills(text):
    detected = []
    lowered = text.lower()
    for skill, aliases in SKILL_CATALOG.items():
        if any(re.search(alias, lowered, flags=re.IGNORECASE) for alias in aliases):
            detected.append(skill)
    return detected


def _extract_name(text):
    for line in text.splitlines():
        clean = line.strip()
        if not clean:
            continue
        lower = clean.lower()
        if re.match(r"^(name|candidate)\s*:", lower):
            return clean.split(":", 1)[1].strip()
        if (
            len(clean) <= 80
            and "@" not in clean
            and "http" not in lower
            and "|" not in clean
            and not re.match(r"^(resume|curriculum|cv|education|skills|projects|experience)", lower)
        ):
            words = clean.split()
            if 1 <= len(words) <= 5 and all(re.match(r"^[A-Za-z][A-Za-z'.-]*$", word) for word in words):
                return clean
        break
    return ""


def _parse_entry(line):
    match = re.match(r"^(.{2,70}?)(?:\s[-–|:]\s)(.+)$", line)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return line.strip(), ""


def _extract_projects(text):
    section = _extract_section(text, ["projects", "project experience"])
    if not section:
        return []
    projects = []
    blocks = re.split(r"\n\s*\n", section)
    for block in blocks:
        lines = _clean_lines(block)
        if not lines:
            continue
        name, description = _parse_entry(lines[0])
        if len(lines) > 1 and not description:
            description = " ".join(lines[1:])
        elif description:
            description = " ".join([description] + lines[1:])
        if not name or len(name) > 100:
            continue
        technologies = _detect_skills(block)
        projects.append({
            "name": name,
            "technologies": technologies,
            "description": description,
        })
    return projects


def _extract_experience(text, heading_names):
    section = _extract_section(text, heading_names)
    entries = []
    for line in _clean_lines(section):
        title, organization = _parse_entry(line)
        if title:
            entries.append({
                "title": title,
                "organization": organization,
                "description": "",
            })
    return entries


def _extract_simple_lines(text, heading_names):
    return _clean_lines(_extract_section(text, heading_names))


def analyze_resume_text(text):
    if not text or not text.strip():
        raise ResumeAnalysisError("The resume text is empty.")
    text = text.strip()
    skills = _detect_skills(text)
    projects = _extract_projects(text)
    project_technologies = sorted({
        technology
        for project in projects
        for technology in project["technologies"]
    })
    education = _extract_simple_lines(text, ["education", "academic background"])
    experience = _extract_experience(text, ["experience", "work experience"])
    internships = _extract_experience(text, ["internships", "internship"])
    certifications = _extract_simple_lines(text, ["certifications", "certificates"])
    achievements = _extract_simple_lines(text, ["achievements", "accomplishments"])
    relevant_keywords = sorted(set(skills + project_technologies + [
        item["name"] for item in projects
    ] + [
        item["title"] for item in experience + internships
    ]))
    return {
        "candidate_name": _extract_name(text),
        "education": education,
        "skills": skills,
        "programming_languages": [skill for skill in skills if skill in PROGRAMMING_LANGUAGES],
        "frameworks_and_tools": [skill for skill in skills if skill in FRAMEWORKS_AND_TOOLS],
        "projects": projects,
        "project_technologies": project_technologies,
        "internships": internships,
        "work_experience": experience,
        "certifications": certifications,
        "achievements": achievements,
        "relevant_keywords": relevant_keywords,
    }


def analyze_resume(file_path):
    return analyze_resume_text(extract_resume_text(file_path))
