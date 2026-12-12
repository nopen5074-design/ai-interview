const setupForm = document.querySelector("#setup-form");
const resumeIdInput = document.querySelector("#resume-id");
const resumeSummary = document.querySelector("#resume-summary");
const questionSummary = document.querySelector("#question-summary");

async function loadResumeSelection() {
  try {
    const result = await api("/api/resume");
    if (result.resume) {
      resumeIdInput.value = result.resume.resume_id;
      resumeSummary.textContent = result.resume.original_name;
    } else {
      resumeSummary.textContent = "No resume selected";
    }
  } catch (error) {
    resumeSummary.textContent = "Resume unavailable";
  }
}

setupForm.addEventListener("submit", async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(setupForm));
  data.count = Number(data.count);
  data.duration = Number(data.duration);
  if (data.resume_id) data.resume_id = Number(data.resume_id);
  else delete data.resume_id;
  const button = document.querySelector("#start-interview");
  const status = document.querySelector("#generation-status");
  const preview = document.querySelector("#question-preview");
  button.disabled = true;
  status.className = "generation-status loading";
  status.textContent = "Generating five relevant questions...";
  try {
    const generated = await api("/api/generate-personalized-questions", {
      method:"POST",
      body:JSON.stringify(data),
    });
    const labels = {
      llm_resume: "AI Generated from Resume",
      resume_dynamic: "Resume-Based Dynamic",
      job_role_dynamic: "Job-Role Dynamic",
      database: "Database Questions",
    };
    status.className = "generation-status ready";
    status.textContent = generated.warning ||
      (labels[generated.generation_method] || "Questions Ready");
    preview.textContent = "";
    generated.questions.forEach((question, index) => {
      const item = document.createElement("div");
      const number = document.createElement("span");
      const text = document.createElement("p");
      const source = document.createElement("small");
      number.textContent = index + 1;
      text.textContent = question.question;
      source.textContent = `${question.source} · ${question.topic}`;
      item.append(number, text, source);
      preview.append(item);
    });
    questionSummary.textContent = generated.questions.length;
    const result = await api("/api/start", {
      method:"POST",
      body:JSON.stringify({
        ...data,
        question_ids: generated.questions.map(question => question.question_id),
      }),
    });
    location.href = result.redirect;
  } catch (error) {
    button.disabled = false;
    status.className = "generation-status error";
    status.textContent = error.message;
    toast(error.message, true);
  }
});

setupForm.addEventListener("change", event => {
  if (event.target.name === "count") {
    questionSummary.textContent = event.target.value;
  }
});

loadResumeSelection();
