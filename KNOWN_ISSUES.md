# Known issues (from code reading)
- Habit page still redraws fully after saving (once per burst of ticks).
- The Statistics summary still loads every session (needed for all-time totals and streaks).
- Copying a folder still inserts one item at a time.
- AI: 120 s timeout plus 1 retry per call, so one request can wait several minutes.
- Deployment: set SECRET_KEY, ENCRYPTION_KEY and COOKIE_SECURE=true on the host.
- Not yet audited: AI and settings routers, ai.js, stats.js, auth router.
