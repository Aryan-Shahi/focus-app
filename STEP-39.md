# Step 39
Apply Steps 35-38 first. Extract this ZIP over the project (no database change). Run `pytest`, restart the server.

Check (Ctrl+F5):
1. Log out and in; try a wrong password: one clear message.
2. Stop the server and press Log in on the open page: "Could not reach the server".
3. Settings: Save, and "Test saved connection" shows a result.
4. Delete the session cookie (browser dev tools), click any button: you return to Log in.

Commit: Step 39: login and settings fixes
