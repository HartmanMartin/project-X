"""Prompt templates and instructions for quiz generation (Part B)."""

DIFFICULTY_GUIDES = {
    "easy": "Focus on basic definitions, core facts, and direct recall from the text.",
    "medium": "Focus on understanding concepts, relationships, and applying ideas from the text.",
    "hard": "Focus on deep analysis, subtle distinctions, edge cases, and synthesis of multiple parts of the text.",
}

TYPE_GUIDES = {
    "mcq": (
        "Every question MUST be multiple-choice with exactly 4 distinct options. "
        "'answer' must be the 0-based index (0, 1, 2, or 3) of the single correct option."
    ),
    "true_false": (
        "Every question MUST be True/False with exactly 2 options: "
        '["True", "False"] (or ["Igaz", "Hamis"] if the language is Hungarian). '
        "'answer' must be 0 or 1."
    ),
    "mixed": (
        "Mix multiple-choice questions (4 options, 'answer' 0-3) and True/False questions "
        '(2 options: ["True", "False"] or ["Igaz", "Hamis"], \'answer\' 0 or 1).'
    ),
}

LANGUAGE_NAMES = {
    "en": "English",
    "hu": "Hungarian (Magyar)",
}


def build_quiz_prompt(text: str, num_questions: int, difficulty: str, question_type: str = "mcq", language: str = "en") -> str:
    diff_instruction = DIFFICULTY_GUIDES.get(difficulty, DIFFICULTY_GUIDES["medium"])
    type_instruction = TYPE_GUIDES.get(question_type, TYPE_GUIDES["mcq"])
    lang_name = LANGUAGE_NAMES.get(language, "English")

    return f"""You are an expert educator creating a high-quality practice quiz based strictly on the provided source text.

REQUIREMENTS:
1. Generate exactly {num_questions} questions.
2. Language: Write all questions, options, and explanations in {lang_name}.
3. Difficulty ({difficulty}): {diff_instruction}
4. Question format ({question_type}): {type_instruction}
5. Every question must include a concise 'explanation' stating why the correct answer is right based on the text.
6. Do NOT reference "the text" or "the document" in phrasing like "According to the text..."; write standalone quiz questions.
7. Return ONLY a valid JSON array of objects, with no markdown fences or extra commentary.

JSON SCHEMA EXAMPLE:
[
  {{
    "question": "Question text here?",
    "options": ["Option A", "Option B", "Option C", "Option D"],
    "answer": 0,
    "explanation": "Short explanation of why Option A is correct."
  }}
]

SOURCE TEXT:
\"\"\"
{text}
\"\"\"
"""
