# Step 17: monthly grid

Changed: `frontend/grid.js` (new), `habits.html`, `habits.js`. No database or package changes.

Install: unzip over the folder that contains `focus-app`, restart the server, reload Habits.

Test:
- Tick a day: checklist and charts update too
- Set or clear a goal: progress updates
- Previous/Next: 28 to 31 days, each month keeps its own goals
- "Copy last month's goals" fills only empty goals, after you confirm
- Future days cannot be ticked
- `pytest` (30 passed)

Rollback: restore the previous files.

Not tested: real browser (layout, sticky columns, scrolling) and Supabase.
Limit: dashboard charts come in Step 18.
