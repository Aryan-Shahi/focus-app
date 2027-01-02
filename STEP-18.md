# Step 18: monthly dashboard

Changed: `frontend/dashboard.js` (new), `habits.html`, `grid.js`, `app/routers/habits.py`, tests.
New endpoint: `GET /api/habits/history/{year}/{month}`. No database or package changes.

Install: unzip over the folder that contains `focus-app`, restart the server, reload Habits.

Test:
- Dashboard under the grid updates after ticks and goal changes
- Previous/Next changes the cards, ring and charts
- `pytest` (31 passed)

Rollback: restore the previous files.
Not tested: real browser layout, Supabase.
Moved to Step 19: categories, manual order, archive.
