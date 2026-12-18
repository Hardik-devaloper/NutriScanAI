# NutriScan AI — Production Deployment Guide

Beginner-friendly step-by-step guide to deploying **NutriScan AI** with:
- **Managed PostgreSQL:** Supabase
- **Backend API Host:** Render (Docker / FastAPI + Gunicorn + Uvicorn workers)
- **AI Provider:** Google Gemini API (server-side secret only)
- **Mobile App:** Flutter Android (`com.gymmane.app`) over HTTPS

> [!IMPORTANT]
> Never commit real passwords, `.env` files, `JWT_SECRET_KEY`, `GEMINI_API_KEY`, or Android release keystores (`.jks` / `key.properties`) into Git. Keep development and production credentials completely separate.

---

## Step 1: Create Your Supabase Project

1. Sign in at [supabase.com](https://supabase.com) and click **New project**.
2. Choose an organization, enter project name `nutriscan-ai-prod`, choose a strong **Database Password** (save it in a password manager — avoid unescaped `@`, `#`, `?`, `/` or URL-encode special characters in URLs), and pick the closest region (e.g. Mumbai `ap-south-1`).
3. Wait ~1–2 minutes for provisioning to finish.

> **Supabase Free Tier Notes:** Includes 500 MB database storage (2 GB disk limit). Projects pause after 7 consecutive days of zero database traffic and do not include automatic daily backups. Upgrade to Supabase Pro when onboarding real paying users.

---

## Step 2: Configure Database Access (Pooled vs. Direct/Session Connections)

Open **Project Settings → Database → Connection String** (or click **Connect** at the top of the Supabase dashboard).

| Connection Type | Port | Where to Use | Why |
|---|---|---|---|
| **Transaction Pooler** (`*.pooler.supabase.com:6543`) | `6543` | Render `DATABASE_URL` (runtime API traffic) | Multiplexes many API requests over few PostgreSQL connections via Supavisor/PgBouncer. App automatically enables `sslmode=require` and `prepare_threshold=None`. |
| **Session Pooler** (`*.pooler.supabase.com:5432`) | `5432` | `ALEMBIC_DATABASE_URL` (migrations) on IPv4 hosts like Render | Supports PostgreSQL advisory locks, DDL statements, and prepared statements over IPv4 cleanly. |
| **Direct Connection** (`db.<ref>.supabase.co:5432`) | `5432` | IPv6-capable environments or Supabase IPv4 add-on | Direct PostgreSQL socket without pooler; note Supabase's direct hostname defaults to IPv6. |

Copy **both** URIs cleanly (`postgresql://postgres.<project_ref>:<db_password>@aws-0-<region>.pooler.supabase.com:6543/postgres` and `:5432/...`).

---

## Step 3: Create Your Render Web Service

1. Push the `NutriScanAI` repository (with `render.yaml` and `backend/Dockerfile`) to GitHub/GitLab.
2. Open [dashboard.render.com](https://dashboard.render.com) → **New → Web Service** (or **New → Blueprint** using `render.yaml`).
3. Configure:
   - **Root Directory:** `backend`
   - **Runtime:** `Docker` (uses `backend/Dockerfile`, runs `gunicorn` with `UvicornWorker`, non-root `appuser`, graceful shutdown timeout `30s`)
   - **Health Check Path:** `/health/ready`
   - **Plan:** Select **Free** for initial testing or **Starter** ($7/mo+) for always-on production with zero spin-down and automated `preDeployCommand` migrations.

---

## Step 4: Add Environment Secrets Securely on Render

In **Render Dashboard → Environment**, set these variables (**do not** hardcode them in Git):

| Variable | Value / Guidance |
|---|---|
| `ENVIRONMENT` | `production` |
| `DATABASE_URL` | Supabase **Transaction Pooler** URI (port `6543`) |
| `ALEMBIC_DATABASE_URL` | Supabase **Session Pooler** URI (port `5432`) |
| `JWT_SECRET_KEY` | Strong random secret (`>= 32` chars). Generate locally with `openssl rand -hex 32` or Render **Generate Value**. |
| `GEMINI_API_KEY` | Server-side key from Google AI Studio ([aistudio.google.com](https://aistudio.google.com)). **Never** put this in Flutter. |
| `BEHIND_TRUSTED_PROXY` | `true` |
| `TRUSTED_PROXIES` | `["*"]` (safe on Render because Render terminates TLS and forwards `X-Forwarded-For` cleanly) |
| `CORS_ORIGINS` | `[]` for Android-only release, or comma-separated `https://...` domains for approved web apps (`*` is blocked in production) |
| `DB_SSL_REQUIRE` | `true` |
| `DB_DISABLE_PREPARED_STATEMENTS` | `true` |
| `WEB_CONCURRENCY` | `1` (keep `1` on single-instance deployments so in-memory rate limiting stays unified per instance) |

---

## Step 5: Deploy FastAPI

Click **Manual Deploy → Deploy latest commit** in Render.
Verify logs show:
`NutriScan API starting env=production db_scheme=postgresql db_host=... pooler=True ai_configured=True`
(No passwords, tokens, or `DATABASE_URL` secrets are ever logged.)

---

## Step 6: Run Database Migrations (Separate Deployment Step)

Never drop or reset the production database (`create_all` or `alembic downgrade base` must never run on production data).

- **Option A — Render Paid Plan (`Starter`+):** Enable `preDeployCommand: alembic upgrade head` in `render.yaml`.
- **Option B — Render Free Plan or Manual Run:** From your local terminal (or Render Shell) using the **Session Pooler (`:5432`)**:

```powershell
cd C:\Users\thota\Desktop\NutriScanAI\backend
$env:ALEMBIC_DATABASE_URL="postgresql://postgres.<project_ref>:<db_password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require"
$env:DATABASE_URL=$env:ALEMBIC_DATABASE_URL
$env:JWT_SECRET_KEY="<temporary-cli-value-not-used-by-alembic>"
.venv\Scripts\python.exe -m alembic upgrade head
```

---

## Step 7: Seed the Food Catalogs Safely

Run the idempotent catalog seeder once after initial migrations (safe to re-run — skips identical items cleanly):

```powershell
cd C:\Users\thota\Desktop\NutriScanAI\backend
$env:DATABASE_URL="postgresql://postgres.<project_ref>:<db_password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require"
.venv\Scripts\python.exe -m app.db.seeds.seed_all
```

Expected output prints counts of inserted / skipped USDA + Indian catalog foods and portions.

---

## Step 8: Test Health & Readiness Endpoints

Replace `<your-service>` with your Render HTTPS URL:

```powershell
curl https://<your-service>.onrender.com/health
curl https://<your-service>.onrender.com/health/ready
```

Both should return HTTP `200`:
- `/health` → `{"success": true, "status": "ok", "environment": "production", ...}`
- `/health/ready` → `{"success": true, "status": "ready", "database": "ok", "environment": "production"}`

---

## Step 9: Configure Flutter Production API URL & HTTPS Enforcement

- Release builds **enforce HTTPS** in both Dart (`AuthStorage.isValidServerUrl`) and Android (`android/app/src/main/res/xml/network_security_config.xml` with `cleartextTrafficPermitted="false"`).
- Development cleartext overrides (`10.0.2.2`, `127.0.0.1`, `localhost`, `10.70.9.111`) are isolated strictly in `android/app/src/debug/res/xml/network_security_config.xml` and debug mode builds.
- Build release APK with your Render HTTPS endpoint (no trailing slash):

```powershell
cd C:\Users\thota\Desktop\NutriScanAI-GymMane-Base
flutter build apk --release --dart-define=NUTRISCAN_API_URL=https://<your-service>.onrender.com
```

*(Note: Play Store / distributable signing requires configuring `android/key.properties` and a release keystore before building the final APK in Work Unit 7.)*

---

## Step 10: Verify the App Against Live Backend

1. Install the release/configured build on a test Android device (Wait until Work Unit 7 to build/publish final signed APK).
2. Confirm Guest Mode still works completely offline without errors.
3. Register a test account → verify `POST /api/v1/auth/register` returns tokens and Keystore stores them across app restarts.
4. Test AI Scanner / Recipe Generator / Coach (requires `GEMINI_API_KEY` set on Render).
5. Test offline create → go online → verify `SyncService` pushes queued changes (`Pending` badge drops to `Synced`).

---

## Appendix A: Background Sync Architecture Review (WorkManager vs. Foreground Sync)

- **Current Implementation:** `SyncService` runs reliably in the foreground on login, startup, app resume (`AppShell.didChangeAppLifecycleState`), mutation debounce, `pingServer()`, and exponential backoff timers while the app stays active. All mutations persist synchronously to disk in per-user `SyncOutbox` (`SharedPreferences` per `userId`) before UI ack.
- **WorkManager Evaluation:** `pubspec.yaml` currently does not include `workmanager`, and `android/app/src/main/AndroidManifest.xml` explicitly removes `ACCESS_NETWORK_STATE` (`tools:node="remove"`) from original GymMane. Adding terminated-app `WorkManager` background sync in a later update requires:
  1. Re-enabling `ACCESS_NETWORK_STATE` so `Constraints(networkType: NetworkType.connected)` works on Android.
  2. Running background isolate execution using `AuthStorage` user ID verification (`activeUid == queuedUid`) so background tasks abort cleanly after logout/account switch and never upload another user's outbox.
  3. Testing on a real Android device under Doze/App Standby before enabling in production.

---

## Appendix B: Local-Only Features & Cloud Completeness Audit

The following GymMane features remain **intentionally device-local** and are never silently discarded during account switching or sync (they are stored in per-user `Store` namespaces on device):

| Local Feature | Current Storage | Cloud Persistence Recommendation |
|---|---|---|
| **Training Notes & Folders** (`notes`, `noteFolders`) | Per-user `Store` JSON | Add `workout_notes` / `note_folders` Postgres tables with `client_id`, LWW timestamps & sync endpoints. |
| **Progress Photos & Exercise Media** (`shots`, `exerciseMedia`) | App internal media directory + metadata in `Store` | Store encrypted media binaries in **Supabase Storage private bucket** (`user_id` RLS prefix + short-lived signed URLs); never store large binaries in PostgreSQL. |
| **Gym Check-ins, Days Off, Moments, Awards** | Per-user `Store` JSON | Use generic `UserProgressRecord` (`record_type`) or lightweight event table synced incrementally. |
| **Supplements & Adherence** (`supplements`, `supplementsTaken`) | Per-user `Store` JSON | Add user-scoped supplement catalog & dose logs tables if cross-device tracking is required; encrypt any optional photo uploads in private bucket. |
| **Fasting Logs & Ramadan Schedule** (`fasts`, `fastStart`, `ramadan`) | Per-user `Store` JSON | Serialize via `UserProgressRecord` (`client_id`, `updated_at`) for cross-device continuity. |
| **Circuits, Gym Passes, Custom Places & Preferences** | Per-user `Store` JSON | Sync settings preferences (units, step targets, weekly split, rotation) via a `user_preferences` JSONB record with LWW versioning. |
| **Prototype Family Profiles & Points** (`familyMembers`, `demoNutriPoints`) | Scoped `NutriState` JSON | Explicitly labeled as prototype demo state; requires dedicated RBAC/consent schema before cloud multi-profile launch. |
