# Trying the API by hand (curl)

Start the server first (`python app.py`). Every command below uses `http://localhost:5000`.
Use a real file path instead of `notes.txt`.

## Health and stats
```bash
curl http://localhost:5000/api/health
curl http://localhost:5000/api/stats
```

## Create a quiz from a file
```bash
curl -X POST http://localhost:5000/api/quizzes/generate/ \
  -F "document=@notes.txt" \
  -F "question_count=5" \
  -F "difficulty=easy" \
  -F "question_type=mcq" \
  -F "language=en"
```
The answer contains the quiz `id`. Use it as `1` in the commands below.

## Read, rename, delete
```bash
curl http://localhost:5000/api/quizzes/
curl http://localhost:5000/api/quizzes/1/
curl -X PATCH http://localhost:5000/api/quizzes/1/ \
  -H "Content-Type: application/json" -d '{"title": "Chapter 3 review"}'
curl -X DELETE http://localhost:5000/api/quizzes/1/
```

## Save an attempt and read the history
```bash
curl -X POST http://localhost:5000/api/history \
  -H "Content-Type: application/json" -d '{"quizId": 1, "score": 4, "total": 5}'
curl http://localhost:5000/api/history
curl http://localhost:5000/api/quizzes/1/attempts/
```

## Share a quiz
```bash
curl -X POST http://localhost:5000/api/quizzes/1/share/
curl http://localhost:5000/api/shared/TOKEN_FROM_THE_ANSWER/
curl -X DELETE http://localhost:5000/api/quizzes/1/share/
```

## Errors to show in the demo
```bash
# wrong file type -> 400 {"error": "Unsupported file type. Use PDF, DOCX or TXT."}
curl -X POST http://localhost:5000/api/quizzes/generate/ -F "document=@picture.png"

# quiz that does not exist -> 404 {"error": "Quiz not found."}
curl http://localhost:5000/api/quizzes/999/
```

## Simple text routes (without a file)
```bash
curl -X POST http://localhost:5000/api/upload -F "file=@notes.txt"
curl -X POST http://localhost:5000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"text": "Plants make sugar from light.", "numQuestions": 5, "difficulty": "easy"}'
```
