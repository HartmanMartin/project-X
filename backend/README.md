# QuizForge backend (Part A: server and data)

Flask server that receives a document, extracts its text, asks the AI service for a quiz, stores quizzes and results in SQLite, and serves the history.

## Run it

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

The server starts on http://localhost:5000. Check it: http://localhost:5000/api/health

Run the tests:

```bash
python -m pytest
```

## Files

| File | Owner | What it does |
|------|-------|--------------|
| `app.py` | Part A | Flask app, routes, validation, error handlers, CORS |
| `extract.py` | Part A | Text extraction from PDF, DOCX, TXT |
| `database.py` | Part A | SQLite tables and queries |
| `ai_service.py` | Part B | `generate_quiz()` (currently a stub with fake questions) |
| `tests/test_api.py` | Part A | Automated tests for all routes |
| `tests/test_database.py` | Part A | Tests for the database rules (foreign keys, cascade delete) |
| `.env.example` | both | Example settings (copy to `.env`) |
| `API_TESTS.md` | Part A | `curl` commands to try every route by hand |

## API

All errors have the same shape: `{ "error": "message" }`.

### Routes used by the front end (project-X)

**POST `/api/quizzes/generate/`**: multipart form with `document` (file), `question_count` (5, 10, 15 or 20), `difficulty` (easy, medium, hard), `question_type` (mcq, true_false, mixed), `language` (en, hu). Returns 201:
```json
{
  "id": 1, "title": "file name", "difficulty": "easy", "questionCount": 5,
  "lastScore": null, "createdAt": "2026-12-07",
  "questions": [
    { "id": 1, "question": "...", "options": ["A", "B", "C", "D"], "correctIndex": 0, "explanation": "..." }
  ]
}
```

**GET `/api/quizzes/`**: list of saved quizzes in the same shape (`lastScore` = best score in percent, or `null`).

**GET `/api/quizzes/<id>/`**: one quiz in the same shape. 404 if it does not exist.

**PATCH `/api/quizzes/<id>/`**: rename a quiz. Body `{ "title": "New title" }` (1 to 100 characters). Returns the updated quiz, 400 for a bad title, 404 if the quiz does not exist.

**DELETE `/api/quizzes/<id>/`**: deletes a quiz and its results. Returns 204, or 404 if it does not exist.

**GET `/api/quizzes/<id>/attempts/`**: all attempts of one quiz, newest first:
```json
[ { "score": 4, "total": 5, "percent": 80, "date": "2026-12-07" } ]
```

**POST `/api/quizzes/<id>/share/`**: makes a quiz public. Returns `{ "token": "...", "path": "/api/shared/<token>/" }`. Calling it again returns the same link.

**DELETE `/api/quizzes/<id>/share/`**: makes the quiz private again (204).

**GET `/api/shared/<token>/`**: the public quiz, no login needed. It does not include the owner's score or the token. 404 if the link is wrong or sharing was switched off.

**GET `/api/stats`**: numbers for the dashboard:
```json
{ "totalQuizzes": 2, "attempts": 2, "completedQuizzes": 1, "averageScore": 60 }
```
`averageScore` is a percent, or `null` when there are no attempts.

The front end uses relative URLs (`/api/...`), so it must be served by this server. Start it with:
```bash
FRONTEND_DIR=/path/to/front-end-folder python app.py
```
and open http://localhost:5000. Not implemented yet: `/api/auth/login/` and `/api/auth/register/` (the front end falls back to a demo login).

### Simple JSON routes

### POST `/api/upload`
Multipart form with a `file` field (`.pdf`, `.docx`, `.txt`, max 10 MB).
Returns `{ "text": "extracted text" }`.
Errors: 400 (no file, wrong type, empty, unreadable), 413 (too large).

### POST `/api/generate`
```json
{ "text": "...", "numQuestions": 10, "difficulty": "medium" }
```
`numQuestions`: 5, 10 or 15. `difficulty`: easy, medium or hard.

Returns:
```json
{
  "quizId": 1,
  "questions": [
    { "question": "...", "options": ["A", "B", "C", "D"], "answer": 0, "explanation": "..." }
  ]
}
```
Errors: 400 (bad input), 413 (text too long), 502 (AI failed or returned an invalid quiz), 500.

### GET `/api/history`
```json
[ { "quizId": 1, "title": "...", "score": 8, "total": 10, "date": "2026-12-06" } ]
```

### POST `/api/history`
```json
{ "quizId": 1, "score": 8, "total": 10 }
```
Returns 201 `{ "message": "Result saved." }`. Errors: 400 (bad numbers), 404 (unknown quizId).

## For Part B (AI)

Implemented in `ai_service.py` and `prompts.py` using the Google Gemini API (`gemini-3.5-flash-lite`).

- Splits long documents into chunks (`chunk_text`) to stay within model limits.
- Supports `mcq`, `true_false`, and `mixed` question types in English (`en`) and Hungarian (`hu`).
- Validates the returned JSON structure and retries once on failure or timeout, raising `AIServiceError` if generation still fails.

## Settings (environment variables)

Create a `.env` file inside the `backend/` folder (never commit it):

- `GEMINI_API_KEY`: **Required** for real AI quiz generation (get a key from Google AI Studio).
- `QUIZFORGE_DB`: Optional path of the SQLite file (default `backend/quizforge.db`).
- `CORS_ORIGIN`: Optional allowed front-end origin (default `*`, which allows everything).
- `LOG_LEVEL`: `DEBUG`, `INFO`, `WARNING` or `ERROR` (default `INFO`). Bad requests are logged as warnings, server and AI errors as errors.
- `FRONTEND_DIR`: Folder of the front end, if this server should serve it too.

See `.env.example` for all settings.
