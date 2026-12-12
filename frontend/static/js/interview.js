const shell = document.querySelector(".interview-shell");
const interviewId = Number(shell.dataset.interview);
const questions = JSON.parse(document.querySelector("#questions-data").textContent);
let index = 0;
let seconds = 0;
let submitted = false;

const answer = document.querySelector("#answer");
const questionText = document.querySelector("#question-text");
const progress = document.querySelector("#progress-bar");
const evaluation = document.querySelector("#evaluation");
const submit = document.querySelector("#submit-answer");
const next = document.querySelector("#next-question");

setInterval(() => {
  seconds++;
  document.querySelector("#timer").textContent =
    String(Math.floor(seconds/60)).padStart(2,"0") + ":" + String(seconds%60).padStart(2,"0");
}, 1000);

function renderQuestion() {
  questionText.textContent = questions[index].question_text;
  document.querySelector("#question-category").textContent = questions[index].category || "Interview";
  document.querySelector("#question-difficulty").textContent = questions[index].difficulty || "";
  document.querySelector("#question-source").textContent = questions[index].source || "Question Bank";
  progress.style.width = ((index + 1) / questions.length * 100) + "%";
  answer.value = "";
  updateCount();
  evaluation.classList.add("hidden");
  submit.disabled = false;
  submitted = false;
}

function updateCount() {
  const words = answer.value.trim() ? answer.value.trim().split(/\s+/).length : 0;
  document.querySelector("#word-count").textContent = words + (words === 1 ? " word" : " words");
}

answer.addEventListener("input", updateCount);
document.querySelector("#clear-answer").addEventListener("click", () => { answer.value=""; updateCount(); answer.focus(); });

submit.addEventListener("click", async () => {
  if (submitted) return;
  if (!answer.value.trim()) { toast("Please enter an answer before submitting.", true); return; }
  submit.disabled = true;
  try {
    const result = await api("/api/interview/answer", {
      method:"POST",
      body:JSON.stringify({interview_id:interviewId, question_id:questions[index].question_id, answer:answer.value})
    });
    document.querySelector("#score-relevance").textContent = result.scores.relevance.toFixed(1) + "/10";
    document.querySelector("#score-clarity").textContent = result.scores.clarity.toFixed(1) + "/10";
    document.querySelector("#score-completeness").textContent = result.scores.completeness.toFixed(1) + "/10";
    document.querySelector("#feedback").textContent = result.feedback;
    evaluation.classList.remove("hidden");
    submitted = true;
    next.textContent = index === questions.length - 1 ? "Complete Interview" : "Next Question";
    try {
      const followupResult = await api("/api/generate-followup", {
        method:"POST",
        body:JSON.stringify({
          interview_id:interviewId,
          question_id:questions[index].question_id,
          answer:answer.value,
        }),
      });
      if (followupResult.followup) {
        const followup = followupResult.followup;
        questions.splice(index + 1, 0, {
          question_id: followup.question_id,
          question_text: followup.question,
          category: followup.category,
          difficulty: followup.difficulty,
          source: followup.source,
          question_type: followup.question_type,
        });
        next.textContent = "Next Question";
        toast("Adaptive follow-up added.");
      }
    } catch (followupError) {
      toast("Follow-up unavailable; continuing with the main interview.", true);
    }
  } catch (error) {
    submit.disabled = false;
    toast(error.message, true);
  }
});

next.addEventListener("click", async () => {
  if (index < questions.length - 1) {
    index++;
    renderQuestion();
    return;
  }
  try {
    const result = await api("/api/finish", {method:"POST", body:JSON.stringify({interview_id:interviewId})});
    location.href = result.redirect;
  } catch (error) { toast(error.message, true); }
});

renderQuestion();
