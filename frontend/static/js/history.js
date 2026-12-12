let historyRows = [];

async function loadHistory() {
  try {
    const result = await api("/api/history");
    historyRows = result.history;
    render();
  } catch (error) { toast(error.message, true); }
}

function render() {
  const search = document.querySelector("#history-search").value.toLowerCase();
  const role = document.querySelector("#role-filter").value;
  const difficulty = document.querySelector("#difficulty-filter").value;
  const sort = document.querySelector("#sort-filter").value;
  let rows = historyRows.filter(r =>
    (!search || (r.job_role+r.domain).toLowerCase().includes(search)) &&
    (!role || r.job_role === role) && (!difficulty || r.difficulty === difficulty)
  );
  rows.sort((a,b) => sort === "score" ? (b.total_score || 0)-(a.total_score || 0) : b.date.localeCompare(a.date));
  const container = document.querySelector("#history-table");
  if (!rows.length) { container.innerHTML = '<div class="empty"><b>No interviews found</b></div>'; return; }
  container.innerHTML = '<table><thead><tr><th>ID</th><th>Role</th><th>Domain</th><th>Difficulty</th><th>Date</th><th>Score</th><th>Status</th><th></th></tr></thead><tbody>' +
    rows.map(r => `<tr><td>${r.interview_id}</td><td>${r.job_role}</td><td>${r.domain}</td><td>${r.difficulty}</td><td>${r.date.slice(0,10)}</td><td>${r.total_score ?? "—"}</td><td>${r.status}</td><td><a class="table-action" href="${r.status==="completed"?"/report/":"/interview/"}${r.interview_id}">View</a></td></tr>`).join("") +
    "</tbody></table>";
}

["history-search","role-filter","difficulty-filter","sort-filter"].forEach(id => document.querySelector("#"+id).addEventListener("input", render));
loadHistory();
