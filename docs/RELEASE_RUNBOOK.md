# SwapNest Release Runbook

## 1. Environment Variables (Names Only — Never Commit Values)

### Backend (Render Web Service — `swapnest-api-staging` / production)
- `APP_ENV` (`staging` or `production` — SQLite fallback is strictly forbidden in both)
- `DATABASE_URL` (Supabase PostgreSQL URI with `?sslmode=require`)
- `SECRET_KEY` (32+ byte random signing secret)
- `CORS_ORIGINS` (comma-separated explicit HTTPS web origins; never `*` in production)
- `STORAGE_BACKEND` (`supabase`)
- `SUPABASE_URL` (Supabase Project URL)
- `SUPABASE_BUCKET` (`swapnest-media`, private bucket with Public = OFF)
- `SUPABASE_SERVICE_ROLE_KEY` (server-only secret; **never** in mobile/web client)
- `STORAGE_SIGNED_URL_TTL` (`300`)
- `SEED_ON_START` (`0` in staging/production)

### Web & Mobile (Render Static Site & EAS)
- `EXPO_PUBLIC_API_URL` (HTTPS API base URL; production builds reject `localhost`/`127.0.0.1`)

Optional deferred integrations (hidden in UI until credentials are configured):
- `SMTP_HOST`, `SMS_PROVIDER_KEY`, `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET`

---

## 2. Exact Owner Actions (In Order)

### Step A — Provision Free-Tier Staging (Supabase + Render)
1. **Supabase Dashboard** (https://supabase.com/dashboard):
   - Create project `swapnest-staging` (free tier, `us-east-1`).
   - Copy **Database -> Connection string -> URI (Pooler)** and append `?sslmode=require` -> save as `DATABASE_URL`.
   - Create **Storage -> New bucket** named `swapnest-media` with **Public bucket = OFF**.
   - Copy **Project Settings -> API -> Project URL** (`SUPABASE_URL`) and **`service_role`** key (`SUPABASE_SERVICE_ROLE_KEY`).
2. **Render Dashboard** (https://dashboard.render.com/blueprints):
   - Click **New Blueprint Instance** -> connect `Srini1415/swapnest` (merge PR to `main` first, or select `feat/unified-swapnest-beta`).
   - Render reads `render.yaml` and prompts for `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `CORS_ORIGINS`, and `EXPO_PUBLIC_API_URL`.
   - Click **Apply**.
3. **Verify Staging Health:**
   ```bash
   curl -s https://swapnest-api-staging.onrender.com/health
   # Expected: {"ok": true, "db_backend": "postgresql", "db_healthy": true, "storage_backend": "supabase", ...}
   ```
4. **Migrate Existing Local SQLite Data (optional, idempotent, preserves original file):**
   ```bash
   cp backend/swapnest.db backend/swapnest.db.bak
   cd backend && .venv/bin/python scripts/migrate_sqlite_to_postgres.py \
     --source sqlite:///./swapnest.db \
     --target "$DATABASE_URL"
   ```

### Step B — Backups & Recovery Verification
```bash
cd backend
DATABASE_URL="$DATABASE_URL" bash scripts/backup.sh ./backups
# Restoring to a test PostgreSQL DB:
pg_restore --clean --if-exists --dbname="$TEST_RESTORE_DATABASE_URL" ./backups/swapnest_db_*.dump
```
*(Note: `backup.sh` creates a local `pg_dump` and media manifest CSV; configure scheduled cloud object retention or Supabase Pro PITR before public launch.)*

---

## 3. Native Builds, Testing Tracks & Store Release (Build vs Upload vs Submit vs Release)

> **Distinction:**
> 1. **Build** = compile binary (`.apk`, `.aab`, `.ipa`) on EAS.
> 2. **Upload** = send binary to App Store Connect / Google Play Console (not visible to public).
> 3. **Testing Track** = invite internal/closed testers (TestFlight / Play Internal or Closed Testing).
> 4. **Submit for Review** = send build + store metadata to Apple/Google reviewers.
> 5. **Public Release** = publish approved build to the stores (requires explicit owner approval).

### Prerequisite (Expo EAS)
```bash
cd mobile
npx eas-cli@latest login
npx eas-cli@latest init   # link to existing Expo project once
```

### iOS (Apple Developer Account — $99/yr required for device/TestFlight/App Store)
1. **Preview Build (internal device testing):**
   ```bash
   cd mobile && npx eas-cli@latest build --platform ios --profile preview
   ```
2. **Production IPA Build:**
   ```bash
   cd mobile && npx eas-cli@latest build --platform ios --profile production
   ```
3. **Upload to TestFlight:**
   ```bash
   cd mobile && npx eas-cli@latest submit --platform ios --latest
   ```
4. **TestFlight Testing:** In App Store Connect -> **TestFlight**, add internal testers, complete compliance Q&A, test on physical iPhone.
5. **App Store Submission & Release:** Fill `store/apple/LISTING.md` metadata & real iPhone screenshots -> **Submit for Review** -> manually release after approval.

### Android (Google Play Developer Account — $25 one-time required for Play tracks)
1. **Direct-Install Preview APK (no Play Console required to test on Android phone):**
   ```bash
   cd mobile && npx eas-cli@latest build --platform android --profile preview
   ```
2. **Production AAB Build (Play App Signing):**
   ```bash
   cd mobile && npx eas-cli@latest build --platform android --profile production
   ```
3. **Upload to Google Play Internal Testing:**
   - First upload must be done manually in Play Console -> **Testing -> Internal testing -> Create new release** (upload `.aab`).
   - Subsequent uploads can use `npx eas-cli@latest submit --platform android --latest`.
4. **Closed Testing (if personal Play account created after Nov 2023):**
   - Run **Closed testing** with >=12 opted-in testers for 14 continuous days before requesting **Production access**.
5. **Production Review & Release:** Complete `store/google/LISTING.md` metadata, Data Safety, Content Rating, and real Android screenshots -> **Send changes for review** -> release after approval.

---

## 4. Local Verification Commands
```bash
# Backend tests (home-exchange + community + concurrency + media + migrations)
cd backend && .venv/bin/pytest -q

# Mobile typecheck, lint, doctor & web build
cd mobile && npx tsc --noEmit && npx expo lint && npx expo-doctor && npx expo export --platform web
```
