# Focus / Study Productivity App

A web app for students and self-learners that brings **tasks, focus timers, habit tracking and AI-assisted planning** together in one place.

Built for a **BSc CSIT** student workflow: break study material into folders and tasks, track focused time against each one, build daily habits, and turn messy notes or a pasted syllabus into an editable study plan with AI.

---

## Features

### Tasks and folders
- One tree for folders, tasks and syllabus units: add, rename, check off, move, copy and delete.
- Deleting a folder deletes everything inside it.
- Recursive **time roll-up**: each folder shows total time recorded in its subtree.
- **Progress bars** with done/left counts and percentages for every folder and task.
- Task actions (Up, Down, Rename, Move, Copy, Delete) are folded into a compact **More** menu.

### Focus timers
- Start/stop a **stopwatch** on any task or syllabus unit; only one timer can run at a time (enforced by the database).
- Every run is stored as a session so nothing is lost.
- **Pomodoro** mode with configurable focus/break lengths, countdown, auto-stop and a sound alert.
- The running timer bar stays available across pages and while navigating the app.

### Habits
- Daily habit checklist, per-day graph, GitHub-style heatmap, streaks and all-time stats.
- **Monthly grid** with goals per habit per month, tick marks, Saturday shading and month switching.
- Copy last month's goals, set targets, and see progress for the month.
- **Monthly dashboard** with summary figures, a progress ring, a daily line chart, a 12-month chart and a "behind" list.
- Organise habits with **categories**, manual ordering, **archive/restore** and delete; archived habits remain visible in months where they have history.
- Habit actions are available under **More** to keep rows compact.

### AI planning (preview before saving)
- **Messy todo text → structured tasks**: paste unstructured notes and get an editable tree of tasks, saved only after you confirm.
- **Pasted syllabus → study plan**: convert syllabus text into a hierarchical plan of units/chapters.
- Choose a model from the AI page; the list can be refreshed or a custom id entered.
- **Auto Choose** selects a suitable model with deterministic rules and limited fallback, and shows which model was used.
- Supports **NVIDIA NIM** (OpenAI-compatible endpoint) and **Google Gemini** (`gemini-*` model ids are routed to Google).
- AI calls are made only from the backend; the browser never talks to a provider directly.

### Statistics
- Totals, streaks and day/week/month charts.
- Time per folder and per task with drill-down.
- Edit or delete a bad session and add sessions by hand.

### Accounts and settings
- Register/login/logout; each account sees only its own data. The first account adopts any pre-existing data.
- **Settings page** for per-account, encrypted API keys (NVIDIA NIM and Gemini), with a connection test, preferred models and key removal.
- Saved keys override `.env` for that account; `.env` remains the fallback.

### Design
- A responsive "study ledger" interface (paper surfaces, petrol accent, IBM Plex typography).
- Desktop uses a dark navigation rail; phones use a bottom navigation bar.
- Shared controls, collapsible action menus and horizontally scrollable charts on small screens.

---

## Tech stack

- **Backend:** Python, FastAPI, SQLModel / SQLAlchemy
- **Database:** PostgreSQL via **Supabase** (use the connection-pooler URL)
- **AI providers:** NVIDIA NIM and Google Gemini, called server-side through OpenAI-compatible clients and validated with Pydantic
- **Frontend:** plain HTML, CSS and vanilla JavaScript (no build step)
- **Tests:** pytest with a temporary SQLite database and mocked AI calls

---

## Project structure

```
focus-app/
  app/
    main.py            FastAPI entry point, startup, router registration, serves frontend
    config.py          Settings loaded from .env (pydantic-settings)
    database.py        Database engine and table creation
    models.py          Tables: nodes, timer_sessions, habits, habit_logs,
                       habit_goals, habit_settings, api_credentials, users
    auth.py            Password hashing (scrypt) and signed login cookie
    tenancy.py         Per-user filtering and ownership stamping
    credentials.py     Encryption for saved API keys
    routers/           nodes, timers, tree, habits, stats, ai, auth, settings
    ai/
      client.py        Provider calls (NVIDIA NIM / Gemini), validation, retries
      models.py        Curated model guidance and per-task recommendations
      auto.py          Deterministic Auto Choose rules and fallback
      schemas.py       Pydantic schemas for todo and syllabus plans
  frontend/
    index.html, app.js        Tasks page: tree, progress, timers, Pomodoro
    habits.html, habits.js    Habits: checklist, grid, dashboard
    grid.js, dashboard.js     Monthly grid and habit dashboard
    stats.html, stats.js      Statistics page
    ai.html, ai.js            AI todo / syllabus preview and confirm
    settings.html, settings.js  API keys and preferred models
    login.html, login.js, auth.js  Login/register and shared navigation
    app.css                   Design system and responsive layout
  scripts/
    backup.py          Backup helper
  tests/               pytest suite
  PRD.md               Product requirements and project handoff
  DESIGN_SYSTEM.md     Design tokens and UI rules
  DESIGN_STATUS.md     Redesign progress and review notes
  DEVELOPMENT_STATUS.md  Current development status and known limits
  .env.example         Template for local configuration
```

---

## Getting started

### Prerequisites
- Python 3.10+
- A PostgreSQL database (Supabase recommended; use the **pooler** connection string)
- Optional: NVIDIA NIM and/or Google Gemini API keys for the AI features

### Setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env      # Windows: copy .env.example .env
# Edit .env with your real values
uvicorn app.main:app --reload
```

Tables are created automatically on startup. Open http://127.0.0.1:8000 for the app and http://127.0.0.1:8000/docs for the interactive API docs.

Pages:
- `/` — Tasks and timers
- `/habits.html` — Habits
- `/stats.html` — Statistics
- `/ai.html` — AI planning
- `/settings.html` — API keys and models
- `/login.html` — Login / register

### Environment variables (`.env`)

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Supabase/PostgreSQL pooler connection string |
| `NVIDIA_API_KEY` | NVIDIA NIM key (AI page) |
| `NVIDIA_BASE_URL` | NVIDIA NIM endpoint (default: `https://integrate.api.nvidia.com/v1`) |
| `GEMINI_API_KEY` | Google Gemini Developer API key |
| `DEFAULT_AI_MODEL` | Model used when none is chosen on the AI page |
| `SECRET_KEY` | Login cookie signing key (leave blank locally to auto-create `.secret_key`) |
| `ALLOW_REGISTRATION` | Set to `false` after creating your account to block new registrations |
| `COOKIE_SECURE` | Set to `true` when served over HTTPS |
| `ENCRYPTION_KEY` | Key used to encrypt per-account API keys saved on the Settings page |

### Supabase row-level security
Enable RLS on the tables exposed through Supabase's public API (run once in the Supabase SQL editor after startup creates them):

```sql
ALTER TABLE habit_goals ENABLE ROW LEVEL SECURITY;
ALTER TABLE habit_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE api_credentials ENABLE ROW LEVEL SECURITY;
```

---

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

Tests use a throwaway SQLite database and mocked AI providers, never your real database or keys.

---

## Notes and limits

- Never commit `.env`, `.secret_key`, `.encryption_key` or real API keys; `.gitignore` covers them.
- Create your account on first visit, then set `ALLOW_REGISTRATION=false` if the app is private.
- Pomodoro auto-stop only runs while the Tasks page is open (saved time is still capped at the focus length).
- There is no password reset and no automatic restore from backup.
- Backups can be created with `scripts/backup.py`; backup JSON files are ignored by git.

## One-click start (Windows)
After the first-time setup, double-click `start.bat`. It starts the server and opens the browser. Close the window to stop. The normal `uvicorn app.main:app --reload` command still works.

## Deploying later
- Build: `pip install -r requirements.txt`
- Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check: `/api/health`
- Set on the host: `DATABASE_URL`, `SECRET_KEY`, `ENCRYPTION_KEY`, `COOKIE_SECURE=true`, `ALLOW_REGISTRATION=false` (after your account exists) and any AI keys.
- If the host uses the same database as your computer, `ENCRYPTION_KEY` must match the local one (in `.env` or `.encryption_key`), or saved API keys cannot be read.
