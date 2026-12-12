const API_SUBMIT_BASE = `${API_BASE_URL}/api/quizzes/`;

const quizTitleEl = document.getElementById("quizTitle");
const quizDiffBadge = document.getElementById("quizDiffBadge");
const timerDisplay = document.getElementById("timerDisplay");
const questionCounter = document.getElementById("questionCounter");
const answeredCounter = document.getElementById("answeredCounter");
const progressFill = document.getElementById("progressFill");
const questionDots = document.getElementById("questionDots");
const questionCard = document.getElementById("questionCard");
const questionText = document.getElementById("questionText");
const optionsList = document.getElementById("optionsList");
const prevBtn = document.getElementById("prevBtn");
const nextBtn = document.getElementById("nextBtn");
const submitQuizBtn = document.getElementById("submitQuizBtn");
const noQuizState = document.getElementById("noQuizState");

let quiz = null;
let currentIndex = 0;
let userAnswers = [];
let elapsedSeconds = 0;
let timerInterval = null;

function formatTime(totalSeconds) {
  const mins = String(Math.floor(totalSeconds / 60)).padStart(2, "0");
  const secs = String(totalSeconds % 60).padStart(2, "0");
  return `${mins}:${secs}`;
}

function startTimer() {
  timerInterval = setInterval(() => {
    elapsedSeconds += 1;
    timerDisplay.textContent = formatTime(elapsedSeconds);
  }, 1000);
}

function loadActiveQuiz() {
  const raw = localStorage.getItem("activeQuiz");
  if (!raw) {
    showEmptyState();
    return;
  }

  try {
    quiz = JSON.parse(raw);
    if (!quiz || !Array.isArray(quiz.questions) || quiz.questions.length === 0) {
      showEmptyState();
      return;
    }
  } catch {
    showEmptyState();
    return;
  }

  userAnswers = new Array(quiz.questions.length).fill(null);
  quizTitleEl.textContent = quiz.title || "Practice Quiz";

  const diff = (quiz.difficulty || "medium").toLowerCase();
  quizDiffBadge.textContent = diff;
  quizDiffBadge.className = `diff-badge diff-${diff}`;

  renderDots();
  renderQuestion();
  startTimer();
}

function showEmptyState() {
  questionCard.classList.add("hidden");
  document.querySelector(".progress-wrapper").classList.add("hidden");
  document.querySelector(".quiz-top-bar").classList.add("hidden");
  questionDots.classList.add("hidden");
  noQuizState.classList.remove("hidden");
}

function renderDots() {
  questionDots.innerHTML = "";
  quiz.questions.forEach((_, idx) => {
    const dot = document.createElement("button");
    dot.type = "button";
    dot.className = "q-dot";
    dot.textContent = idx + 1;
    if (userAnswers[idx] !== null) dot.classList.add("answered");
    if (idx === currentIndex) dot.classList.add("active");
    dot.addEventListener("click", () => {
      currentIndex = idx;
      renderQuestion();
    });
    questionDots.appendChild(dot);
  });
}

function updateProgress() {
  const total = quiz.questions.length;
  const answeredCount = userAnswers.filter((a) => a !== null).length;
  const percent = Math.round(((currentIndex + 1) / total) * 100);

  questionCounter.textContent = `Question ${currentIndex + 1} of ${total}`;
  answeredCounter.textContent = `${answeredCount} of ${total} answered`;
  progressFill.style.width = `${percent}%`;
}

function renderQuestion() {
  const q = quiz.questions[currentIndex];
  const letters = ["A", "B", "C", "D", "E", "F"];

  questionText.textContent = `${currentIndex + 1}. ${q.question}`;
  optionsList.innerHTML = "";

  q.options.forEach((optText, optIdx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "option-btn";
    if (userAnswers[currentIndex] === optIdx) {
      btn.classList.add("selected");
    }

    const letterSpan = document.createElement("span");
    letterSpan.className = "option-letter";
    letterSpan.textContent = letters[optIdx] || optIdx + 1;

    const textSpan = document.createElement("span");
    textSpan.textContent = optText;

    btn.appendChild(letterSpan);
    btn.appendChild(textSpan);

    btn.addEventListener("click", () => {
      userAnswers[currentIndex] = optIdx;
      renderQuestion();
      renderDots();
    });

    optionsList.appendChild(btn);
  });

  prevBtn.disabled = currentIndex === 0;

  const isLast = currentIndex === quiz.questions.length - 1;
  if (isLast) {
    nextBtn.classList.add("hidden");
    submitQuizBtn.classList.remove("hidden");
  } else {
    nextBtn.classList.remove("hidden");
    submitQuizBtn.classList.add("hidden");
  }

  updateProgress();
  renderDots();
}

prevBtn.addEventListener("click", () => {
  if (currentIndex > 0) {
    currentIndex -= 1;
    renderQuestion();
  }
});

nextBtn.addEventListener("click", () => {
  if (currentIndex < quiz.questions.length - 1) {
    currentIndex += 1;
    renderQuestion();
  }
});

submitQuizBtn.addEventListener("click", async () => {
  clearInterval(timerInterval);

  let correctCount = 0;
  quiz.questions.forEach((q, idx) => {
    if (userAnswers[idx] === q.correctIndex) {
      correctCount += 1;
    }
  });

  const total = quiz.questions.length;
  const scorePercent = Math.round((correctCount / total) * 100);

  const resultPayload = {
    quiz,
    userAnswers,
    correctCount,
    total,
    scorePercent,
    elapsedSeconds,
    submittedAt: new Date().toISOString(),
  };

  localStorage.setItem("latestQuizResult", JSON.stringify(resultPayload));

  const savedQuizzes = JSON.parse(localStorage.getItem("savedQuizzes") || "[]");
  const existingIdx = savedQuizzes.findIndex((item) => String(item.id) === String(quiz.id));
  if (existingIdx !== -1) {
    savedQuizzes[existingIdx].lastScore = Math.max(
      savedQuizzes[existingIdx].lastScore || 0,
      scorePercent
    );
  } else {
    savedQuizzes.unshift({
      id: quiz.id || `quiz-${Date.now()}`,
      title: quiz.title || "Generated Quiz",
      difficulty: quiz.difficulty || "medium",
      questionCount: total,
      lastScore: scorePercent,
      createdAt: new Date().toISOString().split("T")[0],
      questions: quiz.questions,
    });
  }
  localStorage.setItem("savedQuizzes", JSON.stringify(savedQuizzes));

  try {
    const token = localStorage.getItem("authToken");
    await fetch(`${API_SUBMIT_BASE}${quiz.id}/submit/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({
        answers: userAnswers,
        score: scorePercent,
        time_seconds: elapsedSeconds,
      }),
    });
  } catch {
  }

  window.location.href = `results.html?id=${quiz.id || "latest"}`;
});

loadActiveQuiz();
