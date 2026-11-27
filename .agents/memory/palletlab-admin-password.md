---
name: Admin password policy
description: PalletLab's main admin uses ADMIN_PASSWORD as a persistent failsafe credential.
---

The main admin account's password is controlled by the `ADMIN_PASSWORD` secret and does not require rotation at first login. The user wants this credential to remain available as a failsafe login.

**Why:** the user explicitly said the secret should remain the admin password as a failsafe login.

**How to apply:** keep the primary admin tied to the secret, while preserving password reset and rotation behavior for other user accounts.
