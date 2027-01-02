# Step 19: categories, order, archive

Changed: `models.py`, `tenancy.py`, `routers/habits.py`, `habits.html`, `habits.js`, `grid.js`, `dashboard.js`, tests.

Install
1. Stop the server. Unzip over the folder that contains `focus-app`.
2. Back up: `python -m scripts.backup`
3. Start the server (creates the new table `habit_settings`).
4. Supabase SQL Editor, once: `ALTER TABLE habit_settings ENABLE ROW LEVEL SECURITY;`

Test
- Set a category and move a habit with the arrows; the grid follows
- Archive: leaves the checklist; older months with its ticks or goals still show it
- A habit ticked this month stays in this month's grid, marked "(archived)"
- Restore brings it back with goals and history
- `pytest` (32 passed)

Rollback: restore the previous files; the extra table can stay.
Not tested: real browser, Supabase.
