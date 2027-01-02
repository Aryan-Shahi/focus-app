# Step 21: API key settings

Changed: new `credentials.py`, `routers/settings.py`, `settings.html`, `settings.js`; updated models, config,
main, AI client and router, menu, pages, requirements, tests.

Install
1. Unzip over the folder that contains `focus-app`.
2. Back up: `python -m scripts.backup`
3. `pip install -r requirements.txt` (adds `cryptography`)
4. Add `ENCRYPTION_KEY=<long random text>` to `.env`. Generate one:
   `python -c "import secrets; print(secrets.token_hex(32))"`
   Without it, a `.encryption_key` file is created. If the key is lost or changed, re-enter your API keys.
5. Restart, then in Supabase SQL Editor once: `ALTER TABLE api_credentials ENABLE ROW LEVEL SECURITY;`
6. Press Ctrl+F5 once.

Test
- Settings: save a key, only the last 4 characters show; Test saved connection; Remove
- AI page uses your saved key and preferred model
- `pytest` (38 passed)

Note: accounts without their own key use the `.env` keys, so friends share your quota.
Use HTTPS if you host it online.

Rollback: restore the previous files; the extra table can stay.
Not tested: real providers, Supabase, real browser.
