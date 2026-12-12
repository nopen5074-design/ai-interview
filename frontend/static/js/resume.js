const resumeForm = document.querySelector("#resume-form");
const statusElement = document.querySelector("#resume-status");
const detailsElement = document.querySelector("#resume-details");
const actionsElement = document.querySelector("#resume-actions");
const deleteButton = document.querySelector("#delete-resume");

function renderResume(resume, analysis) {
  if (!resume) {
    statusElement.textContent = "No resume uploaded";
    statusElement.className = "status";
    detailsElement.innerHTML = '<p>Upload a PDF, DOCX or TXT resume to generate personalized questions.</p>';
    actionsElement.classList.add("hidden");
    return;
  }
  statusElement.textContent = resume.status === "analyzed" ? "Analysis ready" : resume.status;
  statusElement.className = "status " + resume.status;
  detailsElement.innerHTML = `
    <div class="resume-file"><b>${resume.original_name}</b><span>${resume.file_type.toUpperCase()} · ${(resume.file_size/1024).toFixed(1)} KB</span></div>
    ${analysis ? `
      <div class="resume-insights">
        <p><b>Skills</b> ${analysis.skills.join(", ") || "No technical skills detected"}</p>
        <p><b>Projects</b> ${analysis.projects.map(project => project.name).join(", ") || "No projects detected"}</p>
        <p><b>Experience</b> ${analysis.work_experience.length + analysis.internships.length} entries</p>
      </div>` : '<p>Resume analysis is unavailable.</p>'}
  `;
  actionsElement.classList.remove("hidden");
  actionsElement.dataset.resumeId = resume.resume_id;
}

async function loadResume() {
  try {
    const result = await api("/api/resume");
    renderResume(result.resume, result.analysis);
  } catch (error) {
    statusElement.textContent = "Unable to load resume";
    toast(error.message, true);
  }
}

resumeForm.addEventListener("submit", async event => {
  event.preventDefault();
  const formData = new FormData(resumeForm);
  statusElement.textContent = "Uploading...";
  try {
    const result = await api("/api/resume/upload", {
      method:"POST",
      body:formData,
      headers:{},
    });
    renderResume(result.resume, result.analysis);
    toast("Resume uploaded and analyzed.");
  } catch (error) {
    statusElement.textContent = "Upload failed";
    toast(error.message, true);
  }
});

deleteButton.addEventListener("click", async () => {
  const resumeId = actionsElement.dataset.resumeId;
  if (!resumeId || !confirm("Delete your current resume?")) return;
  try {
    await api(`/api/resume/${resumeId}`, {method:"DELETE", body:"{}"});
    renderResume(null, null);
    toast("Resume deleted.");
  } catch (error) { toast(error.message, true); }
});

loadResume();
