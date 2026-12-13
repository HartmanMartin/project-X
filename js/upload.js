// Backend API endpoint (update this URL once the server endpoint is ready)
const API_GENERATE_URL = `${API_BASE_URL}/api/quizzes/generate/`;
const MAX_FILE_SIZE_MB = 25;
const ALLOWED_EXTENSIONS = ["pdf", "docx", "txt"];

const dropZone = document.getElementById("dropZone");
const fileInput = document.getElementById("fileInput");
const dropDefault = document.getElementById("dropDefault");
const filePreview = document.getElementById("filePreview");
const fileNameEl = document.getElementById("fileName");
const fileSizeEl = document.getElementById("fileSize");
const fileExtEl = document.getElementById("fileExt");
const removeFileBtn = document.getElementById("removeFileBtn");
const errorBox = document.getElementById("errorBox");
const form = document.getElementById("quizGeneratorForm");
const loadingState = document.getElementById("loadingState");
const loadingStep = document.getElementById("loadingStep");

let selectedFile = null;

function showError(message) {
  errorBox.textContent = message;
  errorBox.classList.remove("hidden");
}

function clearError() {
  errorBox.textContent = "";
  errorBox.classList.add("hidden");
}

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function handleFileSelect(file) {
  clearError();
  if (!file) return;

  const ext = file.name.split(".").pop().toLowerCase();
  if (!ALLOWED_EXTENSIONS.includes(ext)) {
    showError("Unsupported file type! Please select a PDF, DOCX, or TXT file.");
    return;
  }

  if (file.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
    showError(`File is too large! Maximum allowed size is ${MAX_FILE_SIZE_MB} MB.`);
    return;
  }

  selectedFile = file;
  fileNameEl.textContent = file.name;
  fileSizeEl.textContent = formatBytes(file.size);
  fileExtEl.textContent = ext.toUpperCase();

  dropDefault.classList.add("hidden");
  filePreview.classList.remove("hidden");
}

function resetFile() {
  selectedFile = null;
  fileInput.value = "";
  filePreview.classList.add("hidden");
  dropDefault.classList.remove("hidden");
  clearError();
}

// Click & keyboard support on drop zone
dropZone.addEventListener("click", (e) => {
  if (e.target !== removeFileBtn) fileInput.click();
});

dropZone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    fileInput.click();
  }
});

fileInput.addEventListener("change", () => {
  handleFileSelect(fileInput.files[0]);
});

removeFileBtn.addEventListener("click", (e) => {
  e.stopPropagation();
  resetFile();
});

// Drag & Drop events
["dragenter", "dragover"].forEach((evt) => {
  dropZone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropZone.classList.add("dragover");
  });
});

["dragleave", "drop"].forEach((evt) => {
  dropZone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropZone.classList.remove("dragover");
  });
});

dropZone.addEventListener("drop", (e) => {
  const file = e.dataTransfer.files[0];
  handleFileSelect(file);
});

// Form submission
form.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearError();

  if (!selectedFile) {
    showError("Please upload a document first (PDF, DOCX, or TXT).");
    return;
  }

  const formData = new FormData();
  formData.append("document", selectedFile);
  formData.append("question_count", document.getElementById("questionCount").value);
  formData.append("difficulty", document.getElementById("difficulty").value);
  formData.append("question_type", document.getElementById("questionType").value);
  formData.append("language", document.getElementById("language").value);

  loadingState.classList.remove("hidden");
  const steps = [
    "Extracting text from document...",
    "Analyzing and chunking content...",
    "Generating AI questions and explanations...",
  ];
  let stepIdx = 0;
  const stepTimer = setInterval(() => {
    stepIdx = (stepIdx + 1) % steps.length;
    loadingStep.textContent = steps[stepIdx];
  }, 1800);

  try {
    const token = localStorage.getItem("authToken");
    const response = await fetch(API_GENERATE_URL, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      const apiError = new Error(errorData.detail || "The server could not generate the quiz.");
      apiError.isApiError = true;
      throw apiError;
    }

    const data = await response.json();
    // Save generated quiz to localStorage so quiz.html can load it immediately
    localStorage.setItem("activeQuiz", JSON.stringify(data));
    window.location.href = `quiz.html?id=${data.id || "latest"}`;
  } catch (err) {
    if (err.isApiError) {
      showError(err.message);
      loadingState.classList.add("hidden");
      return;
    }
    // Fallback demo mode only when the backend cannot be reached.
    console.warn("Backend not reachable yet, loading demo quiz:", err.message);
    const demoQuiz = {
      id: "demo-1",
      title: selectedFile.name.replace(/\.[^/.]+$/, ""),
      difficulty: document.getElementById("difficulty").value,
      questions: [
        {
          id: 1,
          question: "Sample question based on your uploaded document (waiting for backend API)?",
          options: ["First answer option", "Second (correct) answer", "Third option", "Fourth option"],
          correctIndex: 1,
          explanation: "This is a sample explanation that will be generated by the AI service from your document.",
        },
      ],
    };
    localStorage.setItem("activeQuiz", JSON.stringify(demoQuiz));
    window.location.href = "quiz.html?id=demo-1";
  } finally {
    clearInterval(stepTimer);
  }
});