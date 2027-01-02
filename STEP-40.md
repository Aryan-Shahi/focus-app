# Step 40
Apply Steps 35-39 first. Extract this ZIP over the project.

    .venv\Scripts\activate
    pip install -r requirements.txt -r requirements-dev.txt
    pytest

Then double-click `start.bat`: the browser opens on the app. Closing the window stops the server.

Before committing, run `git status`: `.env`, backup files and key values must not be listed or included.

Commit: Step 40: pinned versions, Windows launcher, deployment notes
