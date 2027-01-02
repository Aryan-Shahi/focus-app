# Testing
- Run: `pip install -r requirements-dev.txt`, then `pytest` (throwaway SQLite, mocked AI).
- Step 41: 54 tests pass (Linux, Python 3.12; the project pins 3.14.3, not run there).
- Also checked for step 41: upgrade from the step 40 code with data on PostgreSQL 16 (rows unchanged,
  actions and undo work, step 40 code still runs afterwards); Chromium at 1200px and 390px.
- Not checked: Supabase, Windows, real phones, real AI keys.

## Manual checks after step 41
1. Your tasks, ticks and times look the same as before.
2. Tasks > More > Details: set a past deadline, priority, estimate, notes; labels appear.
3. Tick the task: "Overdue" becomes "Due". Reload: values remain.
4. A time without a date is refused. Clearing all fields removes the labels.
5. Start/stop a timer and tick a habit as usual.
