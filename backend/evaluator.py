import re


FILLERS = {"um", "uh", "like", "basically", "actually", "literally", "you know"}


def tokenize(text):
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", text.lower())


def stem(word):
    if len(word) > 5 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 4 and word.endswith("ed"):
        return word[:-2]
    if len(word) > 4 and word.endswith("s"):
        return word[:-1]
    return word


def evaluate(answer, keywords, guidance=""):
    words = tokenize(answer)
    word_count = len(words)
    expected = [stem(x) for x in tokenize(keywords)]
    answer_stems = {stem(x) for x in words}
    matched = sum(1 for keyword in expected if keyword in answer_stems)
    relevance = 5.0 if not expected else round(10 * matched / len(expected), 1)

    sentences = [s for s in re.split(r"[.!?]+", answer) if s.strip()]
    lengths = [len(tokenize(sentence)) for sentence in sentences]
    average = sum(lengths) / len(lengths) if lengths else 0
    clarity = 10.0
    if average > 30 or (average > 0 and average < 5):
        clarity -= 3
    filler_count = sum(1 for word in words if word in FILLERS)
    clarity -= min(filler_count * 1.5, 5)
    if len(sentences) < 2:
        clarity -= 2
    clarity = round(max(0, clarity), 1)

    completeness = round(10 * min(word_count / 50, 1), 1)
    overall = round((relevance + clarity + completeness) / 3, 1)
    return {
        "relevance": relevance,
        "clarity": clarity,
        "completeness": completeness,
        "overall": overall,
    }


def feedback_for(answer, scores, keywords, guidance=""):
    words = tokenize(answer)
    suggestions = []
    if scores["relevance"] >= 7:
        suggestions.append("Your answer addresses the key concepts well.")
    elif scores["relevance"] >= 4:
        suggestions.append("Add the important concepts that are missing from your response.")
    else:
        suggestions.append("Focus more directly on the question and include its core concepts.")
    if scores["completeness"] < 7:
        suggestions.append("Your answer is too short. Add a definition, explanation and practical example.")
    if scores["clarity"] < 7:
        suggestions.append("Use shorter sentences and reduce filler words.")
    if not suggestions:
        suggestions.append("Strong response. Add a concise real-world example to make it even clearer.")
    if guidance:
        suggestions.append(f"Evaluation guide: {guidance}")
    return " ".join(suggestions)
