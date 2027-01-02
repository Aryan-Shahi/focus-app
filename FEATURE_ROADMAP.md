# Phase 2 roadmap (Phase 1 ended at Step 40)

| Step | Work | Needs | State |
|---|---|---|---|
| 41 | Migrations, deadline/priority/estimate/notes/completion time, action layer, history + undo API | - | done (owner moved on) |
| 42 | Backup download, CSV export, validated restore (new tables must join it) | 41 | done (owner moved on) |
| 43 | Estimated vs actual: difference, percent, history, similar tasks | 41 | done (owner moved on) |
| 44 | Quick Capture inbox with shortcut; convert to task | 41 | done (owner moved on) |
| 45 | Calendar day/week: time blocks, breaks, planned sessions; schedule inbox items | 41 | done (owner moved on) |
| 46 | Calendar month, drag-and-drop, rescheduling | 45 | done (owner moved on) |
| 47 | Recurring tasks: rules, occurrences, edit one/future, pause, end | 45 | delivered, awaiting confirmation |
| 48 | Routines: ordered groups, manual and scheduled start | 47 | next |
| 49 | Reminders: in-app and browser notifications, no repeats | 45, 47, 48 | |
| 50 | AI weekly review from summarised statistics (NVIDIA/Gemini) | 41, 43 | |
| 51 | Agent readiness (remaining actions, confirmation), full regression, docs | all | |

## State at the start of Phase 2
| Feature | Found |
|---|---|
| Calendar, recurring tasks, routines, inbox, reminders, weekly review | missing |
| Estimated vs actual | partial: time is tracked, no estimates (added in 41) |
| Backup / restore | partial: `scripts/backup.py` dumps tables; no export UI, no restore |
| Agent actions | missing (started in 41) |
| Notifications | only Pomodoro beep/notification while the Tasks page is open |

Notes: timers have no pause (stopping ends a session), so paused time is never counted.
Reminders will work only while the app is open; closed-browser push needs an always-on server.

## Worth considering later (not planned)
- A "Today" page (due, planned and habits together): most useful after step 46.
- Search across tasks and notes.
- An Undo button in the page (the API exists from step 41).
