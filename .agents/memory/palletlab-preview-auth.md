---
name: Preview authentication cookies
description: Cookie settings for PalletLab in Replit's embedded preview.
---

When secure cookies are enabled, PalletLab's session cookie uses `SameSite=None` and `Partitioned` so browser requests from Replit's embedded preview can retain the login session. Local non-secure HTTP keeps `SameSite=Lax`.

**Why:** login requests succeeded while subsequent authenticated requests were unauthorized in the embedded preview.

**How to apply:** preserve `Secure` with `SameSite=None; Partitioned` in HTTPS/embedded contexts and keep the API's `X-PalletLab` header check on state-changing requests.
