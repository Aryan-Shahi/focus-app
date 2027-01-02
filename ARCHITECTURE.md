# Architecture
- `frontend/`: plain HTML and JS, served by FastAPI. `auth.js` loads first (login redirect, menu, error toasts).
- `app/main.py`: app setup. Routers in `app/routers/`.
- Data: SQLModel on Supabase Postgres. `tenancy.py` filters rows by user. `timer_sessions` is the source of truth for time.
- AI: `app/ai/` calls NVIDIA and Gemini; `auto.py` picks models and fallbacks without an extra AI call.
