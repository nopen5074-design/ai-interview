async function loadUsers() {
  const table = document.querySelector("#users-table");
  if (!table) return;
  try {
    const result = await api("/api/admin/users");
    const render = () => {
      const q = document.querySelector("#user-search").value.toLowerCase();
      const users = result.users.filter(u => (u.name+u.email).toLowerCase().includes(q));
      table.innerHTML = '<table><thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Preferred role</th><th>Interviews</th><th>Admin</th></tr></thead><tbody>' +
        users.map(u => `<tr><td>${u.user_id}</td><td>${u.name}</td><td>${u.email}</td><td>${u.preferred_role||"—"}</td><td>${u.interview_count}</td><td>${u.is_admin?"Yes":"No"}</td></tr>`).join("") + "</tbody></table>";
    };
    document.querySelector("#user-search").addEventListener("input", render);
    render();
  } catch (error) { toast(error.message, true); }
}

async function loadQuestions() {
  const table = document.querySelector("#questions-table");
  if (!table) return;
  try {
    const result = await api("/api/admin/questions");
    const render = () => {
      table.innerHTML = '<table><thead><tr><th>ID</th><th>Role</th><th>Domain</th><th>Difficulty</th><th>Question</th><th></th></tr></thead><tbody>' +
        result.questions.map(q => `<tr><td>${q.question_id}</td><td>${q.job_role}</td><td>${q.domain}</td><td>${q.difficulty}</td><td>${q.question_text}</td><td><button class="table-action edit" data-id="${q.question_id}">Edit</button> <button class="table-action delete" data-id="${q.question_id}">Delete</button></td></tr>`).join("") + "</tbody></table>";
      table.querySelectorAll(".edit").forEach(button => button.addEventListener("click", () => editQuestion(result.questions.find(q=>q.question_id==button.dataset.id))));
      table.querySelectorAll(".delete").forEach(button => button.addEventListener("click", () => deleteQuestion(button.dataset.id)));
    };
    render();
  } catch (error) { toast(error.message, true); }
}

function editQuestion(question) {
  const form = document.querySelector("#question-form");
  ["job_role","domain","category","difficulty","question_text","keywords"].forEach(name => form.elements[name].value = question[name]);
  form.elements.question_id.value = question.question_id;
  form.scrollIntoView({behavior:"smooth"});
}

async function deleteQuestion(id) {
  if (!confirm("Delete this question?")) return;
  try {
    await api(`/api/admin/questions/${id}`, {method:"DELETE", body:"{}"});
    toast("Question deleted.");
    loadQuestions();
  } catch (error) { toast(error.message, true); }
}

const questionForm = document.querySelector("#question-form");
if (questionForm) {
  questionForm.addEventListener("submit", async event => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(questionForm));
    const id = data.question_id;
    delete data.question_id;
    try {
      await api(id ? `/api/admin/questions/${id}` : "/api/admin/questions", {method:id?"PUT":"POST", body:JSON.stringify(data)});
      toast(id ? "Question updated." : "Question created.");
      questionForm.reset();
      loadQuestions();
    } catch (error) { toast(error.message, true); }
  });
  document.querySelector("#reset-question").addEventListener("click", () => questionForm.reset());
}

async function loadReports() {
  const target = document.querySelector("#report-stats");
  if (!target) return;
  try {
    const result = await api("/api/admin/reports");
    const r = result.reports;
    target.innerHTML = ["users","interviews","completed","questions"].map(k => `<article><span>${k}</span><b>${r[k]}</b></article>`).join("") +
      `<article><span>Average score</span><b>${Number(r.average).toFixed(1)}</b></article>`;
  } catch (error) { toast(error.message, true); }
}

loadUsers();
loadQuestions();
loadReports();
