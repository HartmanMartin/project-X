import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database

QUESTION = {"question": "q", "options": ["a", "b", "c", "d"], "answer": 0, "explanation": "e"}


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("QUIZFORGE_DB", str(tmp_path / "test.db"))
    database.init_db()
    return database


def test_result_for_missing_quiz_is_rejected(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.save_result(999, 1, 5)


def test_deleting_quiz_removes_its_results(db):
    quiz_id = db.save_quiz("t", "easy", [QUESTION])
    db.save_result(quiz_id, 1, 1)
    assert len(db.get_history()) == 1
    assert db.delete_quiz(quiz_id) is True
    assert db.get_history() == []


def test_foreign_keys_are_switched_on(db):
    with db.get_connection() as conn:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
