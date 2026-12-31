# Focus / Study Productivity App

A web app for students that combines habit tracking, focus timers, and a folder
hierarchy with time roll-up and progress bars, plus AI-assisted todo and syllabus parsing. See `PRD.md` for the full product and project description.

## What works now

- **Folders, tasks and units** in one tree: add, rename, check off, move, copy, delete (deleting a folder deletes its contents)
- **Timers:** start/stop a stopwatch on any task, one timer at a time (enforced by the database), every run stored as a session
- **Roll-up and progress:** folders show total time of everything inside, plus done/left counts and percentages
- **Habits:** daily checklist, per-day graph, GitHub-style heatmap, streaks and stats
- **Pomodoro:** configurable focus/break, countdown, auto-stop with sound; timers on tasks and syllabus units
- **AI (NVIDIA NIM):** model dropdown with recommendations; messy todo text or a pasted syllabus becomes an editable preview, saved only after you confirm

## Stack

Python + FastAPI, Supabase (PostgreSQL) via SQLModel, NVIDIA NIM (OpenAI-compatible, backend only), plain HTML + vanilla JavaScript.

## Project structure

```
app/
  main.py        App entry point, startup, router registration, serves frontend
  config.py      Settings from .env
  database.py    Database engine, table creation
  models.py      Tables: nodes, timer_sessions, habits, habit_logs
  routers/       nodes.py, timers.py, tree.py, habits.py, ai.py
  ai/            client.py, models.py, schemas.py (NVIDIA NIM calls and validation)
frontend/
  index.html, app.js      Tasks page
  habits.html, habits.js  Habits page
  ai.html, ai.js          AI page
PRD.md           Product requirements and project handoff
.env.example     Template for secrets
```

## Run locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # Windows: copy .env.example .env
# edit .env: set DATABASE_URL (Supabase *pooler* string) and NVIDIA_API_KEY
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 (tasks) http://127.0.0.1:8000/habits.html (habits) and http://127.0.0.1:8000/ai.html (AI).
API docs: http://127.0.0.1:8000/docs. Tables are created automatically on startup.

## Notes

- Never commit `.env` (it is in `.gitignore`).
- No login yet: private local use only.
