# Testing
- Run: `pip install -r requirements-dev.txt`, then `pytest` (throwaway SQLite, mocked AI).
- Step 41: 54 tests pass (Linux, Python 3.12; the project pins 3.14.3, not run there).
- Also checked for step 41: upgrade from the step 40 code with data on PostgreSQL 16 (rows unchanged,
  actions and undo work, step 40 code still runs afterwards); Chromium at 1200px and 390px.
- Not checked: Supabase, Windows, real phones, real AI keys.

## Step 43
66 tests pass; row labels, Details and Statistics used in Chromium at 390px. Not checked: Supabase, Windows.

1. Give a task a 1 minute estimate, run its timer over 1 minute, stop: the row shows how far over.
2. Details shows tracked time, days, and (once a similar task is finished) an average.
3. Tick it: Statistics > Estimated vs actual lists it.

## Step 42
62 tests pass. Replace and add restores also checked on PostgreSQL 16, your three script backups pass
validation, and the Settings page was used in Chromium at 390px. Not checked: Supabase, Windows.

1. Settings > Download backup. Open it: your items are there, no keys.
2. Download each CSV and open one in a spreadsheet.
3. Choose the backup, "Add as copies", Restore: a "Restored <date>" folder appears; delete it and any "(restored)" habits.
4. Optional: "Replace all", type REPLACE. A safety file downloads and your data looks the same.

## Manual checks after step 41
1. Your tasks, ticks and times look the same as before.
2. Tasks > More > Details: set a past deadline, priority, estimate, notes; labels appear.
3. Tick the task: "Overdue" becomes "Due". Reload: values remain.
4. A time without a date is refused. Clearing all fields removes the labels.
5. Start/stop a timer and tick a habit as usual.
