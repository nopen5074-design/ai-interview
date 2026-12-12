document.querySelector("#profile-form").addEventListener("submit", async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  try {
    await api("/api/profile", {method:"PUT", body:JSON.stringify(data)});
    toast("Profile updated.");
  } catch (error) { toast(error.message, true); }
});
