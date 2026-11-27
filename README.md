# PalletLab

Pallet pattern, robot and palletiser recipe tool by Fibre King. Many people can use it at once from a browser.
Projects, saved cases / pallets / pads / grippers / machine configs, and every generated machine file are
stored in PostgreSQL.

## How it is built

| Part | Where | What it does |
|---|---|---|
| Engine | `backend/app/engine/` | All the calculations in Python: layer layouts, pick grouping and order, stacking, gravity check, cycle time, robot and machine timelines, checks, and every robot / PLC file (ABB, KUKA, FANUC, UR, Siemens, CSV, JSON, mechanical S7 / CSV / JSON). |
| API | `backend/app/` (FastAPI) | Logins and roles, projects with every saved version kept, shared library, stored machine files, and the engine endpoints. |
| Browser | `frontend/` (plain HTML/JS, no build step) | Draws the 2D editor, 3D view and simulations and sends each edit to the server. It does no calculations of its own. |
| Database | PostgreSQL via `DATABASE_URL` | Tables are created and upgraded by the app itself (Alembic migrations in `backend/migrations`). Don't create tables by hand. |

Machine files are always made from a **saved** project version. The file, its SHA-256 checksum, who made it
and the number of blocking problems at the time are stored, so any file loaded into a machine can be traced back.

`legacy/PalletLab.html` is the original single-file app. The parity tests run it in Node and check that the
Python engine gives the same answers and the same machine files.

## Settings (environment variables / Replit Secrets)

| Name | Needed | Purpose |
|---|---|---|
| `DATABASE_URL` | yes | PostgreSQL connection. Replit sets it when you add a database. Without it the app falls back to a local SQLite file (dev only). |
| `SESSION_SECRET` | yes | Long random string that signs login cookies. |
| `ADMIN_PASSWORD` | yes | The admin account's password. It can't be changed in the app. To change it, change the secret and restart, which also logs the admin out everywhere. |
| `ADMIN_EMAIL` | no | Admin account, default `controls@fibreking.com`. |
| `COOKIE_SECURE` | no | `1` sends the login cookie over HTTPS only. Default is on under Replit and off elsewhere. Set it to `1` in production if the server uses HTTPS. |
| `SESSION_HOURS` | no | How long a login lasts, default 12. |

## Run in Replit

1. Import this repository, add a PostgreSQL database and the secrets above.
2. Press **Run**. The app starts on port 8000 and creates its tables.
3. Log in as the admin with the `ADMIN_PASSWORD` value, then add users under your name (top right) → **Manage users**.

To get the latest changes, use **Pull** in Replit's Git pane, then restart.

## Run anywhere else

```bash
pip install -r requirements.txt
cd backend
DATABASE_URL=postgresql://user:pass@host/db SESSION_SECRET=... ADMIN_PASSWORD=... \
  python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

For the production server, run it as a service (for example systemd) behind your existing reverse proxy or VPN.

## Tests

```bash
cd backend
python -m pytest
```

Set `TEST_DATABASE_URL` to test against PostgreSQL. Otherwise a temporary SQLite file is used.
The parity tests need Node.js and are skipped without it.

## Roles

- **admin**: everything, plus managing users
- **engineer**: edit and save projects, the library and machine files
- **viewer**: look only
