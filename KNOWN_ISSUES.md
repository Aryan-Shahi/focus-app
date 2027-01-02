# Known issues (from code reading)
- Habit page still redraws fully after saving (once per burst of ticks).
- Statistics endpoints load every timer session on each request.
- Copying a large folder queries the database once or more per item.
- AI: 120 s timeout plus 1 retry per call, so one request can wait several minutes.
- Deployment: set SECRET_KEY, ENCRYPTION_KEY and COOKIE_SECURE=true on the host.
- Not yet audited: AI and settings routers, ai.js, stats.js, auth router.
