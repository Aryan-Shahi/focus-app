# Known issues (from code reading)
- Habit page still redraws fully after saving (once per burst of ticks).
- The Statistics summary still loads every session (needed for all-time totals and streaks).
- Copying a folder still inserts one item at a time.
- AI: one model call can still wait 120 s, and Auto Choose can try several models.
- Deployment: set SECRET_KEY, ENCRYPTION_KEY and COOKIE_SECURE=true on the host.
- Logging out clears the browser cookie; a copied token stays valid until it expires (30 days).
- Failed-login limits reset when the server restarts.
