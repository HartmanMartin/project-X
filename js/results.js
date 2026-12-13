const resultQuizTitle = document.getElementById("resultQuizTitle");
const scorePercentEl = document.getElementById("scorePercent");
const scoreFractionEl = document.getElementById("scoreFraction");
const timeSpentEl = document.getElementById("timeSpent");
const resultDifficultyEl = document.getElementById("resultDifficulty");
const reviewList = document.getElementById("reviewList");
const retakeBtn = document.getElementById("retakeBtn");
const exportJsonBtn = document.getElementById("exportJsonBtn");
const printPdfBtn = document.getElementById("printPdfBtn");

let resultData = null;

function formatTime(totalSeconds) {
  const mins = String(Math.floor(totalSeconds / 60)).padStart(2, "0");
  const secs = String(totalSeconds % 60).padStart(2, "0");
  return `${mins}:${secs}`;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function loadResults() {
  const raw = localStorage.getItem("latestQuizResult");
  if (!raw) {
    window.location.href = "dashboard.html";
    return;
  }

  try {
    resultData = JSON.parse(raw);
  } catch {
    window.location.href = "dashboard.html";
    return;
  }

  const { quiz, userAnswers, correctCount, total, scorePercent, elapsedSeconds } = resultData;

  resultQuizTitle.textContent = quiz.title || "Quiz Results";
  scorePercentEl.textContent = `${scorePercent}%`;
  scoreFractionEl.textContent = `${correctCount} / ${total} Correct`;
  timeSpentEl.textContent = formatTime(elapsedSeconds || 0);
  resultDifficultyEl.textContent = quiz.difficulty || "Medium";

  renderReview(quiz.questions, userAnswers);
}

function renderReview(questions, userAnswers) {
  reviewList.innerHTML = "";
  const letters = ["A", "B", "C", "D", "E", "F"];

  questions.forEach((q, idx) => {
    const selectedIdx = userAnswers[idx];
    const isCorrect = selectedIdx === q.correctIndex;

    const card = document.createElement("article");
    card.className = `review-card ${isCorrect ? "correct-card" : "wrong-card"}`;

    const optionsHtml = q.options
      .map((opt, optIdx) => {
        let cls = "review-option";
        let tag = "";
        if (optIdx === q.correctIndex) {
          cls += " opt-correct";
          tag = " ✓ Correct Answer";
        } else if (optIdx === selectedIdx && !isCorrect) {
          cls += " opt-wrong";
          tag = " ✕ Your Answer";
        }
        return `<div class="${cls}"><strong>${letters[optIdx] || optIdx + 1}.</strong> ${escapeHtml(opt)}<span>${tag}</span></div>`;
      })
      .join("");

    card.innerHTML = `
      <span class="review-status ${isCorrect ? "status-correct" : "status-wrong"}">
        ${isCorrect ? "✓ Correct" : selectedIdx === null ? "⚠ Unanswered" : "✕ Incorrect"}
      </span>
      <h3>${idx + 1}. ${escapeHtml(q.question)}</h3>
      <div class="review-options">${optionsHtml}</div>
      <div class="explanation-box">
        <strong>AI Explanation:</strong> ${escapeHtml(q.explanation || "No explanation provided.")}
      </div>
    `;

    reviewList.appendChild(card);
  });
}

retakeBtn.addEventListener("click", () => {
  if (!resultData || !resultData.quiz) return;
  localStorage.setItem("activeQuiz", JSON.stringify(resultData.quiz));
  window.location.href = `quiz.html?id=${resultData.quiz.id || "retake"}`;
});

exportJsonBtn.addEventListener("click", () => {
  if (!resultData || !resultData.quiz) return;
  const blob = new Blob([JSON.stringify(resultData.quiz, null, 2)], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${(resultData.quiz.title || "quiz").toLowerCase().replace(/\s+/g, "-")}.json`;
  a.click();
  URL.revokeObjectURL(url);
});

printPdfBtn.addEventListener("click", () => {
  window.print();
});

loadResults();
