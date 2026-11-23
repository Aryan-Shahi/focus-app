# Focus / Study Productivity App

A web app for students that combines AI-assisted todos, syllabus-to-study-plan
parsing, habit tracking, focus timers, and folder-based time statistics.

**Status:** base skeleton only (server + database connection check).

## Stack

- Backend: Python, FastAPI
- Database: Supabase (PostgreSQL) via SQLModel
- AI (later): NVIDIA NIM, called from the backend only
- Frontend: plain HTML + vanilla JavaScript

## Project structure

```
app/            Backend code (FastAPI)
  main.py       App entry point and routes
  config.py     Settings loaded from .env
  database.py   Database engine and session
frontend/       Static frontend files
.env.example    Template for your secrets
requirements.txt
```

## Run locally

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate
# Mac/Linux: source .venv/bin/activate

pip install -r requirements.txt

cp .env.example .env      # Windows: copy .env.example .env
# edit .env and add your DATABASE_URL (Supabase pooler URL)

uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 - you should see the server and database status.
API docs: http://127.0.0.1:8000/docs

## Notes

- Never commit `.env`. It is already in `.gitignore`.
