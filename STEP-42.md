# Step 42: backup, export and restore

## Apply (after step 41)
1. Stop the server.
2. Extract this ZIP into `focus-app`, replacing files.
3. Start with `start.bat`, open Settings, press Ctrl+F5.

No new packages, no database change, no `.env` change. Test with TESTING.md (download a backup first).

## Commit
    git add app frontend tests *.md
    git commit -m "Step 42: backup, CSV export and restore"
