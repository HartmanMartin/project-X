"""SQLite storage for QuizForge (Part A).

Two tables:
  quizzes  - every generated quiz (questions stored as JSON text)
  results  - every time a user finished a quiz (score out of total)
"""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "quizforge.db")


def get_db_path():
    # Read at call time so tests can point to a temporary database.
    return os.environ.get("QUIZFORGE_DB", DEFAULT_DB_PATH)


@contextmanager
def get_connection():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    # SQLite ignores FOREIGN KEY rules unless this is switched on for every connection.
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Create the tables if they do not exist yet."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS quizzes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                num_questions INTEGER NOT NULL,
                questions_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_id INTEGER NOT NULL,
                score INTEGER NOT NULL,
                total INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (quiz_id) REFERENCES quizzes (id) ON DELETE CASCADE
            );
            """
        )
        # Older databases do not have the share_token column yet, so add it when missing.
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(quizzes)")]
        if "share_token" not in columns:
            conn.execute("ALTER TABLE quizzes ADD COLUMN share_token TEXT")
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_quizzes_share_token ON quizzes (share_token)"
        )


def save_quiz(title, difficulty, questions):
    """Store a quiz and return its new id."""
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO quizzes (title, difficulty, num_questions, questions_json, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (title, difficulty, len(questions), json.dumps(questions), datetime.now().isoformat()),
        )
        return cur.lastrowid


def get_quiz(quiz_id):
    """Return a quiz as a dict, or None if it does not exist."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT q.*, "
            "(SELECT MAX(ROUND(100.0 * r.score / r.total)) FROM results r WHERE r.quiz_id = q.id) AS best "
            "FROM quizzes q WHERE q.id = ?",
            (quiz_id,),
        ).fetchone()
    if row is None:
        return None
    return {
        "quizId": row["id"],
        "title": row["title"],
        "difficulty": row["difficulty"],
        "questions": json.loads(row["questions_json"]),
        "lastScore": None if row["best"] is None else int(row["best"]),
        "createdAt": row["created_at"][:10],
        "shareToken": row["share_token"],
    }


def list_quizzes(limit=None, offset=0):
    """Return saved quizzes (newest first) with best score in percent, or None."""
    query = (
        "SELECT q.*, "
        "(SELECT MAX(ROUND(100.0 * r.score / r.total)) FROM results r WHERE r.quiz_id = q.id) AS best "
        "FROM quizzes q ORDER BY q.id DESC"
    )
    params = ()
    if limit is not None:
        query += " LIMIT ? OFFSET ?"
        params = (limit, offset)
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [
        {
            "quizId": row["id"],
            "title": row["title"],
            "difficulty": row["difficulty"],
            "questions": json.loads(row["questions_json"]),
            "lastScore": None if row["best"] is None else int(row["best"]),
            "createdAt": row["created_at"][:10],
        "shareToken": row["share_token"],
        }
        for row in rows
    ]


def set_share_token(quiz_id, token):
    """Make a quiz public under this token. Returns True if the quiz existed."""
    with get_connection() as conn:
        cur = conn.execute("UPDATE quizzes SET share_token = ? WHERE id = ?", (token, quiz_id))
        return cur.rowcount > 0


def clear_share_token(quiz_id):
    """Make a quiz private again. Returns True if the quiz existed."""
    with get_connection() as conn:
        cur = conn.execute("UPDATE quizzes SET share_token = NULL WHERE id = ?", (quiz_id,))
        return cur.rowcount > 0


def get_quiz_by_token(token):
    """Return the public quiz with this share token, or None."""
    with get_connection() as conn:
        row = conn.execute("SELECT id FROM quizzes WHERE share_token = ?", (token,)).fetchone()
    return None if row is None else get_quiz(row["id"])


def rename_quiz(quiz_id, title):
    """Change the title of a quiz. Returns True if the quiz existed."""
    with get_connection() as conn:
        cur = conn.execute("UPDATE quizzes SET title = ? WHERE id = ?", (title, quiz_id))
        return cur.rowcount > 0


def delete_quiz(quiz_id):
    """Delete a quiz and its results. Returns True if the quiz existed."""
    with get_connection() as conn:
        conn.execute("DELETE FROM results WHERE quiz_id = ?", (quiz_id,))
        cur = conn.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))
        return cur.rowcount > 0


def save_result(quiz_id, score, total):
    """Store a finished quiz result and return its id."""
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO results (quiz_id, score, total, created_at) VALUES (?, ?, ?, ?)",
            (quiz_id, score, total, datetime.now().isoformat()),
        )
        return cur.lastrowid


def get_attempts(quiz_id):
    """Return every attempt of one quiz, newest first."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT score, total, created_at FROM results WHERE quiz_id = ? ORDER BY id DESC",
            (quiz_id,),
        ).fetchall()
    return [
        {
            "score": row["score"],
            "total": row["total"],
            "percent": round(100 * row["score"] / row["total"]),
            "date": row["created_at"][:10],
        }
        for row in rows
    ]


def get_stats():
    """Numbers for the dashboard: total quizzes, attempts, completed quizzes, average score."""
    with get_connection() as conn:
        total_quizzes = conn.execute("SELECT COUNT(*) FROM quizzes").fetchone()[0]
        attempts = conn.execute("SELECT COUNT(*) FROM results").fetchone()[0]
        completed = conn.execute("SELECT COUNT(DISTINCT quiz_id) FROM results").fetchone()[0]
        average = conn.execute("SELECT AVG(100.0 * score / total) FROM results").fetchone()[0]
    return {
        "totalQuizzes": total_quizzes,
        "attempts": attempts,
        "completedQuizzes": completed,
        "averageScore": None if average is None else round(average),
    }


def get_history(limit=None, offset=0):
    """Return quiz results, newest first, in the format the front end expects."""
    query = (
        "SELECT r.quiz_id, q.title, r.score, r.total, r.created_at "
        "FROM results r JOIN quizzes q ON q.id = r.quiz_id "
        "ORDER BY r.id DESC"
    )
    params = ()
    if limit is not None:
        query += " LIMIT ? OFFSET ?"
        params = (limit, offset)
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [
        {
            "quizId": row["quiz_id"],
            "title": row["title"],
            "score": row["score"],
            "total": row["total"],
            "date": row["created_at"][:10],
        }
        for row in rows
    ]
