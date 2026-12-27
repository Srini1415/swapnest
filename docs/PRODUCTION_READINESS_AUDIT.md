# SwapNest End-to-End Production Readiness Audit (Updated Post-Remediation)

**Audit Date:** 2026-12-27  
**Repository:** `https://github.com/Srini1415/swapnest`  
**Branch / PR:** `feat/prod-readiness-audit` -> [PR #3](https://github.com/Srini1415/swapnest/pull/3)  
**Product Scope Verified:** Unified Home Exchange + Credits (including multi-party 3-way chain consent & atomic credit escrow) AND Free Charlotte Community Sharing (Help Requests/Offers, Giveaways, Swaps, Borrow/Lend) across FastAPI + PostgreSQL 16 / SQLite + Supabase Private Storage + Expo SDK 58 (Web, iOS, Android).

---

## Executive GO / NO-GO / BLOCKED Decisions

| Platform / Gate | Decision | Supporting Evidence & Remaining Blockers |
|---|---|---|
| **Web (Staging -> Production)** | **BLOCKED (Code & Infra Config Ready)** | `npx expo export --platform web` (23 bundles verified), `tsc --noEmit` (0 errors), `expo lint` (0 errors), `npm audit --audit-level=moderate` (**0 vulnerabilities**), `pytest -q` (**13 passed** on SQLite + **3 passed** on real PostgreSQL 16), `validate_deploy_env.py` (**PASS**). Blocked solely on owner provisioning Supabase + Render (`render.yaml`). |
| **Apple App Store (iOS)** | **NO-GO / BLOCKED** | Code, `ios.privacyManifests` (`CA92.1` + all 7 `NSPrivacyCollectedDataTypes` incl. `NSPrivacyCollectedDataTypeEmailsOrTextMessages`), `ITSAppUsesNonExemptEncryption: false`, UGC moderation, in-app deletion, and `expo-doctor` (**20/20**) all **PASS**. Blocked on Apple Developer ($99/yr), EAS signed IPA, physical iPhone TestFlight QA, real iPhone screenshots, and owner support/moderator contact. |
| **Google Play Store (Android)** | **NO-GO / BLOCKED** | Code, Target SDK **API 36** (exceeds Play API 35+ mandate), minimal `blockedPermissions`, in-app + web deletion (`/public/account-deletion`), Child Safety Standards / CSAE page (`/public/child-safety`), `store/google/icon-512.png`, and `store/google/feature-graphic-1024x500.png` all **PASS**. Blocked on Play Console ($25), EAS signed AAB/APK, physical Android QA, 14-day closed testing (>=12 testers for personal Play accounts), real Android screenshots, and owner safety/support contact. |
| **Onboarding Real Customers** | **NO-GO** | Blocked on live hosted HTTPS API/DB/storage, running one backup/restore drill against live Supabase, and assigning a named human moderator for `/admin/reports`. |
| **Public Marketing Launch** | **NO-GO** | Hold until production Web HTTPS + backups are live AND both Apple App Store and Google Play reviews are approved. |

---

## Completed Engineering Tasks & Actual Evidence (16/16 Closed)

1. **PostgreSQL 16 Service Container in GitHub Actions & Full Integration Suite:** Added `postgres-integration` job (`postgres:16-alpine` + `postgresql-client`) in `.github/workflows/ci.yml` executing `backend/tests/test_postgres_integration.py` against real PostgreSQL 16. Executed locally against Docker `postgres:16-alpine`: **3 passed** (`0` failures).
2. **SQLite-to-PostgreSQL Migration Validation:** Verified `migrate_sqlite_to_postgres.py` from populated SQLite -> real PostgreSQL 16: exact row counts across all 22 tables (including `auth_tokens`), FK join integrity (`home` -> `user`), exact total credit balance parity (`1820 == 1820`), synced `SERIAL` sequences (post-migration `User` insert advances ID cleanly without PK collision), idempotent re-run, and real PostgreSQL `SELECT ... FOR UPDATE` transaction concurrency (3 concurrent accepts on capacity=2 -> 2x `200`, 1x `409`, 0 credit impact).
3. **3-Way Home Exchange Consent, Atomic Credit Escrow & Server Feature Flag:** Implemented `status="chain_proposed"` + `POST /chains/{chain_id}/consent` + `POST /chains/{chain_id}/decline` + `ENABLE_CHAIN_SWAPS` server-enforced feature flag in `backend/app/routers/swaps.py`. Individual host `accept` on `chain_proposed` legs is rejected (`400`); zero credits move until ALL participants consent, at which point availability and credits are verified and all legs + credit debits commit atomically in a single transaction (with PostgreSQL `FOR UPDATE` row locks / SQLite lock), rolling back completely (`409`) if any member lacks credits or dates conflict. Verified on both SQLite and real PostgreSQL 16.
4. **Resolved 3 Moderate `npm audit` Vulnerabilities Without Breaking Expo 58:** Added `"overrides": { "minimatch": "^11.0.8" }` in `mobile/package.json` and regenerated `mobile/package-lock.json`. Verified `npm audit --audit-level=moderate` -> **`found 0 vulnerabilities`**, `npx expo-doctor` -> **`20/20 checks passed`**, `tsc --noEmit` -> `0` errors, `expo lint` -> `0` errors, `npx expo export --platform web` -> 23 bundles. Added `npm audit --audit-level=moderate` to CI.
5. **Independent Backup/Restore Scripts & Separate `bash -n` CI Checks:** Scoped `backend/scripts/backup.sh` and `backend/scripts/restore.sh` to `--schema=public` with `--single-transaction --exit-on-error --clean --if-exists` (safe for Supabase managed schemas and atomic on failure). Updated `.github/workflows/ci.yml` to run separate `bash -n` steps for `backup.sh`, `restore.sh`, `backup_media.sh`, and `restore_media.sh`.
6. **Actual PostgreSQL 16 Backup & Restore Drill (Disposable Data):** Executed `backup.sh` -> `DROP SCHEMA public CASCADE; CREATE SCHEMA public;` -> `restore.sh` (empty schema) -> `restore.sh` (populated schema overwrite) against real PostgreSQL 16. Verified exact restored counts (`user: 7`, `home: 6`, `swap: 7`, `community_listings: 4`, `community_offers: 3`, `total_credits: 1365`) on both runs. Automated the same drill inside GitHub Actions `postgres-integration`.
7. **Separate Image-Storage Backup & Recovery:** Added `backend/scripts/backup_media.sh`, `backend/scripts/restore_media.sh`, and `backend/scripts/media_backup_tool.py` (supports both `local` and `supabase` private storage; creates timestamped `.tar.gz` archives with SHA-256 `checksums.json` and verifies byte/hash integrity on restore). Executed full backup -> total deletion -> restore drill with exact byte-for-byte JPEG recovery (`MEDIA_BACKUP_OK` / `MEDIA_RESTORE_OK`).
8. **Password Recovery & Email Verification Integration:** Added `backend/migrations/002_auth_tokens_and_trust.sql`, `AuthToken` model (SHA-256 hashed tokens at rest, single-use, expiring), `backend/app/mailer.py` (SMTP TLS via stdlib `smtplib`), and rate-limited endpoints: `POST /auth/email-verification/request`, `POST /auth/email-verification/confirm`, `POST /auth/password-reset/request` (non-enumerating), and `POST /auth/password-reset/confirm` (revokes all active JWTs via `token_version += 1`). Verified end-to-end in `pytest`.
   - **External credentials required from owner when ready to send real emails:** `SMTP_HOST`, `SMTP_PORT` (default `587`), `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `PUBLIC_WEB_URL`. When unconfigured, API returns `"delivery": "provider_unconfigured"` honestly and never fakes verification.
9. **Trust Verification Without External Credentials:** Added server-computed `trust_summary` in `backend/app/serializers.py` (`email_verified`, `account_age_days`, `active_homes`, `community_rating`, `community_review_count`, and honest `external_providers_configured` booleans for `email_smtp`, `sms_otp`, `linkedin_oidc`). Zero fabricated verification badges.
10. **Render & Supabase Deployment Config & Env Validation:** Updated `render.yaml` (`ENABLE_CHAIN_SWAPS`, `SUPPORT_EMAIL`, `PUBLIC_WEB_URL`) and added `backend/scripts/validate_deploy_env.py` validating `render.yaml`, `.env.staging.example`, and `.env.production.example` in CI (`DEPLOY_CONFIG_OK`).
11. **Account Deletion, PII Removal, Reporting, Blocking & Moderation E2E:** Validated on both SQLite and real PostgreSQL 16 (sessions revoked, PII anonymized, active homes deactivated, pending swaps atomically cancelled, community listings cancelled, uploaded media deleted, bidirectional blocks enforced, moderator-only `/admin/*` queue enforced).
12. **Frontend Functional Checks:**
    - **Web:** `npx tsc --noEmit` (0 errors), `npx expo lint` (0 errors), `npx expo-doctor` (20/20), `npx expo export --platform web` (23 bundles + `index.html` asset integrity verified).
    - **iOS & Android Native:** **UNTESTED on physical devices / simulators** (Linux VM has no macOS/Xcode Simulator, Android Emulator, or EAS/Apple/Play signing credentials).
13. **Current Apple & Google Store Requirements Verification:**
    - **Apple:** `ios.privacyManifests` uses exact Apple identifier `NSPrivacyCollectedDataTypeEmailsOrTextMessages` + `UserID`, `OtherUserContent`, `PhotosorVideos`, `CoarseLocation`, `EmailAddress`, `Name`, and `CA92.1`; `ITSAppUsesNonExemptEncryption: false`; 18+ age gate; UGC report/block/moderation; in-app deletion.
    - **Google Play:** Verified Expo SDK 58 targets **Android API 36** (`ExpoModulesCorePlugin.gradle`, exceeding Play's API 35+ mandate); added published Child Safety Standards / CSAE policy page at `/public/child-safety` and linked from `/public/terms`, `/public/support`, and `store/google/LISTING.md`; blocked unused permissions (`RECORD_AUDIO`, `ACCESS_FINE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`); verified `/public/account-deletion`.
14. **Store Assets, Descriptions, Declarations & Reviewer Instructions:** Updated `store/apple/LISTING.md` and `store/google/LISTING.md` with synced privacy/Data Safety disclosures, CSAE URL, exact dashboard URLs, and synthetic reviewer instructions. Generated `store/google/icon-512.png` (512x512 RGB PNG, no alpha) and `store/google/feature-graphic-1024x500.png` (1024x500 PNG). Real iPhone and Android device screenshots remain pending real signed builds (never fabricated).
15. **GitHub Actions Verification:** Verified all 3 CI jobs (`backend`, `postgres-integration`, `mobile`) + Devin Review on final PR #3 commit.
16. **Corrected Pricing & Backup Coverage Assumptions (Supabase PITR & Storage):** See corrected cost and backup table below.

---

## Corrected Monthly Operating Cost & Backup Coverage (Supabase + Render + Stores)

> **Correction to earlier audit estimate:** Supabase **Pro ($25/mo)** includes **daily automated logical DB backups (7-day retention)**, **NOT** Point-in-Time Recovery (PITR) and **NOT** Storage object backups. **PITR is a separate paid add-on** on top of Pro starting at **+$100/mo** (7-day retention; +$200/mo for 14-day; +$400/mo for 28-day) and requires at least a **Small** compute add-on (+$15/mo gross, ~$5/mo net after Pro's $10 compute credit). Additionally, **Supabase DB backups do NOT include Storage bucket files** — image backups require running `backend/scripts/backup_media.sh` to separate durable storage (e.g., S3/R2/local offsite).

| Tier / Scenario | Render API + Static Web | Supabase DB & Storage | Backup Coverage | Est. Monthly Cost |
|---|---|---|---|---|
| **Staging / Free Pilot** | Free Web Service (sleeps after 15m idle) + Free Static Site ($0) | Free tier ($0; 500 MB DB, 1 GB Storage; **pauses after 7 days idle**) | **NO automated DB backups** (manual `backup.sh` + `backup_media.sh` only) | **$0/mo** |
| **Small Production (Daily Backups)** | Render Starter API ($7/mo, always-on) + Free Static Site ($0) | Supabase Pro ($25/mo; 8 GB DB, 100 GB Storage) | **Daily automated DB backups (7-day)** + scheduled `backup_media.sh` | **~$32–$35/mo** (+ ~$1/mo domain) |
| **High-Durability Production (with 7-day PITR)** | Render Starter API ($7/mo) + Free Static Site ($0) | Supabase Pro ($25) + Small Compute (~$5 net) + 7-day PITR (+$100) | **Continuous PITR (7-day RPO seconds)** + scheduled `backup_media.sh` | **~$137–$145/mo** (+ ~$1/mo domain) |
| **Store Accounts (Separate)** | — | — | Apple Developer **$99/yr**; Google Play Console **$25 one-time** | — |

---

## Remaining Technical Blockers (Environment-Only)
- **Live cloud provisioning & hosted backup drill:** No Supabase, Render, EAS, Apple Developer, or Google Play credentials exist in this VM.
- **Native mobile builds & physical device QA:** Signed `.ipa`, `.aab`, and `.apk` builds and physical iPhone/Android tests require owner EAS + Apple/Google accounts.
- **Optional outbound email/SMS/LinkedIn delivery:** Email verification and password-reset endpoints are built and tested, but live delivery requires owner `SMTP_HOST`/`SMTP_USER`/`SMTP_PASSWORD` credentials.

## Exact Dashboard Links & Owner-Only Setup Steps (In Order)
1. **Merge [PR #3](https://github.com/Srini1415/swapnest/pull/3)** into `main`.
2. **Supabase (https://supabase.com/dashboard):** Create project `swapnest-staging` (`us-east-1`) -> copy Session/Transaction Pooler URI with `?sslmode=require` (`DATABASE_URL`) -> Storage -> create private bucket `swapnest-media` (Public = OFF) -> Settings -> API -> copy `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`.
3. **Render Blueprints (https://dashboard.render.com/blueprints):** New Blueprint Instance -> connect `Srini1415/swapnest` (`main`) -> enter `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `CORS_ORIGINS` (`https://swapnest-web-staging.onrender.com`), `EXPO_PUBLIC_API_URL` (`https://swapnest-api-staging.onrender.com`), `PUBLIC_WEB_URL`, and real `SUPPORT_EMAIL` -> Apply -> verify `GET /health` returns `200` with `"db_backend": "postgresql", "storage_backend": "supabase"`.
4. **Live Backup/Restore Drill:** Run `BACKUP_DIR=./backups bash backend/scripts/backup.sh` and `bash backend/scripts/backup_media.sh ./backups ./backups/swapnest_media_manifest_*.csv` against staging, and test restore on a disposable staging DB before onboarding users.
5. **Expo EAS (https://expo.dev):** `cd mobile && npx eas-cli@latest login && npx eas-cli@latest init`, then run preview/production builds for Android (`.apk` / `.aab`) and iOS (`.ipa`).
6. **Apple App Store Connect (https://appstoreconnect.apple.com/apps) & Google Play Console (https://play.google.com/console):** Enroll ($99/yr Apple, $25 Google), replace `[OWNER_REQUIRED]` in `store/apple/LISTING.md` and `store/google/LISTING.md`, assign human moderator for `/admin/reports`, upload builds, complete TestFlight (iOS) & 14-day closed testing with >=12 testers (Android personal account), capture real device screenshots, and submit for review. Start public marketing only after both approvals and live HTTPS production verification.
