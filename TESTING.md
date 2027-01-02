# Testing
- Run: `pip install -r requirements-dev.txt`, then `pytest` (throwaway SQLite, mocked AI).
- Step 41: 54 tests pass (Linux, Python 3.12; the project pins 3.14.3, not run there).
- Also checked for step 41: upgrade from the step 40 code with data on PostgreSQL 16 (rows unchanged,
  actions and undo work, step 40 code still runs afterwards); Chromium at 1200px and 390px.
- Not checked: Supabase, Windows, real phones, real AI keys.

## Step 47
81 tests pass; upgrade, restore and skip also checked on PostgreSQL 16; used in Chromium at 360px.
Not checked: Supabase, Windows, real phones, a real overnight rollover.

1. Calendar > New repeating task, daily: today's task appears on Tasks once, even after reloading.
2. Tick it, reload: no second copy. Next day it appears again.
3. On a future day: "Edit this day" and "Skip".
4. Edit future (rename), Pause, Resume, End, Delete.

## Step 46
74 tests pass; month view, dragging and Undo used in Chromium (1200px, 360px month view). Not checked:
Firefox, Safari, Supabase, Windows, real phones.

1. Calendar > Month. Arrows change month; click a day to open it.
2. Drag a block to another day, then Undo.
3. Drag an unplanned task onto a day and save the times. Deadlines stay unchanged.

## Step 45
73 tests pass; upgrade and undo also checked on PostgreSQL 16; used in Chromium at 360px and 1200px.
Not checked: Supabase, Windows, real phones.

1. Calendar > Plan an unplanned task; add a break; add a second task.
2. Move a block to another day: the task's deadline stays the same.
3. Week view, arrows and Today work. Start on a block opens Tasks with the timer running.
4. Remove a block: the task is still on Tasks.

## Step 44
70 tests pass; upgrade and undo also checked on PostgreSQL 16; capture, organize and menu used in Chromium
at phone and desktop widths. Not checked: Supabase, Windows, real phones.

1. On any page press q, type, press Enter. The item is on the Inbox page.
2. Make task: choose a folder and deadline; check Tasks.
3. Archive one, view Archived, Reopen. Delete one (asks first).
4. Typing q inside a text box must not open the capture box.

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
