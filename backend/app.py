"""QuizForge backend - Part A (server and data).

Routes used by the front end (project-X):
  POST   /api/quizzes/generate/   multipart: document, question_count, difficulty,
                                  question_type, language -> the generated quiz
  GET    /api/quizzes/            all saved quizzes (dashboard)
  GET    /api/quizzes/<id>/       one quiz (used when starting a quiz)
  GET    /api/quizzes/<id>/attempts/  all attempts of one quiz, newest first
  POST   /api/quizzes/<id>/share/     make a quiz public, returns {"token", "path"}
  DELETE /api/quizzes/<id>/share/     make it private again
  GET    /api/shared/<token>/         the public quiz (no login needed)
  PATCH  /api/quizzes/<id>/       rename a quiz {"title": "..."}
  DELETE /api/quizzes/<id>/       delete a quiz

Simple JSON routes (kept from the first API contract, also covered by tests):
  GET  /api/health
  GET  /api/stats       dashboard numbers (quizzes, attempts, average score)
  POST /api/upload      file -> {"text": "..."}
  POST /api/generate    {"text", "numQuestions", "difficulty"} -> {"quizId", "questions"}
  GET  /api/history     list of finished quizzes
  POST /api/history     save a finished quiz {"quizId", "score", "total"}

Run:  python app.py   (server starts on http://localhost:5000)
To serve the front end from the same server, set FRONTEND_DIR to its folder.
"""
import inspect
import logging
import os
import secrets
from datetime import datetime

from flask import Flask, jsonify, request, send_from_directory

import database
from ai_service import AIServiceError, generate_quiz
from extract import ExtractionError, extract_text, is_allowed

MAX_FILE_BYTES = 10 * 1024 * 1024      # 10 MB upload limit
MAX_TEXT_CHARS = 200_000               # longest text we accept
MAX_TITLE_CHARS = 100                  # longest quiz title
ALLOWED_QUESTION_COUNTS = (5, 10, 15, 20)
ALLOWED_DIFFICULTIES = ("easy", "medium", "hard")
ALLOWED_QUESTION_TYPES = ("mcq", "true_false", "mixed")
ALLOWED_LANGUAGES = ("en", "hu")


class ApiError(Exception):
    """Raised inside a route to return {"error": message} with a status code."""

    def __init__(self, message, status):
        super().__init__(message)
        self.message = message
        self.status = status


def error(message, status):
    """Every error uses the same JSON shape: {"error": "message"}."""
    return jsonify({"error": message}), status


def create_app():
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(message)s",
    )
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_BYTES + 1024 * 1024  # room for form data
    database.init_db()

    # ---------- CORS (lets the front end on another port call this server) ----------
    allowed_origin = os.environ.get("CORS_ORIGIN", "*")

    @app.after_request
    def add_cors_headers(response):
        response.headers["Access-Control-Allow-Origin"] = allowed_origin
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, DELETE, OPTIONS"
        return response

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'",
        )
        return response

    # ---------- Shared helpers ----------
    def read_upload(file):
        """Validate an uploaded file and return its text."""
        if file is None or not file.filename:
            raise ApiError("No file was uploaded.", 400)
        if not is_allowed(file.filename):
            raise ApiError("Unsupported file type. Use PDF, DOCX or TXT.", 400)
        data = file.read()
        if len(data) == 0:
            raise ApiError("The file is empty.", 400)
        if len(data) > MAX_FILE_BYTES:
            raise ApiError("The file is too large (maximum 10 MB).", 413)
        try:
            text = extract_text(file.filename, data)
        except ExtractionError as exc:
            raise ApiError(str(exc), 400)
        if len(text) > MAX_TEXT_CHARS:
            raise ApiError("The document is too long. Please use a shorter one.", 413)
        return text

    def make_quiz(text, num_questions, difficulty, title, question_type=None, language=None):
        """Call the AI service, check the result, save it, return (quiz_id, questions)."""
        # question_type and language are passed on only if Part B's function accepts them.
        wanted = {"question_type": question_type, "language": language}
        accepted = inspect.signature(generate_quiz).parameters
        extra = {k: v for k, v in wanted.items() if v is not None and k in accepted}
        try:
            questions = generate_quiz(text, num_questions, difficulty, **extra)
        except AIServiceError as exc:
            raise ApiError(f"The AI could not create the quiz: {exc}", 502)
        except Exception:
            app.logger.exception("Unexpected error in generate_quiz")
            raise ApiError("Something went wrong while creating the quiz.", 500)

        if not _questions_look_valid(questions):
            raise ApiError("The AI returned an invalid quiz. Please try again.", 502)
        quiz_id = database.save_quiz(title, difficulty, questions)
        return quiz_id, questions

    def frontend_quiz(quiz):
        """Convert a stored quiz to the shape the front end (project-X) uses."""
        return {
            "id": quiz["quizId"],
            "title": quiz["title"],
            "difficulty": quiz["difficulty"],
            "questionCount": len(quiz["questions"]),
            "lastScore": quiz.get("lastScore"),
            "createdAt": quiz.get("createdAt", ""),
            "isPublic": bool(quiz.get("shareToken")),
            "shareToken": quiz.get("shareToken"),
            "questions": [
                {
                    "id": i + 1,
                    "question": q["question"],
                    "options": q["options"],
                    "correctIndex": q["answer"],
                    "explanation": q.get("explanation", ""),
                }
                for i, q in enumerate(quiz["questions"])
            ],
        }

    # ---------- Front-end routes ----------
    @app.post("/api/quizzes/generate/")
    def quizzes_generate():
        file = request.files.get("document")
        text = read_upload(file)

        try:
            num_questions = int(request.form.get("question_count", 10))
        except ValueError:
            num_questions = 0
        if num_questions not in ALLOWED_QUESTION_COUNTS:
            raise ApiError("question_count must be 5, 10, 15 or 20.", 400)
        difficulty = request.form.get("difficulty", "medium")
        if difficulty not in ALLOWED_DIFFICULTIES:
            raise ApiError("difficulty must be easy, medium or hard.", 400)
        question_type = request.form.get("question_type", "mcq")
        if question_type not in ALLOWED_QUESTION_TYPES:
            raise ApiError("question_type must be mcq, true_false or mixed.", 400)
        language = request.form.get("language", "en")
        if language not in ALLOWED_LANGUAGES:
            raise ApiError("language must be en or hu.", 400)

        title = os.path.splitext(file.filename)[0] or "Untitled quiz"
        quiz_id, questions = make_quiz(text, num_questions, difficulty, title, question_type, language)
        quiz = database.get_quiz(quiz_id)
        return jsonify(frontend_quiz(quiz)), 201

    def _parse_pagination():
        """Parse optional limit (1..100) and offset (>= 0) query parameters."""
        raw_limit = request.args.get("limit")
        raw_offset = request.args.get("offset")
        if raw_limit is None and raw_offset is None:
            return None, 0

        limit = 50
        if raw_limit is not None:
            try:
                limit = int(raw_limit)
            except ValueError:
                raise ApiError("limit must be an integer between 1 and 100.", 400)
            if not 1 <= limit <= 100:
                raise ApiError("limit must be an integer between 1 and 100.", 400)

        offset = 0
        if raw_offset is not None:
            try:
                offset = int(raw_offset)
            except ValueError:
                raise ApiError("offset must be a non-negative integer.", 400)
            if offset < 0:
                raise ApiError("offset must be a non-negative integer.", 400)

        return limit, offset

    @app.get("/api/quizzes/")
    def quizzes_list():
        limit, offset = _parse_pagination()
        return jsonify([frontend_quiz(q) for q in database.list_quizzes(limit=limit, offset=offset)])

    @app.get("/api/quizzes/<int:quiz_id>/")
    def quizzes_get(quiz_id):
        quiz = database.get_quiz(quiz_id)
        if quiz is None:
            raise ApiError("Quiz not found.", 404)
        return jsonify(frontend_quiz(quiz))

    @app.post("/api/quizzes/<int:quiz_id>/share/")
    def quizzes_share(quiz_id):
        quiz = database.get_quiz(quiz_id)
        if quiz is None:
            raise ApiError("Quiz not found.", 404)
        token = quiz["shareToken"] or secrets.token_urlsafe(8)
        database.set_share_token(quiz_id, token)
        return jsonify({"token": token, "path": f"/api/shared/{token}/"})

    @app.delete("/api/quizzes/<int:quiz_id>/share/")
    def quizzes_unshare(quiz_id):
        if not database.clear_share_token(quiz_id):
            raise ApiError("Quiz not found.", 404)
        return "", 204

    @app.get("/api/shared/<token>/")
    def shared_quiz(token):
        quiz = database.get_quiz_by_token(token)
        if quiz is None:
            raise ApiError("This quiz is not shared or the link is wrong.", 404)
        public = frontend_quiz(quiz)
        # A stranger must not see the owner's score or the secret token.
        public.pop("lastScore")
        public.pop("shareToken")
        return jsonify(public)

    @app.get("/api/quizzes/<int:quiz_id>/attempts/")
    def quizzes_attempts(quiz_id):
        if database.get_quiz(quiz_id) is None:
            raise ApiError("Quiz not found.", 404)
        return jsonify(database.get_attempts(quiz_id))

    @app.patch("/api/quizzes/<int:quiz_id>/")
    def quizzes_rename(quiz_id):
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            raise ApiError("Request body must be JSON.", 400)
        title = body.get("title")
        if not isinstance(title, str) or not title.strip():
            raise ApiError("title must be a non-empty text.", 400)
        title = title.strip()
        if len(title) > MAX_TITLE_CHARS:
            raise ApiError(f"title is too long (maximum {MAX_TITLE_CHARS} characters).", 400)
        if not database.rename_quiz(quiz_id, title):
            raise ApiError("Quiz not found.", 404)
        return jsonify(frontend_quiz(database.get_quiz(quiz_id)))

    @app.delete("/api/quizzes/<int:quiz_id>/")
    def quizzes_delete(quiz_id):
        if not database.delete_quiz(quiz_id):
            raise ApiError("Quiz not found.", 404)
        return "", 204

    # ---------- Simple JSON routes ----------
    @app.get("/api/stats")
    def stats():
        return jsonify(database.get_stats())

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.post("/api/upload")
    def upload():
        return jsonify({"text": read_upload(request.files.get("file"))})

    @app.post("/api/generate")
    def generate():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            raise ApiError("Request body must be JSON.", 400)

        text = body.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ApiError("Text is empty. Upload a file or paste some text.", 400)
        text = text.strip()
        if len(text) > MAX_TEXT_CHARS:
            raise ApiError("The text is too long. Please use a shorter one.", 413)

        num_questions = body.get("numQuestions", 10)
        if isinstance(num_questions, bool) or num_questions not in ALLOWED_QUESTION_COUNTS:
            raise ApiError("numQuestions must be 5, 10, 15 or 20.", 400)
        difficulty = body.get("difficulty", "medium")
        if difficulty not in ALLOWED_DIFFICULTIES:
            raise ApiError("difficulty must be easy, medium or hard.", 400)

        title = " ".join(text.split())[:50]
        quiz_id, questions = make_quiz(text, num_questions, difficulty, title)
        return jsonify({"quizId": quiz_id, "questions": questions})

    @app.get("/api/history")
    def history_list():
        limit, offset = _parse_pagination()
        return jsonify(database.get_history(limit=limit, offset=offset))

    @app.post("/api/history")
    def history_save():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            raise ApiError("Request body must be JSON.", 400)

        quiz_id = body.get("quizId")
        score = body.get("score")
        total = body.get("total")
        if not all(_is_int(v) for v in (quiz_id, score, total)):
            raise ApiError("quizId, score and total must be whole numbers.", 400)
        if total <= 0 or score < 0 or score > total:
            raise ApiError("score must be between 0 and total.", 400)
        if database.get_quiz(quiz_id) is None:
            raise ApiError("Quiz not found.", 404)

        database.save_result(quiz_id, score, total)
        return jsonify({"message": "Result saved."}), 201

    # ---------- Optional: serve the front end from this server ----------
    frontend_dir = os.environ.get("FRONTEND_DIR")
    if frontend_dir:

        @app.get("/")
        def frontend_index():
            return send_from_directory(frontend_dir, "index.html")

        @app.get("/<path:filename>")
        def frontend_files(filename):
            return send_from_directory(frontend_dir, filename)

    # ---------- Error handlers (always JSON, never an HTML error page) ----------
    @app.errorhandler(ApiError)
    def handle_api_error(exc):
        # Server problems (5xx) are errors, wrong requests from the user (4xx) are warnings.
        level = logging.ERROR if exc.status >= 500 else logging.WARNING
        app.logger.log(level, "%s %s -> %s: %s", request.method, request.path, exc.status, exc.message)
        return error(exc.message, exc.status)

    @app.errorhandler(413)
    def too_large(_e):
        return error("The upload is too large (maximum 10 MB).", 413)

    @app.errorhandler(404)
    def not_found(_e):
        if frontend_dir and not request.path.startswith("/api/"):
            return "<h1>404 Not Found</h1>", 404, {"Content-Type": "text/html; charset=utf-8"}
        return error("Not found.", 404)

    @app.errorhandler(405)
    def method_not_allowed(_e):
        return error("Method not allowed.", 405)

    @app.errorhandler(500)
    def server_error(_e):
        app.logger.error("%s %s -> 500 internal server error", request.method, request.path)
        return error("Internal server error.", 500)

    return app


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _questions_look_valid(questions):
    """Basic safety check. (Part B does the detailed validation of the AI output.)"""
    if not isinstance(questions, list) or not questions:
        return False
    for q in questions:
        if not isinstance(q, dict):
            return False
        options = q.get("options")
        if not isinstance(q.get("question"), str) or not isinstance(options, list):
            return False
        # 4 options for multiple choice, 2 for true/false
        if not 2 <= len(options) <= 4:
            return False
        if not _is_int(q.get("answer")) or not 0 <= q["answer"] < len(options):
            return False
    return True


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
