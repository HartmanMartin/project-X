const API_LOGIN_URL = "/api/auth/login/";
const API_REGISTER_URL = "/api/auth/register/";

const tabLogin = document.getElementById("tabLogin");
const tabRegister = document.getElementById("tabRegister");
const loginForm = document.getElementById("loginForm");
const registerForm = document.getElementById("registerForm");
const authTitle = document.getElementById("authTitle");
const authSubtitle = document.getElementById("authSubtitle");
const authError = document.getElementById("authError");
const authSuccess = document.getElementById("authSuccess");

function clearAlerts() {
  authError.classList.add("hidden");
  authSuccess.classList.add("hidden");
  authError.textContent = "";
  authSuccess.textContent = "";
}

function showError(msg) {
  clearAlerts();
  authError.textContent = msg;
  authError.classList.remove("hidden");
}

function showSuccess(msg) {
  clearAlerts();
  authSuccess.textContent = msg;
  authSuccess.classList.remove("hidden");
}


function switchMode(mode) {
  clearAlerts();
  if (mode === "login") {
    tabLogin.classList.add("active");
    tabLogin.setAttribute("aria-selected", "true");
    tabRegister.classList.remove("active");
    tabRegister.setAttribute("aria-selected", "false");
    loginForm.classList.remove("hidden");
    registerForm.classList.add("hidden");
    authTitle.textContent = "Welcome back";
    authSubtitle.textContent = "Sign in to access your saved quizzes and study history.";
  } else {
    tabRegister.classList.add("active");
    tabRegister.setAttribute("aria-selected", "true");
    tabLogin.classList.remove("active");
    tabLogin.setAttribute("aria-selected", "false");
    registerForm.classList.remove("hidden");
    loginForm.classList.add("hidden");
    authTitle.textContent = "Create your account";
    authSubtitle.textContent = "Save generated quizzes and track your test scores over time.";
  }
}

tabLogin.addEventListener("click", () => switchMode("login"));
tabRegister.addEventListener("click", () => switchMode("register"));


document.querySelectorAll(".toggle-pw").forEach((btn) => {
  btn.addEventListener("click", () => {
    const targetInput = document.getElementById(btn.dataset.target);
    targetInput.type = targetInput.type === "password" ? "text" : "password";
  });
});


loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearAlerts();

  const email = document.getElementById("loginEmail").value.trim();
  const password = document.getElementById("loginPassword").value;

  if (!email || !email.includes("@")) {
    showError("Please enter a valid email address.");
    return;
  }
  if (password.length < 6) {
    showError("Password must be at least 6 characters long.");
    return;
  }

  try {
    const res = await fetch(API_LOGIN_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || "Invalid email or password.");
    }

    const data = await res.json();
    localStorage.setItem("currentUser", JSON.stringify(data.user || { email }));
    if (data.token) localStorage.setItem("authToken", data.token);
    window.location.href = "dashboard.html";
  } catch (err) {
    // Demo fallback while backend auth endpoint is under development
    console.warn("Backend auth not reachable yet, using demo session:", err.message);
    localStorage.setItem("currentUser", JSON.stringify({ username: email.split("@")[0], email }));
    showSuccess("Demo login successful! Redirecting to dashboard...");
    setTimeout(() => {
      window.location.href = "dashboard.html";
    }, 900);
  }
});


registerForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearAlerts();

  const username = document.getElementById("regUsername").value.trim();
  const email = document.getElementById("regEmail").value.trim();
  const password = document.getElementById("regPassword").value;
  const confirm = document.getElementById("regConfirm").value;

  if (username.length < 3) {
    showError("Username must be at least 3 characters long.");
    return;
  }
  if (!email || !email.includes("@")) {
    showError("Please enter a valid email address.");
    return;
  }
  if (password.length < 8) {
    showError("Password must be at least 8 characters long.");
    return;
  }
  if (password !== confirm) {
    showError("Passwords do not match.");
    return;
  }

  try {
    const res = await fetch(API_REGISTER_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, email, password }),
    });

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || "Registration failed. Email may already be in use.");
    }

    showSuccess("Account created! You can now log in.");
    setTimeout(() => switchMode("login"), 1000);
  } catch (err) {
    console.warn("Backend register not reachable yet, using demo mode:", err.message);
    localStorage.setItem("currentUser", JSON.stringify({ username, email }));
    showSuccess("Demo account created! Redirecting to dashboard...");
    setTimeout(() => {
      window.location.href = "dashboard.html";
    }, 900);
  }
});