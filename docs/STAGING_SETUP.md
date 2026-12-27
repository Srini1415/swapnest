# SwapNest — Staging & Production Cloud Setup Guide

## Architecture
- **Backend API:** FastAPI on **Render Web Service** (free tier for staging)
- **Database:** **Supabase PostgreSQL** (SQLite remains default for local dev)
- **Images:** **Supabase Private Storage** (`swapnest-media` bucket) accessed only via server-generated time-limited signed URLs (EXIF/GPS stripped before upload)
- **Web App:** **Render Static Site** (`npx expo export --platform web` -> `mobile/dist`)
- **iOS & Android:** **Expo EAS** (`mobile/eas.json` profiles: `development`, `preview` [staging], `production`)
- **Security invariant:** Frontend clients (iOS, Android, Web) ONLY receive `EXPO_PUBLIC_API_URL`. Database URLs and `SUPABASE_SERVICE_ROLE_KEY` live exclusively on Render backend env vars.

---

## Step 1: Supabase Staging Setup (Free Tier — ~$0/mo)
1. Sign in / create free account at https://supabase.com/dashboard.
2. Click **New project** -> name `swapnest-staging`, pick region `us-east-1` (closest to Charlotte), save the database password, and click **Create new project**.
3. **Get PostgreSQL URI:** Project Settings -> **Database** -> **Connection string** -> **URI** (use the Transaction/Session Pooler URI for IPv4 compatibility with Render) and append `?sslmode=require`.
4. **Create private storage bucket:** **Storage** -> **New bucket** -> Name: `swapnest-media`, keep **Public bucket = OFF (Private)** -> Create.
5. **Get server-only keys:** Project Settings -> **API** -> copy **Project URL** (`SUPABASE_URL`) and **`service_role` secret** (`SUPABASE_SERVICE_ROLE_KEY`). Never put either key in `mobile/`.

---

## Step 2: Render Staging Deployment (Free Tier — ~$0/mo)
1. Sign in / create free account at https://dashboard.render.com and connect GitHub (`Srini1415/swapnest`).
2. Go to **Blueprints** -> **New Blueprint Instance** -> select `Srini1415/swapnest` (branch `main` after merging PR, or `feat/cloud-staging-setup` for immediate staging).
3. Render reads `render.yaml` and creates two free services:
   - **`swapnest-api-staging`** (FastAPI Web Service) — fill prompted env vars:
     - `DATABASE_URL` = Supabase Pooler PostgreSQL URI (`?sslmode=require`)
     - `SUPABASE_URL` = `https://<ref>.supabase.co`
     - `SUPABASE_SERVICE_ROLE_KEY` = Supabase `service_role` key
     - `CORS_ORIGINS` = `https://swapnest-web-staging.onrender.com` (update once web URL is assigned)
   - **`swapnest-web-staging`** (Render Static Site) — fill prompted env var:
     - `EXPO_PUBLIC_API_URL` = `https://swapnest-api-staging.onrender.com`
4. Verify staging health in a browser:
   - `https://swapnest-api-staging.onrender.com/health` -> expects `{"ok": true, "env": "staging", "db_backend": "postgresql", "db_ok": true, "storage_backend": "supabase"}`
   - `https://swapnest-web-staging.onrender.com` -> SwapNest Welcome / Login / Signup.

---

## Step 3: Migrate Existing Local SQLite Data (Optional)
If you have existing local data in `backend/swapnest.db`, copy and verify row counts into Supabase Postgres:
```bash
cd backend
SOURCE_SQLITE_URL="sqlite:///./swapnest.db" \
TARGET_DATABASE_URL="postgresql://..." \
python scripts/migrate_sqlite_to_postgres.py
```

---

## Step 4: Mobile Builds via Expo EAS (Free Tier)
```bash
cd mobile
npx eas-cli@latest login
npx eas-cli@latest build:configure
# Internal staging build pointing to swapnest-api-staging:
npx eas-cli@latest build --platform android --profile preview
```
Update `mobile/eas.json` `preview.env.EXPO_PUBLIC_API_URL` if your Render API URL differs.

---

## Step 5: Backups & Restore Procedures
- **Automated manual/cron backup:** Run `./backend/scripts/backup.sh` with `DATABASE_URL` set (creates a compressed `pg_dump` `.dump` file + `listing_images` CSV manifest).
- **Restore DB:** `pg_restore --clean --if-exists --no-owner --dbname="$DATABASE_URL" backups/swapnest_db_<timestamp>.dump`.
- **Production upgrade (only after owner approval):** Enable Supabase Pro automated daily backups + Point-in-Time Recovery (PITR) and Render paid web service (eliminates free-tier cold starts).
