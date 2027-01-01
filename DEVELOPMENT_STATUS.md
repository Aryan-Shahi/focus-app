# Development status

## Completed
- Steps 1-14 (PRD.md section 8): code present; backend tests pass
- Step 15: shared navigation, no-cache for pages/scripts, safer /api/health/db
- Step 16: monthly goals + month API, all-time streaks/totals, midnight rollover, backup script
- Step 17: monthly grid (frontend/grid.js): ticks, goals, progress, copy last month's goals, month switching

## Current state and features
FastAPI + Supabase/SQLModel + vanilla JS. Folders/tasks, stopwatch/Pomodoro, basic habits,
statistics, accounts, NVIDIA NIM todo/syllabus preview and confirm.

## Incomplete
Monthly dashboard and charts, categories/order/archive, Gemini, API key settings, Auto Choose.

## Known bugs / limits
- Pomodoro break is lost when you switch pages; auto-stop happens only while Tasks is open
  (saved time is still capped at the focus length)
- A database setup failure at startup is only printed as a warning

## Architecture decisions
- Menu is defined once in frontend/auth.js (bump ?v= when that file changes)
- Goals live in habit_goals (habit, month, target). No row = no goal; goals are not carried over
- Progress = sum(min(actual, goal)) / sum(goal), only habits with goals
- Auto Choose will use deterministic rules, no extra AI call

## Testing
30 pytest pass (SQLite, mocked AI). Menu and grid (35 habits) checked in jsdom. Not tested: real browser, Supabase, NVIDIA.

## Roadmap
18 monthly dashboard, charts, history, categories/order/archive
19 Gemini provider
20 encrypted API key settings
21 Auto Choose + fallback
22 AI improvements, remaining bugs, full testing
23 visual redesign
