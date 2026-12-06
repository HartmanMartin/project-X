const API_QUIZZES_URL = "/api/quizzes/";

const quizGrid = document.getElementById("quizGrid");
const emptyState = document.getElementById("emptyState");
const searchInput = document.getElementById("searchInput");
const difficultyFilter = document.getElementById("difficultyFilter");
const statTotalQuizzes = document.getElementById("statTotalQuizzes");
const statCompleted = document.getElementById("statCompleted");
const statAvgScore = document.getElementById("statAvgScore");
const userBadge = document.getElementById("userBadge");
const authNavBtn = document.getElementById("authNavBtn");

let allQuizzes = [];


function initUserSession() {
  const rawUser = localStorage.getItem("currentUser");
  if (!rawUser) return;

  try {
    const user = JSON.parse(rawUser);
    userBadge.textContent = `@${user.username || user.email}`;
    userBadge.classList.remove("hidden");
    authNavBtn.textContent = "Log Out";
    authNavBtn.href = "#";
    authNavBtn.addEventListener("click", (e) => {
      e.preventDefault();
      localStorage.removeItem("currentUser");
      localStorage.removeItem("authToken");
      window.location.href = "login.html";
    });
  } catch {
    localStorage.removeItem("currentUser");
  }
}


function getDemoQuizzes() {
  const saved = JSON.parse(localStorage.getItem("savedQuizzes") || "[]");
  if (saved.length > 0) return saved;

  const defaults = [
    {
      id: "demo-101",
      title: "Introduction to Operating Systems",
      difficulty: "medium",
      questionCount: 10,
      lastScore: 80,
      createdAt: "2026-12-06",
      questions: [
        {
          id: 1,
          question: "Which component manages CPU scheduling and memory allocation?",
          options: ["Compiler", "Kernel", "File Explorer", "BIOS"],
          correctIndex: 1,
          explanation: "The OS kernel handles process scheduling, memory management, and hardware communication.",
        },
      ],
    },
    {
      id: "demo-102",
      title: "Database Normalization & SQL Basics",
      difficulty: "easy",
      questionCount: 5,
      lastScore: 100,
      createdAt: "2026-12-05",
      questions: [
        {
          id: 1,
          question: "Which normal form eliminates partial dependencies on a composite primary key?",
          options: ["1NF", "2NF", "3NF", "BCNF"],
          correctIndex: 1,
          explanation: "Second Normal Form (2NF) requires that all non-key attributes depend on the entire primary key.",
        },
      ],
    },
    {
      id: "demo-103",
      title: "Neural Networks & Backpropagation",
      difficulty: "hard",
      questionCount: 15,
      lastScore: null,
      createdAt: "2026-12-04",
      questions: [
        {
          id: 1,
          question: "What algorithm is used to compute gradients with respect to weights in a neural network?",
          options: ["K-Means", "Backpropagation", "A* Search", "PCA"],
          correctIndex: 1,
          explanation: "Backpropagation applies the chain rule to propagate error gradients backward through layers.",
        },
      ],
    },
  ];
  localStorage.setItem("savedQuizzes", JSON.stringify(defaults));
  return defaults;
}

function updateStats(quizzes) {
  statTotalQuizzes.textContent = quizzes.length;
  const completed = quizzes.filter((q) => typeof q.lastScore === "number");
  statCompleted.textContent = completed.length;

  if (completed.length === 0) {
    statAvgScore.textContent = "—";
  } else {
    const avg = Math.round(
      completed.reduce((sum, q) => sum + q.lastScore, 0) / completed.length
    );
    statAvgScore.textContent = `${avg}%`;
  }
}

function renderQuizzes(quizzes) {
  quizGrid.innerHTML = "";

  if (quizzes.length === 0) {
    emptyState.classList.remove("hidden");
    return;
  }
  emptyState.classList.add("hidden");

  quizzes.forEach((quiz) => {
    const diff = (quiz.difficulty || "medium").toLowerCase();
    const scoreText =
      typeof quiz.lastScore === "number"
        ? `Best score: ${quiz.lastScore}%`
        : "Not attempted yet";

    const card = document.createElement("article");
    card.className = "quiz-item";
    card.innerHTML = `
      <div>
        <div class="quiz-item-top">
          <h3>${escapeHtml(quiz.title)}</h3>
          <span class="diff-badge diff-${diff}">${diff}</span>
        </div>
        <div class="quiz-meta" style="margin-top: 0.7rem;">
          <span>📝 ${quiz.questionCount || quiz.questions?.length || 0} questions</span>
          <span>🏆 ${scoreText}</span>
          <span>📅 ${quiz.createdAt || "Recent"}</span>
        </div>
      </div>
      <div class="quiz-actions">
        <button type="button" class="btn btn-primary btn-sm start-btn" data-id="${quiz.id}">
          Start Quiz
        </button>
        <button type="button" class="btn-danger-ghost delete-btn" data-id="${quiz.id}" title="Delete quiz">
          🗑
        </button>
      </div>
    `;
    quizGrid.appendChild(card);
  });

  
  document.querySelectorAll(".start-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const selected = allQuizzes.find((q) => String(q.id) === btn.dataset.id);
      if (selected) {
        localStorage.setItem("activeQuiz", JSON.stringify(selected));
        window.location.href = `quiz.html?id=${selected.id}`;
      }
    });
  });

  
  document.querySelectorAll(".delete-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.id;
      allQuizzes = allQuizzes.filter((q) => String(q.id) !== id);
      localStorage.setItem("savedQuizzes", JSON.stringify(allQuizzes));
      updateStats(allQuizzes);
      applyFilters();

      
      fetch(`${API_QUIZZES_URL}${id}/`, { method: "DELETE" }).catch(() => {});
    });
  });
}

function applyFilters() {
  const query = searchInput.value.trim().toLowerCase();
  const diff = difficultyFilter.value;

  const filtered = allQuizzes.filter((q) => {
    const matchesText = q.title.toLowerCase().includes(query);
    const matchesDiff = diff === "all" || (q.difficulty || "").toLowerCase() === diff;
    return matchesText && matchesDiff;
  });

  renderQuizzes(filtered);
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

async function loadQuizzes() {
  try {
    const token = localStorage.getItem("authToken");
    const res = await fetch(API_QUIZZES_URL, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error("Backend not ready");
    allQuizzes = await res.json();
  } catch {
    allQuizzes = getDemoQuizzes();
  }

  updateStats(allQuizzes);
  renderQuizzes(allQuizzes);
}

searchInput.addEventListener("input", applyFilters);
difficultyFilter.addEventListener("change", applyFilters);

initUserSession();
loadQuizzes();