async function submitAuth(form, endpoint) {
  const data = Object.fromEntries(new FormData(form));
  try {
    const result = await api(endpoint, {method:"POST", body:JSON.stringify(data)});
    location.href = result.redirect;
  } catch (error) { toast(error.message, true); }
}

const loginForm = document.querySelector("#login-form");
if (loginForm) loginForm.addEventListener("submit", event => {
  event.preventDefault();
  submitAuth(loginForm, "/api/login");
});

const registerForm = document.querySelector("#register-form");
if (registerForm) registerForm.addEventListener("submit", event => {
  event.preventDefault();
  submitAuth(registerForm, "/api/register");
});
