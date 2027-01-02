# Changelog
## Step 47
- Repeating tasks (daily, weekly on chosen days, monthly, selected dates, custom intervals, end date),
  managed on Calendar: edit future, edit or skip one day, pause, end, delete. Included in backups.

## Step 46
- Month view. Drag planned blocks to another day (with Undo) and unplanned tasks onto a day.
  Past unfinished blocks are marked. Deadlines cannot be dragged.

## Step 45
- Calendar page (day and week): work blocks, breaks, deadlines shown separately, edit/move, unplanned list,
  start a timer from a block. In backups and CSV. New `schedule_blocks` table.

## Step 44
- Inbox page and Quick Capture (menu button or "q"). Make tasks (folder, deadline, priority, estimate),
  change type, archive, delete. Included in backups and CSV. New `inbox_items` table.
- Destructive actions now require confirmation.

## Step 43
- Estimated vs actual: row label, task history and similar-task average in Details ("Use as estimate"),
  comparison table on Statistics.

## Step 42
- Settings: versioned JSON backup (no passwords, keys or undo history), six CSV exports.
- Restore with validation: add as copies, or replace (typed confirmation, safety download first).
- Single-account `scripts/backup.py` files can be restored too.

## Step 41
- Tasks have a deadline, optional time, priority, estimate and notes (More > Details), shown on the row.
- Completion time is recorded from now on.
- Automatic numbered database upgrades; new `action_log` and `schema_migrations` tables.
- Backend actions with validation, history and undo. Copies keep priority, estimate and notes, not deadlines.

## Step 40
- Pinned dependencies and Python version, Windows launcher, deployment notes.

## Step 39
- Login and Settings: no double submit, clear network errors, duplicate sign-up handled.

## Step 38
- AI: no double save, no hidden retry, time limit on output repair, faster AI page and saving.

## Step 37
- Faster Statistics (period, task and recent queries filtered in the database) and folder copying.

## Step 36
- Habit ticks: one reload after the last save, no outdated redraws.

## Step 35
- Faster Tasks refresh, gzip compression, Pomodoro retry and Start/Stop error fixes.
