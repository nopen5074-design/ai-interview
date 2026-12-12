window.api = async function(path, options={}) {
  const isFormData = options.body instanceof FormData;
  const response = await fetch(path, {
    headers: isFormData ? {} : {"Content-Type": "application/json", ...(options.headers || {})},
    credentials: "same-origin",
    ...options,
  });
  let data;
  try { data = await response.json(); } catch (_) { data = {ok:false,error:"The server returned an invalid response."}; }
  if (!response.ok || data.ok === false) throw new Error(data.error || "Request failed.");
  return data;
};

window.toast = function(message, error=false) {
  const element = document.querySelector("#toast");
  element.textContent = message;
  element.className = "toast show" + (error ? " error" : "");
  setTimeout(() => element.className = "toast", 3200);
};

document.querySelectorAll(".toggle-password").forEach(button => {
  button.addEventListener("click", () => {
    const input = button.previousElementSibling;
    input.type = input.type === "password" ? "text" : "password";
    button.textContent = input.type === "password" ? "Show" : "Hide";
  });
});

const logout = document.querySelector("#logout");
if (logout) logout.addEventListener("click", async () => {
  try { await api("/api/logout", {method:"POST", body:"{}"}); location.href="/"; }
  catch (error) { toast(error.message, true); }
});

const menu = document.querySelector(".menu-toggle");
if (menu) menu.addEventListener("click", () => document.querySelector(".sidebar").classList.toggle("open"));
