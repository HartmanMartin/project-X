import json
import os
import sys
from unittest.mock import MagicMock, patch
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai_service import AIServiceError, _validate_and_clean, chunk_text, generate_quiz


def test_chunk_text_splits_long_document():
    long_text = ("Sentence one. " * 2000).strip()
    chunks = chunk_text(long_text, max_chars=5000)
    assert len(chunks) > 1
    assert all(len(c) <= 5000 for c in chunks)


def test_validate_and_clean_valid_mcq():
    sample = json.dumps([
        {
            "question": "What is 2 + 2?",
            "options": ["3", "4", "5", "6"],
            "answer": 1,
            "explanation": "2 + 2 equals 4.",
        }
    ])
    result = _validate_and_clean(sample, expected_count=1, question_type="mcq")
    assert len(result) == 1
    assert result[0]["answer"] == 1


def test_validate_and_clean_rejects_bad_answer_index():
    sample = json.dumps([
        {
            "question": "Bad index?",
            "options": ["A", "B", "C", "D"],
            "answer": 5,
            "explanation": "Invalid.",
        }
    ])
    with pytest.raises(AIServiceError):
        _validate_and_clean(sample, expected_count=1, question_type="mcq")


@patch.dict("os.environ", {"GEMINI_API_KEY": "fake-key"})
@patch("ai_service.genai.Client")
def test_generate_quiz_retries_once_on_invalid_json(mock_client_cls):
    bad_resp = MagicMock(text="not valid json")
    good_resp = MagicMock(
        text=json.dumps([
            {
                "question": "Valid Q?",
                "options": ["A", "B", "C", "D"],
                "answer": 0,
                "explanation": "Because A.",
            }
        ])
    )
    mock_instance = mock_client_cls.return_value
    mock_instance.models.generate_content.side_effect = [bad_resp, good_resp]

    questions = generate_quiz("Some study material.", 1, "easy")
    assert len(questions) == 1
    assert mock_instance.models.generate_content.call_count == 2
