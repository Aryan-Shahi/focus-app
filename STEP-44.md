# Step 44: Quick Capture inbox

## Apply (after step 43)
1. Stop the server.
2. Download a backup (Settings), as this step adds a database table.
3. Extract this ZIP into `focus-app`, replacing files.
4. Start with `start.bat`; check http://127.0.0.1:8000/api/health/db says "connected"; press Ctrl+F5.

No new packages or `.env` change. The table is created automatically with row-level security on.

## Commit
    git add app frontend tests *.md
    git commit -m "Step 44: Quick Capture inbox"
