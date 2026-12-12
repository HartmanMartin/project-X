# QuizMaker AI — Integrated Frontend

This folder combines the original **quiz maker frontend (3)** project with the quiz-taking and results pages/scripts from **quizmaker-frontend2**. The original main frontend files are retained; the second archive's pages and supporting styles/scripts are added.

## Run locally

1. Extract this folder.
2. Open a terminal in this folder.
3. Run a local static server:
   - Python: `python -m http.server 5500`
   - Or use the VS Code Live Server extension.
4. Open `http://localhost:5500` and start at `index.html`.

## Included pages

- `index.html` — document upload and quiz setup
- `dashboard.html` — saved quizzes
- `login.html` — login / registration UI
- `quiz.html` — take a quiz
- `results.html` — score and answer review

## Backend note

The frontend can be opened locally and the existing demo fallbacks/localStorage behavior remain available. Real AI quiz generation, server authentication, and server-side quiz saving require the backend API expected by the original project. `js/config.js` defines `API_BASE_URL` as an empty string (same-origin). If your backend is hosted separately, set `window.API_BASE_URL` to its base URL before `config.js` is loaded.
