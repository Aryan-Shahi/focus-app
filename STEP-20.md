# Step 20: Google Gemini

Changed: `config.py`, `ai/client.py`, `ai/models.py`, `routers/ai.py`, `ai.html`, `ai.js`, `.env.example`, tests.
No database or package changes. NVIDIA works as before.

Install
1. Unzip over the folder that contains `focus-app`.
2. Create a key in Google AI Studio (not Google Cloud) and add `GEMINI_API_KEY=...` to `.env`.
3. Restart the server.

Test
- AI page: pick a "Google Gemini" model, generate a todo preview, then a syllabus preview
- "Refresh list from Gemini" lists your models
- `pytest` (35 passed)

Limits
- Rate limits depend on your usage tier; see AI Studio for yours
- No automatic fallback yet (Step 22)
- Tested with mocks only; real calls need your key

Rollback: restore the previous files.
