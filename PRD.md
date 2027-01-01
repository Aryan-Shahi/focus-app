# Focus / Study Productivity App: Product Requirements & Project Handoff

> Purpose of this file: give any engineer or AI assistant full context on what this project is,
> what is already built, how it is built, and what comes next. Last updated after Step 14.

## 1. Product summary

A web app for students and self-learners that combines, in one tool:

1. AI-assisted todo list creation (messy free text -> structured todos)
2. AI-assisted syllabus -> study plan (pasted syllabus text -> editable hierarchical tree of units/chapters)
3. Habit tracking with graphs
4. Focus timers (Pomodoro and stopwatch) attached to tasks
5. Hierarchical folders with recursive time roll-up, progress bars and full statistics

Differentiators (not "just another all-in-one app"):
- Converts messy input into structure with AI (todos and syllabi), always with a preview-and-confirm step before saving.
- Attributes time deeply to a hierarchy (task -> folder -> subject).
- Shows clear progress (percent done/left, items done/left) per subject, chapter and folder.

Audience: the owner (a BSc CSIT student in Nepal) for private use now; user accounts and wider use later.

## 2. Constraints and locked decisions

- Web only for now. No mobile planning.
- Owner only knows Python: backend is Python.
- Backend: FastAPI. DB: Supabase (PostgreSQL) via SQLModel/SQLAlchemy using the **connection pooler URL** (not the direct port) in `DATABASE_URL`.
- AI: NVIDIA NIM through its OpenAI-compatible endpoint, called **only from the backend**, with the owner's own key in `.env`. Use guided JSON / structured output validated with Pydantic. The **model name is a request parameter**, never hardcoded. The frontend never calls the AI provider.
- Frontend: plain HTML + vanilla JavaScript, no framework, minimal styling. A framework may come later without backend changes.
- Version control: GitHub, one small feature per commit.
- Out of scope for now: mobile app, PDF syllabus upload, heavy UI design, per-user API keys, multi-provider AI switching (should stay architecturally possible).

## 3. How the owner wants to work (rules for AI assistants)

- One step at a time. Each step is moderately large (several related sub-tasks), not trivial, and token-efficient.
- Deliver changes as files: a ZIP with the changed/new files in repo layout plus a `STEP-N.md` listing exactly which files to add, replace or edit, commands to run, how to verify, and a commit message. Do not paste large code into chat.
- Do not modify unrelated files. Do not assume files from future steps exist.
- Wait for the owner to confirm a step works before starting the next.
- Test before delivering where possible; be honest about what was and was not verified (e.g. tested on SQLite, not yet on Supabase).
- Keep code simple and working; prefer clarity over cleverness.

## 4. Tech stack and repo layout

```
focus-app/
  .env.example          DATABASE_URL, NVIDIA_API_KEY, NVIDIA_BASE_URL, DEFAULT_AI_MODEL
  .gitignore            ignores .env, .venv, __pycache__
  requirements.txt      fastapi, uvicorn[standard], sqlmodel, psycopg2-binary, pydantic-settings, openai
  README.md
  app/
    main.py             FastAPI app, lifespan (creates tables), health routes, router registration, serves /frontend
    config.py           Settings from .env (pydantic-settings)
    database.py         engine (None if DATABASE_URL unset), create_db_and_tables(), get_session()
    models.py           SQLModel tables (see section 5)
    routers/
      nodes.py          CRUD, move, copy for the hierarchy
      timers.py         start/stop/current/list timer sessions
      tree.py           whole hierarchy with roll-up time and progress
      habits.py         habits, daily logs, overview/stats
      ai.py             AI model list, todo/syllabus preview and confirm
      stats.py          statistics from timer sessions (summary, breakdown, drill-down, delete session, recompute)
      auth.py           register, login, logout, me
    auth.py             password hashing (scrypt), signed login cookie, require_user dependency
    tenancy.py          automatic per-user filtering of all queries and owner stamping of new rows
  tests/                pytest suite (always uses a throwaway SQLite database)
    ai/
      client.py         NVIDIA NIM calls (OpenAI SDK), guided JSON with fallback, Pydantic validation, retries
      models.py         curated model guidance + per-task recommendations
      schemas.py        TodoPlan and SyllabusPlan (Pydantic)
  frontend/
    index.html, app.js  Tasks page: tree, progress bars, timers, move/copy
    habits.html, habits.js  Habits page: checklist, graph, heatmap, stats
    ai.html, ai.js          AI page: model dropdown, todo/syllabus preview (editable) and confirm
    stats.html, stats.js    Statistics page: cards, day/week/month charts, per-folder time, drill-down, recent sessions
    login.html, login.js, auth.js   Login page; auth.js redirects to login on 401, adds Log out, shows toast messages instead of alert()
```

Run: `pip install -r requirements.txt`, copy `.env.example` to `.env`, set `DATABASE_URL`, then `uvicorn app.main:app --reload`. Interactive API docs at `/docs`. The static frontend is mounted last at `/` so it does not shadow `/api/*`.

## 5. Data model (current)

Tables are created by `SQLModel.metadata.create_all` at startup (no migration tool yet; it creates missing tables but never alters existing ones).

- **users** (`User`): `id`, `email` (unique), `password_hash`, `created_at`. `nodes`, `habits` and `timer_sessions` each have a `user_id` owner column (added automatically to older databases at startup; the first registered user adopts pre-existing rows). `habit_logs` are owned through their habit. One running timer **per user** is enforced by a partial unique index on `timer_sessions(user_id) WHERE ended_at IS NULL`.
- **nodes** (`Node`): one table for folders, tasks and syllabus units.
  `id`, `parent_id` (self FK, `ON DELETE CASCADE`, null = top level), `node_type` (`folder` | `task` | `unit`), `title`, `is_done`, `position` (order among siblings), `total_seconds` (a node's **own** cached time; only tasks receive time), `created_at`.
  Rules: a task cannot contain children. Deleting a node deletes its subtree (database cascade).
- **timer_sessions** (`TimerSession`): `id`, `node_id` (FK cascade), `mode` (`stopwatch` | `pomodoro`), `started_at`, `ended_at` (null while running), `duration_seconds`. One row per run; this is the **source of truth for all statistics**. A partial unique index (`one_running_timer`, created in `create_db_and_tables`) allows only one row with `ended_at IS NULL`, so "one timer at a time" is enforced by the database, not just the UI.
- **habits** (`Habit`): `id`, `name`, `created_at`.
- **habit_logs** (`HabitLog`): `id`, `habit_id` (FK cascade), `log_date` (date). A row means "done that day"; no row means not done. Unique on (`habit_id`, `log_date`).

## 6. API (current)

Nodes (`/api/nodes`)
- `POST /api/nodes` {title, node_type, parent_id?} create
- `GET /api/nodes?parent_id=` list direct children (omit for top level); `GET /api/nodes/{id}`
- `PATCH /api/nodes/{id}` {title?, is_done?}
- `POST /api/nodes/{id}/move` {parent_id|null}; `POST /api/nodes/{id}/copy` {parent_id|null}
  (refuse destinations that are tasks, the node itself or its descendants; copies start unchecked with zero time and sessions are not copied; copying into the same parent appends " (copy)")
- `POST /api/nodes/{id}/reorder` {direction: up|down}: swap with the neighboring sibling (positions are renumbered 0..n-1)
- `DELETE /api/nodes/{id}` (cascades)

Tree (`/api/tree`)
- `GET /api/tree` returns the full nested hierarchy. Per node: `total_seconds` (own + everything inside), `own_seconds`, `items_total`, `items_done`, `items_left`, `percent_done`, `percent_left`, `children`. "Items" are descendants of type `task` or `unit`; folders are not counted.

Timers (`/api/timers`)
- `POST /start` {node_id (must be a task or unit), mode}: 409 if a timer is already running
- `POST /stop` (optional body `{cap_seconds}`): server computes duration from its own clock (capped at `cap_seconds` if given, used by Pomodoro), saves it, adds it to the node's `total_seconds`
- `GET /current` running session or null; `GET ?node_id=` saved sessions, newest first

Habits (`/api/habits`)
- `POST /`, `GET /`, `PATCH /{id}`, `DELETE /{id}` (deleting removes history)
- `PUT /{id}/logs/{YYYY-MM-DD}` {done: bool}: idempotent set/unset
- `GET /overview?end=YYYY-MM-DD&days=182` habits, logs, zero-filled per-day counts, and stats (current streak, longest streak, total completions, active days, average per day). The browser sends its own local "today" so server timezone never decides the date.

AI (`/api/ai`)
- `GET /models` (guidance list, default, recommended-per-task, whether the key is configured); `GET /models/live` (model ids visible to the NVIDIA key)
- `POST /todos/preview` {text, model?} and `POST /syllabus/preview` {text, model?}: call NVIDIA, return a validated plan, **save nothing**
- `POST /todos/confirm` {plan, parent_id?} and `POST /syllabus/confirm` {plan, parent_id?}: save the (user-edited) plan in one transaction
  - Todo mapping: plan title -> folder; group -> folder; task -> task; task with subtasks -> folder of tasks; milestones -> "Milestones" folder of `unit` nodes
  - Syllabus mapping: subject -> folder; every unit/subunit -> `unit` node (checkable, can hold a timer); limits: 500 nodes, 6 levels
- AI behavior: tries top-level `guided_json` first (works on NVIDIA's hosted API), falls back to prompt-only JSON if rejected, strips `<think>` blocks and code fences, validates with Pydantic and retries up to 3 times. Errors map to clear HTTP codes (503 no key, 429 rate limit, 504 timeout, 502 other).

Stats (`/api/stats`, all from finished sessions, days follow the browser's `tz_offset`)
- `GET /summary` (today/week/month/all-time, sessions, averages, streaks, daily/weekly/monthly series), `GET /breakdown?period=day|week|month|last7|last30|all` (per folder/task, rolled up), `GET /node/{id}` (drill-down), `GET /recent`, `DELETE /sessions/{id}` (also corrects the task total), `POST /recompute` (rebuild stored task totals), `POST /sessions` (add a finished session by hand: node_id, day, start HH:MM, minutes, tz_offset), `PATCH /sessions/{id}` (change a session's length)

Auth (`/api/auth`, public): `POST /register`, `POST /login`, `POST /logout`, `GET /me`. Every other `/api/*` route except health requires the login cookie (HttpOnly, signed, 30 days); wrong passwords lock an email for 5 minutes after 5 tries; `ALLOW_REGISTRATION=false` closes sign-up. Requests for another user's rows return 404.

Health: `GET /api/health`, `GET /api/health/db`.

## 7. Frontend behavior (current)

- **Tasks page**: loads `/api/tree` in one request. Collapsible folders (state in localStorage). Per folder: progress bar plus text "done/total done, left, % done, % left" and rolled-up time. Per task: checkbox, own time, Start/Stop button (other Start buttons disabled while a timer runs). A green bar shows the running task with a live clock (reloading restores it because the timer lives on the server). Add, rename, delete, Move and Copy (destination dialog).
- **Habits page**: add/rename/delete habits; checklist for a chosen day (up to 6 months back); bar+line chart of habits completed per day (last 30 days, SVG); GitHub-style heatmap (6 months, grey = none, light to dark greens by share of habits done); stats line. Everything redraws after each tick.
- Known duplication: the small `api()` fetch helper is copied in `app.js` and `habits.js` (to be shared later).

- **AI page**: model dropdown (recommended models with speed/accuracy notes and a per-task suggestion, optional live refresh from NVIDIA, or a typed custom model id), choice of todo or syllabus, destination folder, then an **editable preview** (tables for todos, a tree for syllabi) and Confirm/Discard.
- **Pomodoro**: timer mode selector with configurable focus/break minutes (saved in the browser). Focus shows a countdown; at zero the session is stopped with the duration capped at the focus length, a sound/notification plays and a break countdown starts (the break is client-side only and not stored). Timers work on tasks and units.

## 8. Build history

1. Skeleton: FastAPI, config, DB connection, health checks, static frontend
2. Models `nodes`, `timer_sessions` + auto table creation
3. Nodes CRUD endpoints
4. Frontend tree (add, rename, check, delete)
5. Timer backend with one-running-timer rule
6. Timer controls and live clock in the page
7. Tree endpoint with roll-up and progress; move/copy; collapsible UI
8. Habit tracker (tables, endpoints, graph, heatmap, streaks)
9. AI foundation (NVIDIA NIM client, model guidance, todo parser, syllabus parser, preview/edit/confirm) plus Pomodoro and timers on units
10. Statistics page (totals, streaks, day/week/month charts, per-folder time)
11. Stats drill-down, delete bad sessions, rebuild task totals
12. User accounts with per-user data isolation and automatic database upgrade
13. Automated tests (pytest), toast messages instead of alerts, docs refresh
14. Reorder items with up/down buttons; add and edit sessions by hand on the Stats page
15. Single shared navigation menu, no stale cached pages, public database check no longer exposes error details

Verification so far: backend tested against SQLite and the pages smoke-tested in jsdom; Supabase/real-browser confirmation is done by the owner at each step.

## 9. Roadmap

The original brief is fully built. Possible next work, none of it started:
1. Fixes from real-world runs (first real NVIDIA calls, Supabase behavior).
2. A proper migration tool (e.g. Alembic) instead of the small automatic upgrades in `database.py`.
3. Shared frontend helper (the small `api()` function is still copied in several JS files), true drag-and-drop ordering (up/down buttons exist).
4. Later: user-supplied NVIDIA API key, PDF syllabus upload, optional framework frontend, mobile app.

## 10. Known limitations and notes

- `total_seconds` on a node is a cache of its own time; roll-ups are computed on read in `/api/tree`. Deleting a session corrects it automatically; `POST /api/stats/recompute` rebuilds it from sessions.
- Login uses a signed cookie with `SameSite=Lax` and JSON-only write endpoints; there is no separate CSRF token, no password reset and no email verification. Set `SECRET_KEY` and `COOKIE_SECURE=true` when serving over the internet.
- Automated tests live in `tests/` (run `pytest`); they cover the backend only, not the browser pages, and use a mocked NVIDIA client.
- Schema changes to existing tables need manual SQL until a migration tool is added.
- AI features have been tested only with a mocked NVIDIA client (the build sandbox cannot reach NVIDIA). The first real call needs a valid `NVIDIA_API_KEY`; model ids in `app/ai/models.py` come from build.nvidia.com and may need adjusting. Use the page's Refresh button to see the ids your key can use.
- Pomodoro settings and break state live in the browser; the focus session itself lives on the server.
