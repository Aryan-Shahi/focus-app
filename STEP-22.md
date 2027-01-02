# Step 22: Auto Choose and fallback

Changed: new `app/ai/auto.py`; `ai/client.py`, `routers/ai.py`, `ai.js`, `ai.html`, tests.
No database or package changes.

Install: unzip over the folder that contains `focus-app`, restart, reload the AI page.

Behaviour
- Choose "Auto Choose" in the model list; manual models work as before (no fallback)
- Short todo lists use light models; syllabi and text over 4,000 characters use stronger ones
- At most 4 models, none started after 240 s; a provider with a bad key or no connection is skipped
- The page shows which provider/model completed it and what failed
- Nothing is saved until you confirm the preview

Test: run a todo and a syllabus with Auto Choose; save a wrong NVIDIA key and check Gemini takes over.
`pytest` (41 passed).

Limits: rules do not measure live speed or price; only todo and syllabus tasks exist so far.
Tested with mocks only.

Rollback: restore the previous files.
