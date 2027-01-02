# Step 35
Apply: extract the ZIP over your project folder (nothing to delete, no new dependencies, no database change).

Run:
    pytest
    uvicorn app.main:app --reload

Check:
1. Press Ctrl+F5 on Tasks. Add, tick, rename and move a task.
2. Start and stop a stopwatch; the task name shows in the timer bar.
3. Set Pomodoro focus to 0.1 min; it stops by itself and the break starts.
4. Open two tabs, start a timer, reload the second, stop in one, then press Stop in the other: one error, then the buttons correct themselves.

Commit: Step 35: faster Tasks refresh and timer error fixes
