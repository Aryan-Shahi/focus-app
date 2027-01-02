# Design status

Done (Step 24): audit, tokens, shared controls, app shell, mobile navigation, emoji/symbol removal.
Done (Step 25): task row actions behind "More".
Done (Step 26): timer bar and timer settings.
Done (Step 27): task row layout.
Done (Step 28): habit checklist actions behind "More".
Done (Step 29): monthly grid cells, tick marks, Saturday shading.
Done (Step 30): habit dashboard and charts.
Done (Step 31): Statistics page.
Done (Step 32): AI page; model extras folded under "Model options".
Done (Step 33): Settings and Login.
Done (Step 34): final review. Browser test of main actions, 390px and 768px overflow checks, field labels.
Remaining: none. Not checked: screen readers, real phones, full WCAG audit, downloaded web font rendering.

Known visual problems
- Task and habit rows show too many buttons, especially on mobile
- Habits page is long; checklist and grid compete
- Too many summary figures on Statistics and the habit dashboard; tiny mobile chart labels

Testing: screenshots at 1366px and 390px in headless Chromium (fallback font; no tablet pass yet).
Regression: pytest. Backend untouched.
