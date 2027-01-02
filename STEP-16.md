# Step 16: monthly goals (backend)

## Changed
- New table `habit_goals`; no existing table or data is modified
- `GET /api/habits/month/{year}/{month}?today=YYYY-MM-DD`
- `PUT /api/habits/{id}/goals/{year}/{month}` with `{"target": 20}` (null removes)
- Streaks, total completions and active days now cover all history
- Habits page rolls over at midnight
- No visible goal UI yet (Step 17)

## Install
1. Stop the server. Unzip over the folder that contains `focus-app`.
2. Back up (inside `focus-app`): `python -m scripts.backup`
   Keep the JSON private: it contains your account data. It is a data export; there is no automatic restore.
3. `uvicorn app.main:app --reload` (the table is created on startup)
4. In Supabase SQL Editor, run once: `ALTER TABLE habit_goals ENABLE ROW LEVEL SECURITY;`
   This blocks Supabase's public API from the table.

## Test
`pytest` (expect 30 passed). At /docs, while logged in, set a goal and open the month endpoint.

## Percentages
Per habit: completions / goal, max 100%. Overall: capped completions / total goals.
"Behind": fewer completions than an even pace to today.

## Rollback
Restore the old files. The extra table can stay.

## Not tested
Real Supabase and real browser.
