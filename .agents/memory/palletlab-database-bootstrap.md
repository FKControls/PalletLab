---
name: Database bootstrap ownership
description: PalletLab's app/engine owns database table creation.
---

PalletLab's app/engine is responsible for creating its own database tables. Keep the initial PostgreSQL database empty.

**Why:** the user explicitly requested a bare PostgreSQL database because the app creates its own tables.

Claude will author the code, and it will run in this Replit project.

**How to apply:** do not precreate tables or add schema/bootstrap code during project setup; Claude's code should read `process.env.DATABASE_URL` at runtime, which Replit provides here. Never transfer the connection string through chat or commit it.
