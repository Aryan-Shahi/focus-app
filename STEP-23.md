# Step 23: bug fixes and testing

Fixed
- Fresh installs could fail with `No module named 'psycopg'` (newer SQLAlchemy default driver)
- Pomodoro break was lost when switching pages
- A failed table setup now shows in /api/health/db

Changed: `database.py`, `main.py`, `app.js`, `index.html`, new test. No database or package changes.

Install: unzip over the folder that contains `focus-app`, restart.

Tested: 42 pytest; the original app's PostgreSQL data upgraded to this version with data intact (local server).
Not tested: your Supabase, real browser, real AI keys.

Please check
1. Finish a Pomodoro focus, switch to Habits and back: the break is still counting
2. All five tabs; tick habits and set goals in the monthly grid
3. Settings: test both keys; run Auto Choose

Rollback: restore the previous files.
