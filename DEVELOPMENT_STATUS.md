# Development status

## Completed
- Steps 1-14 (PRD.md section 8): code present; backend tests pass
- Step 15: shared navigation, no-cache for pages/scripts, safer /api/health/db

## Current state and features
FastAPI + Supabase/SQLModel + vanilla JS. Folders/tasks, stopwatch/Pomodoro, basic habits,
statistics, accounts, NVIDIA NIM todo/syllabus preview and confirm.

## Incomplete
Monthly habit grid, goals, monthly stats, categories/order/archive, Gemini, API key settings, Auto Choose.

## Known bugs / limits
- Habit streaks and totals only cover the last 182 days (Step 16)
- "Today" on the Habits page does not roll over at midnight until reload (Step 16)
- Pomodoro break is lost when you switch pages; auto-stop happens only while Tasks is open
  (saved time is still capped at the focus length)
- A database setup failure at startup is only printed as a warning

## Architecture decisions
- Menu is defined once in frontend/auth.js (bump ?v= when that file changes)
- Goals will go in a NEW table habit_goals (habit, month, target). No goal row = "no goal"
- Auto Choose will use deterministic rules, no extra AI call

## Testing
26 pytest pass (SQLite, mocked AI). Menu checked in jsdom. Not tested: real browser, Supabase, NVIDIA.

## Roadmap
16 goals + month API, all-time streaks, database backup/migration
17 monthly grid UI (30+ habits)
18 monthly dashboard, charts, history, categories/order/archive
19 Gemini provider
20 encrypted API key settings
21 Auto Choose + fallback
22 AI improvements, remaining bugs, full testing
23 visual redesign
