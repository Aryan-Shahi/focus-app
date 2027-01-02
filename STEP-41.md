# Step 41: task details and action layer

## Apply
1. Stop the server.
2. Back up first: `.venv\Scripts\python.exe -m scripts.backup`
3. Extract this ZIP into your `focus-app` folder and replace files when asked.
4. Start with `start.bat`. The database upgrade runs once, automatically (adds columns, deletes nothing).
5. Open http://127.0.0.1:8000/api/health/db and expect "connected". Then press Ctrl+F5 on Tasks.

No new packages and no `.env` changes. To test, follow TESTING.md.

## Supabase check
In the SQL editor (safe for this app when it connects as the table owner, the Supabase default):

    ALTER TABLE users ENABLE ROW LEVEL SECURITY;
    ALTER TABLE nodes ENABLE ROW LEVEL SECURITY;
    ALTER TABLE timer_sessions ENABLE ROW LEVEL SECURITY;
    ALTER TABLE habits ENABLE ROW LEVEL SECURITY;
    ALTER TABLE habit_logs ENABLE ROW LEVEL SECURITY;
    ALTER TABLE habit_goals ENABLE ROW LEVEL SECURITY;
    ALTER TABLE habit_settings ENABLE ROW LEVEL SECURITY;
    ALTER TABLE api_credentials ENABLE ROW LEVEL SECURITY;

## Commit (name the files; .env.example currently holds a key, so avoid `git add .`)
    git add app frontend tests *.md
    git commit -m "Step 41: task details, migrations and action layer"

Roll back: restore the previous files. The extra columns can stay; the old code ignores them.
