# 11 real backend features = 11 real commits

Each patch in the `patches` folder is one finished feature with its own tests. Apply one, read it, run the tests, then commit it yourself under your own name.

They apply on top of the backend from `quizforge-backend-final.zip`. If you changed those files yourself, tell Claude before you start.

## Before you start
1. Unzip this file, for example into `~/Downloads/quizforge-feature-patches`.
2. In Terminal go to your repo and your branch:
```bash
cd ~/Documents/project-X
git checkout backend-server
git pull origin backend-server
```
3. Keep the patch files OUTSIDE the repo folder, so you do not commit them.

## For every step (the same 4 lines)
```bash
git apply ~/Downloads/quizforge-feature-patches/patches/NN-name.patch
cd backend && python3 -m pytest -q && cd ..
git add -A
git commit -m "the message below"
```
Open the changed files in VS Code and read what changed before you commit. You will be asked about it.
Push after a few steps with `git push`.

If `git apply` prints an error, nothing was changed. Send the error to Claude.

## The 11 steps

| # | Patch | What it adds | Commit message |
|---|-------|--------------|----------------|
| 1 | `01-database-foreign-keys.patch` | Turns on foreign key checking, so a result can't point to a missing quiz. Tests in `tests/test_database.py` | `enforce foreign keys and cascade delete in the database` |
| 2 | `02-get-one-quiz.patch` | `GET /api/quizzes/<id>/` returns one quiz | `add route to read one quiz` |
| 3 | `03-rename-quiz.patch` | `PATCH /api/quizzes/<id>/` renames a quiz (this completes CRUD) | `add route to rename a quiz` |
| 4 | `04-quiz-attempts.patch` | `GET /api/quizzes/<id>/attempts/` lists the attempts of one quiz | `add attempt history route for one quiz` |
| 5 | `05-dashboard-stats.patch` | `GET /api/stats` gives the dashboard numbers | `add dashboard statistics route` |
| 6 | `06-error-logging.patch` | Logs bad requests as warnings and server/AI errors as errors | `add error logging to the server` |
| 7 | `07-shareable-public-quiz.patch` | Share a quiz with a public link and switch it off again, with an upgrade for old databases | `add shareable public quiz links` |
| 8 | `08-env-example.patch` | `.env.example` showing the settings without secrets | `add env example file` |
| 9 | `09-readme-update.patch` | README describes all the new routes and settings | `update backend README with new routes and settings` |
| 10 | `10-api-curl-examples.patch` | `API_TESTS.md` with curl commands for the demo | `add curl examples for trying the API` |
| 11 | `11-sample-documents.patch` | `sample_docs/` with a TXT and a DOCX for the demo | `add sample documents for the demo` |

## The count
You had 5 commits, so after these 11 you have **16**. The last 4 should be the documents your teacher requires. They are real work and nobody else has written them:
1. your backend part of the **System Design** (architecture, tables, data flow)
2. your backend part of the **Functional Specification** (use the routes in the README)
3. your test cases for the **Test Report** (the test names in `tests/` are a good start)
4. your bugs for the **Bug Report** (for example the CORS preflight bug that broke 2 tests on the first run)

Check the number any time with `git shortlog -sn`.

## What to say if the teacher asks
- You can explain every route: what it receives, what it checks, what it returns.
- The foreign key step: "SQLite ignores foreign keys unless you switch them on for every connection."
- The share step: "A random token is the public link, and the public view hides the owner's score."
- Be honest that you used an AI assistant to help write the code, and that you read, tested and committed each step yourself.
