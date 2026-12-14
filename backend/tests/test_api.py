import io
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("QUIZFORGE_DB", str(tmp_path / "test.db"))
    import app as app_module

    def _stub_generate_quiz(text, num_questions, difficulty, question_type="mcq", language="en"):
        return [
            {
                "question": f"Sample question {i + 1}?",
                "options": ["A", "B", "C", "D"],
                "answer": 0,
                "explanation": "Sample explanation.",
            }
            for i in range(num_questions)
        ]

    monkeypatch.setattr(app_module, "generate_quiz", _stub_generate_quiz)
    app = app_module.create_app()
    app.config["TESTING"] = True
    return app.test_client()


def make_quiz(client, text="Some long text about plants.", n=5, difficulty="easy"):
    return client.post("/api/generate", json={"text": text, "numQuestions": n, "difficulty": difficulty})


def test_health(client):
    assert client.get("/api/health").get_json() == {"status": "ok"}


def test_cors_header_present(client):
    res = client.get("/api/health")
    assert res.headers["Access-Control-Allow-Origin"] == "*"


def test_preflight(client):
    res = client.options("/api/generate")
    assert res.status_code in (200, 204)
    assert res.headers["Access-Control-Allow-Origin"] == "*"
    assert "POST" in res.headers["Access-Control-Allow-Methods"]


# ---------- upload ----------
def test_upload_txt(client):
    data = {"file": (io.BytesIO(b"Hello quiz world"), "notes.txt")}
    res = client.post("/api/upload", data=data, content_type="multipart/form-data")
    assert res.status_code == 200
    assert res.get_json()["text"] == "Hello quiz world"


def test_upload_docx(client):
    import docx

    document = docx.Document()
    document.add_paragraph("Photosynthesis makes sugar.")
    buf = io.BytesIO()
    document.save(buf)
    buf.seek(0)
    res = client.post("/api/upload", data={"file": (buf, "bio.docx")}, content_type="multipart/form-data")
    assert res.status_code == 200
    assert "Photosynthesis" in res.get_json()["text"]


def test_upload_no_file(client):
    res = client.post("/api/upload", data={}, content_type="multipart/form-data")
    assert res.status_code == 400


def test_upload_wrong_type(client):
    data = {"file": (io.BytesIO(b"x"), "image.png")}
    res = client.post("/api/upload", data=data, content_type="multipart/form-data")
    assert res.status_code == 400
    assert "Unsupported" in res.get_json()["error"]


def test_upload_empty_file(client):
    data = {"file": (io.BytesIO(b""), "empty.txt")}
    res = client.post("/api/upload", data=data, content_type="multipart/form-data")
    assert res.status_code == 400


def test_upload_corrupt_pdf(client):
    data = {"file": (io.BytesIO(b"not really a pdf"), "bad.pdf")}
    res = client.post("/api/upload", data=data, content_type="multipart/form-data")
    assert res.status_code == 400


def test_upload_too_large(client):
    big = io.BytesIO(b"a" * (10 * 1024 * 1024 + 10))
    res = client.post("/api/upload", data={"file": (big, "big.txt")}, content_type="multipart/form-data")
    assert res.status_code == 413


# ---------- generate ----------
def test_generate_ok(client):
    res = make_quiz(client)
    body = res.get_json()
    assert res.status_code == 200
    assert body["quizId"] == 1
    assert len(body["questions"]) == 5
    q = body["questions"][0]
    assert set(q) == {"question", "options", "answer", "explanation"}
    assert len(q["options"]) == 4


def test_generate_empty_text(client):
    assert make_quiz(client, text="   ").status_code == 400


def test_generate_bad_count(client):
    assert make_quiz(client, n=7).status_code == 400


def test_generate_bad_difficulty(client):
    assert make_quiz(client, difficulty="impossible").status_code == 400


def test_generate_not_json(client):
    res = client.post("/api/generate", data="hello", content_type="text/plain")
    assert res.status_code == 400


def test_generate_text_too_long(client):
    assert make_quiz(client, text="a" * 200_001).status_code == 413


def test_generate_ai_failure(client, monkeypatch):
    import app as app_module
    from ai_service import AIServiceError

    def boom(*_a, **_k):
        raise AIServiceError("timeout")

    monkeypatch.setattr(app_module, "generate_quiz", boom)
    res = make_quiz(client)
    assert res.status_code == 502
    assert "timeout" in res.get_json()["error"]


def test_generate_ai_returns_garbage(client, monkeypatch):
    import app as app_module

    monkeypatch.setattr(app_module, "generate_quiz", lambda *a, **k: [{"question": "x"}])
    assert make_quiz(client).status_code == 502


# ---------- history ----------
def test_history_empty(client):
    assert client.get("/api/history").get_json() == []


def test_history_save_and_list(client):
    quiz_id = make_quiz(client).get_json()["quizId"]
    res = client.post("/api/history", json={"quizId": quiz_id, "score": 4, "total": 5})
    assert res.status_code == 201
    history = client.get("/api/history").get_json()
    assert len(history) == 1
    assert history[0]["quizId"] == quiz_id
    assert history[0]["score"] == 4 and history[0]["total"] == 5
    assert set(history[0]) == {"quizId", "title", "score", "total", "date"}


def test_history_unknown_quiz(client):
    res = client.post("/api/history", json={"quizId": 99, "score": 1, "total": 5})
    assert res.status_code == 404


def test_history_bad_score(client):
    quiz_id = make_quiz(client).get_json()["quizId"]
    assert client.post("/api/history", json={"quizId": quiz_id, "score": 9, "total": 5}).status_code == 400
    assert client.post("/api/history", json={"quizId": quiz_id, "score": "a", "total": 5}).status_code == 400


def test_unknown_route_is_json(client):
    res = client.get("/api/nothing")
    assert res.status_code == 404
    assert "error" in res.get_json()


# ---------- routes used by the front end (project-X) ----------
def generate_from_file(client, count="5", difficulty="easy", filename="Biology notes.txt", **extra):
    form = {
        "document": (io.BytesIO(b"Plants make sugar from light."), filename),
        "question_count": count,
        "difficulty": difficulty,
        "question_type": "mcq",
        "language": "en",
    }
    form.update(extra)
    return client.post("/api/quizzes/generate/", data=form, content_type="multipart/form-data")


def test_fe_generate_ok(client):
    res = generate_from_file(client)
    body = res.get_json()
    assert res.status_code == 201
    assert body["id"] == 1
    assert body["title"] == "Biology notes"
    assert body["difficulty"] == "easy"
    assert body["questionCount"] == 5
    q = body["questions"][0]
    assert set(q) == {"id", "question", "options", "correctIndex", "explanation"}
    assert len(q["options"]) == 4


def test_fe_generate_twenty_questions(client):
    assert generate_from_file(client, count="20").get_json()["questionCount"] == 20


def test_fe_generate_no_file(client):
    res = client.post("/api/quizzes/generate/", data={"question_count": "5"}, content_type="multipart/form-data")
    assert res.status_code == 400


def test_fe_generate_bad_values(client):
    assert generate_from_file(client, count="7").status_code == 400
    assert generate_from_file(client, count="abc").status_code == 400
    assert generate_from_file(client, difficulty="insane").status_code == 400
    assert generate_from_file(client, question_type="essay").status_code == 400
    assert generate_from_file(client, language="de").status_code == 400
    assert generate_from_file(client, filename="pic.png").status_code == 400


def test_fe_list_and_delete(client):
    assert client.get("/api/quizzes/").get_json() == []
    quiz_id = generate_from_file(client).get_json()["id"]
    listed = client.get("/api/quizzes/").get_json()
    assert len(listed) == 1
    assert listed[0]["lastScore"] is None
    assert len(listed[0]["questions"]) == 5

    client.post("/api/history", json={"quizId": quiz_id, "score": 4, "total": 5})
    assert client.get("/api/quizzes/").get_json()[0]["lastScore"] == 80

    assert client.delete(f"/api/quizzes/{quiz_id}/").status_code == 204
    assert client.get("/api/quizzes/").get_json() == []
    assert client.delete(f"/api/quizzes/{quiz_id}/").status_code == 404


def test_fe_extra_args_passed_when_supported(client, monkeypatch):
    import app as app_module

    seen = {}

    def fake(text, num_questions, difficulty, question_type="mcq", language="en"):
        seen.update(question_type=question_type, language=language)
        return [{"question": "q", "options": ["a", "b"], "answer": 1, "explanation": ""}]

    monkeypatch.setattr(app_module, "generate_quiz", fake)
    res = generate_from_file(client, question_type="true_false", language="hu")
    assert res.status_code == 201
    assert seen == {"question_type": "true_false", "language": "hu"}


def test_serves_front_end_when_configured(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<h1>hello</h1>")
    monkeypatch.setenv("QUIZFORGE_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("FRONTEND_DIR", str(tmp_path))
    from app import create_app

    c = create_app().test_client()
    assert b"hello" in c.get("/").data
    assert c.get("/api/health").get_json() == {"status": "ok"}


# ---------- read one quiz ----------
def test_get_one_quiz(client):
    quiz_id = generate_from_file(client).get_json()["id"]
    res = client.get(f"/api/quizzes/{quiz_id}/")
    assert res.status_code == 200
    body = res.get_json()
    assert body["id"] == quiz_id
    assert body["title"] == "Biology notes"
    assert body["lastScore"] is None
    assert len(body["questions"]) == 5


def test_get_one_quiz_shows_best_score(client):
    quiz_id = generate_from_file(client).get_json()["id"]
    client.post("/api/history", json={"quizId": quiz_id, "score": 3, "total": 5})
    client.post("/api/history", json={"quizId": quiz_id, "score": 5, "total": 5})
    assert client.get(f"/api/quizzes/{quiz_id}/").get_json()["lastScore"] == 100


def test_get_missing_quiz(client):
    res = client.get("/api/quizzes/999/")
    assert res.status_code == 404
    assert res.get_json() == {"error": "Quiz not found."}


# ---------- rename a quiz ----------
def test_rename_quiz(client):
    quiz_id = generate_from_file(client).get_json()["id"]
    res = client.patch(f"/api/quizzes/{quiz_id}/", json={"title": "  Chapter 3 review  "})
    assert res.status_code == 200
    assert res.get_json()["title"] == "Chapter 3 review"
    assert client.get("/api/quizzes/").get_json()[0]["title"] == "Chapter 3 review"


def test_rename_quiz_bad_title(client):
    quiz_id = generate_from_file(client).get_json()["id"]
    for bad in ({"title": ""}, {"title": "   "}, {"title": 5}, {}, {"title": "x" * 101}):
        assert client.patch(f"/api/quizzes/{quiz_id}/", json=bad).status_code == 400
    assert client.patch(f"/api/quizzes/{quiz_id}/", data="nope", content_type="text/plain").status_code == 400


def test_rename_missing_quiz(client):
    assert client.patch("/api/quizzes/999/", json={"title": "x"}).status_code == 404


def test_cors_allows_patch(client):
    res = client.options("/api/quizzes/1/")
    assert "PATCH" in res.headers["Access-Control-Allow-Methods"]


# ---------- attempt history of one quiz ----------
def test_attempts_newest_first(client):
    quiz_id = generate_from_file(client).get_json()["id"]
    assert client.get(f"/api/quizzes/{quiz_id}/attempts/").get_json() == []
    client.post("/api/history", json={"quizId": quiz_id, "score": 2, "total": 5})
    client.post("/api/history", json={"quizId": quiz_id, "score": 5, "total": 5})
    attempts = client.get(f"/api/quizzes/{quiz_id}/attempts/").get_json()
    assert [a["score"] for a in attempts] == [5, 2]
    assert [a["percent"] for a in attempts] == [100, 40]
    assert set(attempts[0]) == {"score", "total", "percent", "date"}


def test_attempts_only_for_this_quiz(client):
    first = generate_from_file(client).get_json()["id"]
    second = generate_from_file(client).get_json()["id"]
    client.post("/api/history", json={"quizId": first, "score": 1, "total": 5})
    assert len(client.get(f"/api/quizzes/{first}/attempts/").get_json()) == 1
    assert client.get(f"/api/quizzes/{second}/attempts/").get_json() == []


def test_attempts_missing_quiz(client):
    assert client.get("/api/quizzes/999/attempts/").status_code == 404


# ---------- dashboard statistics ----------
def test_stats_empty(client):
    assert client.get("/api/stats").get_json() == {
        "totalQuizzes": 0, "attempts": 0, "completedQuizzes": 0, "averageScore": None,
    }


def test_stats_with_data(client):
    first = generate_from_file(client).get_json()["id"]
    generate_from_file(client)  # a second quiz that is never attempted
    client.post("/api/history", json={"quizId": first, "score": 4, "total": 5})
    client.post("/api/history", json={"quizId": first, "score": 2, "total": 5})
    assert client.get("/api/stats").get_json() == {
        "totalQuizzes": 2, "attempts": 2, "completedQuizzes": 1, "averageScore": 60,
    }


# ---------- logging ----------
def test_bad_request_is_logged_as_warning(client, caplog):
    with caplog.at_level("INFO"):
        make_quiz(client, text="   ")
    records = [r for r in caplog.records if "/api/generate" in r.getMessage()]
    assert records and records[0].levelname == "WARNING"
    assert "400" in records[0].getMessage()


def test_ai_failure_is_logged_as_error(client, monkeypatch, caplog):
    import app as app_module
    from ai_service import AIServiceError

    def boom(*_a, **_k):
        raise AIServiceError("timeout")

    monkeypatch.setattr(app_module, "generate_quiz", boom)
    with caplog.at_level("INFO"):
        make_quiz(client)
    records = [r for r in caplog.records if "/api/generate" in r.getMessage()]
    assert records and records[0].levelname == "ERROR"
    assert "502" in records[0].getMessage()


# ---------- shareable public quiz ----------
def test_share_and_open_public_quiz(client):
    quiz_id = generate_from_file(client).get_json()["id"]
    assert client.get(f"/api/quizzes/{quiz_id}/").get_json()["isPublic"] is False

    res = client.post(f"/api/quizzes/{quiz_id}/share/")
    assert res.status_code == 200
    token = res.get_json()["token"]
    assert res.get_json()["path"] == f"/api/shared/{token}/"

    public = client.get(res.get_json()["path"])
    assert public.status_code == 200
    body = public.get_json()
    assert body["title"] == "Biology notes"
    assert len(body["questions"]) == 5
    assert body["isPublic"] is True
    assert "shareToken" not in body and "lastScore" not in body

    assert client.get(f"/api/quizzes/{quiz_id}/").get_json()["isPublic"] is True


def test_sharing_twice_keeps_the_same_link(client):
    quiz_id = generate_from_file(client).get_json()["id"]
    first = client.post(f"/api/quizzes/{quiz_id}/share/").get_json()["token"]
    second = client.post(f"/api/quizzes/{quiz_id}/share/").get_json()["token"]
    assert first == second


def test_unshare_closes_the_link(client):
    quiz_id = generate_from_file(client).get_json()["id"]
    token = client.post(f"/api/quizzes/{quiz_id}/share/").get_json()["token"]
    assert client.delete(f"/api/quizzes/{quiz_id}/share/").status_code == 204
    assert client.get(f"/api/shared/{token}/").status_code == 404
    assert client.get(f"/api/quizzes/{quiz_id}/").get_json()["isPublic"] is False


def test_unknown_token_and_missing_quiz(client):
    assert client.get("/api/shared/nothing/").status_code == 404
    assert client.post("/api/quizzes/999/share/").status_code == 404
    assert client.delete("/api/quizzes/999/share/").status_code == 404


def test_old_database_without_share_column_is_upgraded(tmp_path, monkeypatch):
    import sqlite3

    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        "CREATE TABLE quizzes (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, "
        "difficulty TEXT NOT NULL, num_questions INTEGER NOT NULL, questions_json TEXT NOT NULL, "
        "created_at TEXT NOT NULL);"
    )
    conn.close()
    monkeypatch.setenv("QUIZFORGE_DB", str(path))
    import database

    database.init_db()
    quiz_id = database.save_quiz("t", "easy", [{"question": "q", "options": ["a", "b"], "answer": 0}])
    assert database.set_share_token(quiz_id, "abc") is True
    assert database.get_quiz_by_token("abc")["quizId"] == quiz_id


# ---------- security headers (BUG-013) ----------
def test_security_headers_present(client):
    res = client.get("/api/health")
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert "Content-Security-Policy" in res.headers
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


# ---------- static 404 handling (BUG-006) ----------
def test_missing_static_page_returns_html_404(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<h1>hello</h1>")
    monkeypatch.setenv("QUIZFORGE_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("FRONTEND_DIR", str(tmp_path))
    from app import create_app

    c = create_app().test_client()
    static_res = c.get("/not-a-page.html")
    assert static_res.status_code == 404
    assert "text/html" in static_res.content_type
    assert b"404 Not Found" in static_res.data

    api_res = c.get("/api/nothing")
    assert api_res.status_code == 404
    assert api_res.get_json() == {"error": "Not found."}


# ---------- pagination (BUG-010) ----------
def test_quizzes_pagination(client):
    first = generate_from_file(client, filename="first.txt").get_json()["id"]
    second = generate_from_file(client, filename="second.txt").get_json()["id"]
    third = generate_from_file(client, filename="third.txt").get_json()["id"]

    page = client.get("/api/quizzes/?limit=1&offset=1").get_json()
    assert [q["id"] for q in page] == [second]
    assert [q["id"] for q in client.get("/api/quizzes/?limit=2").get_json()] == [third, second]
    assert [q["id"] for q in client.get("/api/quizzes/?offset=2").get_json()] == [first]

    for bad in ("limit=0", "limit=101", "limit=abc", "offset=-1", "offset=xyz"):
        assert client.get(f"/api/quizzes/?{bad}").status_code == 400


def test_history_pagination(client):
    quiz_id = generate_from_file(client).get_json()["id"]
    client.post("/api/history", json={"quizId": quiz_id, "score": 1, "total": 5})
    client.post("/api/history", json={"quizId": quiz_id, "score": 3, "total": 5})
    client.post("/api/history", json={"quizId": quiz_id, "score": 5, "total": 5})

    page = client.get("/api/history?limit=1&offset=1").get_json()
    assert len(page) == 1
    assert page[0]["score"] == 3
    assert client.get("/api/history?limit=bad").status_code == 400
