"""AI service for quiz generation (Part B)."""
import json
import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

from prompts import build_quiz_prompt

load_dotenv()

MAX_CHUNK_CHARS = 24_000  # Biztonságos karakterlimit egy kéréshez
REQUEST_TIMEOUT_SECONDS = 45


class AIServiceError(Exception):
    """Raise this when the AI cannot produce a valid quiz."""


def chunk_text(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """Split long documents on paragraph/sentence boundaries so they fit model limits."""
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return [cleaned]

    chunks = []
    start = 0
    while start < len(cleaned):
        end = start + max_chars
        if end >= len(cleaned):
            chunks.append(cleaned[start:].strip())
            break

        # Próbálunk bekezdésnél vagy mondatvégnél vágni
        split_at = cleaned.rfind("\n\n", start, end)
        if split_at <= start:
            split_at = cleaned.rfind(". ", start, end)
        if split_at <= start:
            split_at = end
        else:
            split_at += 1

        chunks.append(cleaned[start:split_at].strip())
        start = split_at

    return [c for c in chunks if c]


def _validate_and_clean(raw_text: str, expected_count: int, question_type: str) -> list[dict]:
    """Parse JSON and validate structure (options count, answer index 0-3, explanation)."""
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:].strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AIServiceError("AI returned invalid JSON.") from exc

    if not isinstance(data, list) or len(data) == 0:
        raise AIServiceError("AI did not return a list of questions.")

    validated = []
    for item in data:
        if not isinstance(item, dict):
            raise AIServiceError("Question item is not an object.")

        question = item.get("question")
        options = item.get("options")
        answer = item.get("answer")
        explanation = item.get("explanation")

        if not isinstance(question, str) or not question.strip():
            raise AIServiceError("Missing or empty question text.")
        if not isinstance(options, list) or not all(isinstance(o, str) and o.strip() for o in options):
            raise AIServiceError("Invalid options list.")

        if question_type == "mcq" and len(options) != 4:
            raise AIServiceError("MCQ questions must have exactly 4 options.")
        elif question_type == "true_false" and len(options) != 2:
            raise AIServiceError("True/False questions must have exactly 2 options.")
        elif not (2 <= len(options) <= 4):
            raise AIServiceError("Questions must have between 2 and 4 options.")

        if isinstance(answer, bool) or not isinstance(answer, int) or not (0 <= answer < len(options)):
            raise AIServiceError("Answer index out of range.")

        if not isinstance(explanation, str) or not explanation.strip():
            explanation = "No explanation provided."

        validated.append({
            "question": question.strip(),
            "options": [o.strip() for o in options],
            "answer": answer,
            "explanation": explanation.strip(),
        })

    return validated[:expected_count]


def _call_model_with_retry(prompt: str, expected_count: int, question_type: str) -> list[dict]:
    """Call Gemini API and retry once on failure (timeout, invalid JSON, API error)."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise AIServiceError("GEMINI_API_KEY is not configured in .env.")

    client = genai.Client(
        api_key=api_key,
        http_options={"timeout": REQUEST_TIMEOUT_SECONDS * 1000},
    )

    last_error = None
    for attempt in range(2):  # 1 első próba + 1 retry
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.4,
                ),
            )
            if not response.text:
                raise AIServiceError("Empty response from AI.")
            return _validate_and_clean(response.text, expected_count, question_type)
        except AIServiceError as exc:
            last_error = exc
        except Exception as exc:
            last_error = AIServiceError(f"AI request failed: {exc}")

    raise last_error


def generate_quiz(
    text: str,
    num_questions: int,
    difficulty: str,
    question_type: str = "mcq",
    language: str = "en",
) -> list[dict]:
    """Generate a validated list of quiz questions from source text."""
    if not text or not text.strip():
        raise AIServiceError("Input text is empty.")

    chunks = chunk_text(text)

    # Ha több darabra esett a dokumentum, elosztjuk a kérdéseket a darabok között
    active_chunks = chunks[:num_questions]
    base_q, remainder = divmod(num_questions, len(active_chunks))

    all_questions = []
    for idx, chunk in enumerate(active_chunks):
        q_for_chunk = base_q + (1 if idx < remainder else 0)
        if q_for_chunk <= 0:
            continue
        prompt = build_quiz_prompt(chunk, q_for_chunk, difficulty, question_type, language)
        all_questions.extend(_call_model_with_retry(prompt, q_for_chunk, question_type))

    if not all_questions:
        raise AIServiceError("Could not generate any valid questions.")

    return all_questions[:num_questions]
