const form = document.querySelector("#loginForm");
const feedback = document.querySelector("#loginFeedback");
const button = document.querySelector("#loginButton");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  feedback.textContent = "";
  button.disabled = true;
  const formData = new FormData(form);
  try {
    const response = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: formData.get("username"),
        password: formData.get("password"),
      }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Não foi possível entrar.");
    window.location.assign(result.user.role === "admin" ? "/admin" : "/analytics");
  } catch (error) {
    feedback.textContent = error.message;
    button.disabled = false;
  }
});
