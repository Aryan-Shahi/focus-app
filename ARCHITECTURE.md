# Architecture
- `frontend/`: plain HTML and JS, served by FastAPI. `auth.js` loads first (login redirect, menu, error toasts).
  `task-details.js` (deadline/priority/estimate/notes) loads before `app.js`.
- `app/main.py`: app setup. Routers in `app/routers/`.
- Data: SQLModel on Supabase Postgres. `tenancy.py` filters rows by user (add every new owned table there).
  `timer_sessions` is the source of truth for time.
- AI: `app/ai/` calls NVIDIA and Gemini; `auto.py` picks models and fallbacks without an extra AI call.

## Schema changes
New tables: a model (created at startup). Changed tables: a numbered, additive, repeatable function in
`app/migrations.py`. On PostgreSQL call `protect()` for new tables (row-level security).

## Backup
`app/backup.py`, format `focus-app-backup` version 1. Every table is listed in `INCLUDED` or `EXCLUDED`.
A new included table needs a row schema, export, restore, erase and CSV if useful; a new column needs a
field in the row schema (with a default, so older files still load). Bump VERSION only for breaking changes.

## Time
`routers/time_report.py`: actual = finished sessions of an item and its contents. Similar = finished items
sharing at least 30% of title words, else same folder. No AI call. Reports and reminders should reuse it.

## Calendar
`schedule_blocks` holds planned time (day + "HH:MM", local, not past midnight), separate from deadlines.
`GET /api/calendar?start&end&today` returns blocks, deadlines and unplanned open tasks.

## Recurring tasks
`app/recurrence.py`. `recurrences` is the template; `recurrence_occurrences` (unique series + day) records
every handled day and links its ordinary task. Pages call `POST /api/recurrences/sync?today=` on load;
future days are only previews. Untouched = same as template, no time, not planned.
With `keep_missed` off, an untouched older task is removed when a newer one is made (day kept as "missed").
Actions: create_recurring_task, update_recurring_task, add_occurrence, skip_occurrence, delete_recurring_task.

## Actions (the future agent's only way to change data)
`app/actions/`: name + Pydantic schema + handler + undo. `run()` validates, executes and writes
`action_log` in one transaction. Ownership comes from the session. No raw SQL from callers.
- `GET /api/actions` (names and input schemas), `POST /api/actions/{name}`
- `GET /api/actions/history`, `POST /api/actions/history/{id}/undo` (refused if the item changed since)
- Now: create_task, update_task, complete_task, capture_inbox, update_inbox, organize_inbox, delete_inbox,
  schedule_task, update_block, unschedule.
- `destructive` actions need `?confirm=true`.
- Task create/rename/tick routes use them too.
- Each later feature adds its actions. Destructive actions must require confirmation when added.

## Task fields
`due_date` + optional `due_time` are the deadline in local wall-clock time. Calendar blocks (step 45)
must be a separate table so scheduling never changes a deadline. `priority` 0-3. `completed_at` is UTC.
