# Step 15: navigation fix

## What changed
- One shared menu (frontend/auth.js) replaces four hand-copied ones
- Browser must revalidate pages and scripts (no stale copies)
- /api/health/db no longer returns raw database error text

## Install
Stop the server, back up your project folder, then unzip over the folder that CONTAINS `focus-app`
(replace files). No database migration, no new packages.

    cd focus-app
    uvicorn app.main:app --reload
    pip install -r requirements-dev.txt
    pytest        # expect 26 passed

Then press Ctrl+F5 (Mac: Cmd+Shift+R) once on each of the four pages.

## Check
Open Tasks, Habits, AI, Statistics in turn: all four tabs plus Log out always show; the current one is bold.

## Rollback
Restore your backup folder.

## Limitations
The disappearing tab was not reproduced. See DEVELOPMENT_STATUS.md for other known issues.
