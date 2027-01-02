# Development status

## Completed
- Steps 1-14 (PRD.md section 8): code present; backend tests pass
- Step 15: shared navigation, no-cache for pages/scripts, safer /api/health/db
- Step 16: monthly goals + month API, all-time streaks/totals, midnight rollover, backup script
- Step 17: monthly grid (frontend/grid.js): ticks, goals, progress, copy last month's goals, month switching
- Step 18: monthly dashboard (cards, ring, daily line, 12-month chart, behind list) and history API
- Step 19: habit categories, manual order, archive/restore
- Step 20: Google Gemini provider (OpenAI-compatible endpoint), key from .env
- Step 21: Settings page with encrypted per-account keys, connection test, preferred models
- Step 22: Auto Choose (rules in app/ai/auto.py), limited fallback, shows the model used
- Step 23: database driver fix, Pomodoro break kept across pages, setup failures shown, PostgreSQL 16 upgrade test

## Current state and features
FastAPI + Supabase/SQLModel + vanilla JS. Folders/tasks, stopwatch/Pomodoro, basic habits,
statistics, accounts, NVIDIA NIM and Gemini todo/syllabus preview and confirm.

## Incomplete
 categories/order/archive.

## Known bugs / limits
- Pomodoro auto-stop happens only while Tasks is open (saved time is still capped at the focus length)
- No password reset; no automatic restore from backup

## Architecture decisions
- Menu is defined once in frontend/auth.js (bump ?v= when that file changes)
- Goals live in habit_goals (habit, month, target). No row = no goal; goals are not carried over
- Progress = sum(min(actual, goal)) / sum(goal), only habits with goals
- Auto Choose will use deterministic rules, no extra AI call

- Category/order/archive live in habit_settings; archived habits stay in months where they have history

- Model ids starting with gemini- go to Google; all others to NVIDIA. Gemini uses prompt-only JSON + Pydantic

- Saved key overrides .env for that account; .env stays the fallback for all accounts

## Testing
42 pytest pass (SQLite, mocked AI). Menu and grid (35 habits) checked in jsdom. Upgrade from the original schema verified on local PostgreSQL 16.
Not tested: real browser, Supabase, NVIDIA.

## Roadmap
24 visual redesign

## Step 35: Tasks page speed and Pomodoro retry fix (awaiting your confirmation)
- Tasks refresh: 3 sequential requests -> 2 parallel. Responses over 1 KB are compressed.
- Fixed: a failed Pomodoro auto-stop retried every second; failed Start/Stop left stale buttons.
- Tests: 43 pass on SQLite. Refresh and retry checked with a stubbed browser. Not checked: real browser, Supabase.
- Next: Step 36 (habit ticks).

## Step 36: habit ticks (awaiting your confirmation)
- 5 quick ticks: 15 reload requests before, 3 after (simulated browser). 43 tests pass on SQLite.
- Not checked: real browser, Supabase. Next: Step 37 (Statistics and folder copy speed).

## Step 37: Statistics and folder copy (awaiting your confirmation)
- Copying a test tree (5 folders, 5 tasks): SELECTs 25 -> 5.
- Period, single-task and recent statistics now fetch only the rows they need (timing not measured).
- 45 tests pass on SQLite. Not checked: Supabase. Next: Step 38 (AI timeouts, retries, duplicate saves).

## Step 38: AI reliability (awaiting your confirmation)
- Double click on "Confirm and save" sends one save (simulated browser).
- SDK retry removed (a timed-out call waits 120 s, was up to about 240 s). A brief provider error now shows at once in manual mode.
- 47 tests pass with mocked AI. Not checked: real NVIDIA or Gemini keys. Next: Step 39 (login, settings, session expiry).

## Step 39: login and settings (awaiting your confirmation)
- Double submit ignored, network errors shown, failed connection test no longer stuck on "Testing...".
- 48 tests pass on SQLite. Browser behaviour not tested. Next: Step 40 (deployment readiness, launcher, final docs).

## Step 40: deployment readiness and launcher (awaiting your confirmation)
- Versions pinned to those in your .venv. 48 tests pass with them on Linux. `start.bat` not run on Windows.
- Phase 1 steps 35-40 delivered. Remaining limits: KNOWN_ISSUES.md. Not measured: real page load, memory, Supabase query times.
