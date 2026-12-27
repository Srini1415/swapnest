# SwapNest End-to-End Production Readiness Audit

**Audit Date:** 2026-12-27  
**Repository:** `https://github.com/Srini1415/swapnest`  
**Branch:** `feat/prod-readiness-audit` (branched from `main` `c20db6e`)  
**Product Scope Verified:** Unified Home Exchange + Credits AND Free Charlotte Community Sharing (Help Requests/Offers, Giveaways, Swaps, Borrow/Lend) across FastAPI + PostgreSQL/SQLite + Supabase Storage + Expo (Web, iOS, Android).

---

## Executive Go / No-Go / Blocked Decisions

| Platform / Gate | Decision | Summary & Primary Evidence |
|---|---|---|
| **Web (Staging -> Production)** | **BLOCKED (Code Ready)** | `npx expo export --platform web` (23 bundles), `tsc --noEmit` (0 errors), `expo lint` (0 errors), `pytest -q` (11 passed) all pass. Blocked on owner provisioning Supabase + Render (`render.yaml`) and verifying live HTTPS `/health`. |
| **Apple App Store (iOS)** | **NO-GO / BLOCKED** | Code & config compliant (`expo-doctor` 20/20, `privacyManifests`, purpose strings, UGC moderation, in-app deletion, `ITSAppUsesNonExemptEncryption: false`). Blocked on Apple Developer account, signed EAS IPA build, physical iPhone TestFlight verification, real screenshots, and owner support/moderator contact. |
| **Google Play Store (Android)** | **NO-GO / BLOCKED** | Code & config compliant (AAB profile, minimal `blockedPermissions`, in-app + web deletion, UGC safety, Data Safety draft). Blocked on Google Play Console account, signed EAS AAB build, physical Android test, 14-day closed testing (>=12 testers for personal Play accounts), real screenshots + 1024x500 feature graphic, and owner contact. |
| **Onboarding Real Customers** | **NO-GO** | No live HTTPS API/DB/storage deployed yet; no offsite backup retention verified on hosted PostgreSQL; no named human moderator staffing `/admin/reports`. |
| **Public Marketing Launch** | **NO-GO** | Do not market until Web HTTPS is live & verified AND Apple/Google store reviews are approved. |

---

## 18-Area Production Readiness Audit Matrix

### 1. Apple App Store Compliance
- **Guideline & Reference:** Apple App Store Review Guidelines 1.2 (UGC), 2.1 (App Completeness), 4.8 (Login Services), 5.1.1(v) (Account Deletion), Privacy Manifest (`PrivacyInfo.xcprivacy` / `ios.privacyManifests`), Export Compliance (`ITSAppUsesNonExemptEncryption`).
- **Status:** **BLOCKED** (Code **PASS**; Store submission **BLOCKED** on Apple credentials/device test/screenshots).
- **Missing Functionality:** Signed distribution `.ipa`, physical iPhone TestFlight verification, real 6.7"/6.5" screenshots, real owner support email & reviewer demo account in `store/apple/LISTING.md`.
- **Severity / Priority:** High / P0 before App Store submission.
- **Corrective Action Taken:** Added `ios.privacyManifests` (`NSPrivacyTracking: false`, `NSPrivacyAccessedAPICategoryUserDefaults` `CA92.1`, collected data types) to `mobile/app.json`; upgraded all 9 SDK 58 packages via `npx expo install --fix`.
- **Testing Evidence:** `npx expo-doctor` -> `20/20 checks passed. No issues detected!`; `pytest -q` verified UGC filtering, reporting, blocking, moderation queue, and in-app deletion.
- **Owner Action Required:** Enroll/login Apple Developer ($99/yr), fill `[OWNER_REQUIRED]` in `store/apple/LISTING.md`, run `eas build --platform ios --profile production`, test on iPhone via TestFlight, capture screenshots.

### 2. Google Play Store Compliance
- **Guideline & Reference:** Google Play UGC Policy, Account Deletion Policy (in-app + web link), Data Safety Form, Play App Signing & AAB requirement, Target API & minimal permissions, Personal Account Closed Testing (12 testers / 14 days).
- **Status:** **BLOCKED** (Code **PASS**; Store submission **BLOCKED** on Play Console/signing/closed testing/assets).
- **Missing Functionality:** Signed `.aab` and preview `.apk`, Play App Signing enrollment, real Android device test, 14-day closed testing (>=12 testers if personal account), real screenshots + 1024x500 feature graphic, owner support contact in `store/google/LISTING.md`.
- **Severity / Priority:** High / P0 before Play Store submission.
- **Corrective Action Taken:** Added `android.blockedPermissions` (`RECORD_AUDIO`, `ACCESS_FINE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`) in `mobile/app.json` to enforce minimal Play permissions; verified `/public/account-deletion` HTML form works outside the app.
- **Testing Evidence:** `npx expo-doctor` 20/20; `pytest -q` verified `GET /public/account-deletion` (`200`) and rate-limited `POST /public/account-deletion`.
- **Owner Action Required:** Create Google Play Console account ($25), fill `[OWNER_REQUIRED]` in `store/google/LISTING.md`, run `eas build --platform android --profile preview` (APK) and `--profile production` (AAB), complete Internal & Closed testing, upload screenshots + feature graphic.

### 3. Production Web Deployment
- **Guideline & Reference:** HTTPS-only delivery, SPA routing fallback, explicit CORS allowlist, security response headers (HSTS, `X-Frame-Options`, `X-Content-Type-Options`, `Permissions-Policy`), zero frontend secrets.
- **Status:** **BLOCKED** (Build & hardening **PASS**; live Render Static Site **BLOCKED** on owner Render setup).
- **Missing Functionality:** Live Render Static Site + custom HTTPS domain (replacing placeholder `api.swapnest.app` in `mobile/eas.json`).
- **Severity / Priority:** High / P0 for web launch.
- **Corrective Action Taken:** Enforced fail-closed `CORS_ORIGINS` (forbids `*` in staging/production), added `Strict-Transport-Security` (staging/production), `Permissions-Policy`, and `X-Request-ID` in `backend/app/main.py`.
- **Testing Evidence:** `npx expo export --platform web` exported 23 bundles to `mobile/dist`; `test_production_hardening_headers_logging_and_guards` verified headers and wildcard CORS rejection in `APP_ENV=production`.
- **Owner Action Required:** Connect `main` in Render Blueprints (`render.yaml`), set `CORS_ORIGINS` and `EXPO_PUBLIC_API_URL`, and verify live HTTPS web login/upload.

### 4. Backend & Database Readiness
- **Guideline & Reference:** Centralized PostgreSQL in staging/production, zero silent SQLite fallback, idempotent versioned migrations, atomic concurrency controls, preserved home-exchange & credits lifecycle.
- **Status:** **PASS (Local/Code) / BLOCKED (Live PostgreSQL)**.
- **Missing Functionality:** Live Supabase PostgreSQL connection & integration run against a real PostgreSQL instance (no `psql`/`postgres` server or Supabase credentials available in this VM).
- **Severity / Priority:** High / P0 before onboarding users.
- **Corrective Action Taken:** Verified `APP_ENV=staging|production` raises `RuntimeError` on missing/SQLite `DATABASE_URL`; `migrate.py` translates `INTEGER PRIMARY KEY` -> `SERIAL PRIMARY KEY` on PostgreSQL; `migrate_sqlite_to_postgres.py` casts booleans and syncs integer sequences only; `/health` returns HTTP `503` when DB check fails.
- **Testing Evidence:** `pytest -q`: **11 passed** (all 6 home-exchange tests + 5 unified community/concurrency/safety/media/migration/hardening tests).
- **Owner Action Required:** Provision Supabase `swapnest-staging` PostgreSQL, set Pooler URI (`?sslmode=require`) in Render `DATABASE_URL`, verify `/health` returns `200` with `"db_backend": "postgresql"`.

### 5. Cloud Infrastructure & Storage
- **Guideline & Reference:** Private object storage (Public = OFF), short-lived signed URLs (<=3600s), EXIF/GPS metadata stripping, ownership-checked deletion, zero service-role keys in client.
- **Status:** **PASS (Local/Code) / BLOCKED (Live Supabase Storage)**.
- **Missing Functionality:** Live `swapnest-media` private bucket in Supabase; live signed-URL verification on Render.
- **Severity / Priority:** High / P0 before launch.
- **Corrective Action Taken:** Verified `render.yaml` configures `STORAGE_BACKEND=supabase`, `SUPABASE_STORAGE_BUCKET=swapnest-media`, `STORAGE_SIGNED_URL_TTL=300`; ran secret scan across repo.
- **Testing Evidence:** `test_media_exif_stripping_signed_url_and_owner_delete` passed (EXIF stripped, tampered signed URL -> `403`, unauthorized delete -> `403`); secret scan -> `SECRET_SCAN_CLEAN`.
- **Owner Action Required:** Create private `swapnest-media` bucket in Supabase and configure `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` in Render secrets.

### 6. Authentication & Authorization
- **Guideline & Reference:** OWASP ASVS V2/V4 — strong password hashing (bcrypt), server-side JWT verification, session revocation (`token_version`), auth rate limiting, fail-closed signing key, role-gated admin endpoints.
- **Status:** **PASS**.
- **Missing Functionality:** Password-reset email delivery (`SMTP_HOST` optional integration deferred until credentials exist).
- **Severity / Priority:** Critical / P0 (hardened in this audit).
- **Corrective Action Taken:** Added fail-closed `SECRET_KEY` check in `backend/app/security.py` rejecting missing, short (<32 chars), or dev-default secrets when `APP_ENV in ("staging", "production")`; rate-limited `/public/account-deletion`; enforced `require_moderator` on `/admin/*`.
- **Testing Evidence:** `test_production_hardening_headers_logging_and_guards` verified `APP_ENV=production` fails closed on weak `SECRET_KEY`; `test_blocking_reports_moderation_and_account_deletion` verified non-moderator `403` and session revocation.
- **Owner Action Required:** Ensure Render auto-generates strong `SECRET_KEY` (`generateValue: true` in `render.yaml`) and optionally configure `SMTP_HOST` if password-reset emails are needed before GA.

### 7. Security & Privacy
- **Guideline & Reference:** OWASP Top 10, GDPR/CCPA data minimization, PII isolation in public responses, redacted logs, dependency & secret hygiene.
- **Status:** **PASS (with 2 pre-existing home-exchange chain items escalated for owner decision)**.
- **Missing Functionality:** 3 moderate `npm audit` transitive dev/build vulnerabilities (`npm audit` reported 3 moderate; 0 high/critical); 2 pre-existing `bddd6c7` 3-way chain design items (multi-party traveler consent & two-phase chain escrow) escalated on PR #2 for owner decision.
- **Severity / Priority:** Medium / P1.
- **Corrective Action Taken:** Fixed `JsonFormatter` in `backend/app/logging_config.py` to emit structured fields AND redact sensitive keys (`password`, `secret`, `token`, `authorization`, `api_key`, `service_role`); verified private circles hidden from `user_public` and exact home coordinates/email never returned publicly.
- **Testing Evidence:** `test_production_hardening_headers_logging_and_guards` verified redaction; `git grep` secret scan -> `SECRET_SCAN_CLEAN`; Devin Review on PR #2 final commit `0c0f1f4` -> **0 new findings**.
- **Owner Action Required:** Decide whether to schedule multi-party 3-way chain consent / atomic chain escrow in a follow-up PR.

### 8. User-Generated Content (UGC) Moderation
- **Guideline & Reference:** Apple Guideline 1.2 & Google Play UGC Policy — Terms acceptance before posting, objectionable content filter, in-app report of content & users, blocking preventing unwanted contact, moderation queue.
- **Status:** **PASS (Code) / BLOCKED (Operational Staffing)**.
- **Missing Functionality:** Named human moderator / SLA process for reviewing `/admin/reports`.
- **Severity / Priority:** High / P0 before App Store / Play submission.
- **Corrective Action Taken:** Verified prohibited content filter (paid solicitation, vehicle sharing, weapons, controlled substances, unsupervised minor care), bidirectional `UserBlock` across profiles/community/swaps/chat/media, moderator-rejected listing accept guard, and audit events.
- **Testing Evidence:** `test_blocking_reports_moderation_and_account_deletion` and `test_content_filter_giveaway_single_recipient_and_borrow_return` passed.
- **Owner Action Required:** Assign moderation owner/email and promote an admin account in staging/production DB to monitor `/admin/reports`.

### 9. Identity & Trust Verification
- **Guideline & Reference:** Apple Guideline 4.8 (truthful login/verification), no simulated verification badges or profile scraping.
- **Status:** **PASS (Deferred Integrations Honestly Labeled)**.
- **Missing Functionality:** Optional email/phone/LinkedIn OIDC verification providers (hidden/marked `unavailable` until credentials exist).
- **Severity / Priority:** Low / P2 (optional for pilot).
- **Corrective Action Taken:** Verified `serialize_signals` returns server-owned statuses (`unavailable` when unconfigured) with zero fabricated badges.
- **Testing Evidence:** Code inspection of `backend/app/serializers.py` and `mobile/src/app/(tabs)/profile.tsx`; `pytest -q` passes.
- **Owner Action Required:** None for initial pilot; supply SMTP/SMS/LinkedIn OIDC credentials later if desired.

### 10. Account & Personal Data Deletion
- **Guideline & Reference:** Apple Guideline 5.1.1(v) (in-app deletion) & Google Play Account Deletion Policy (in-app + public web URL, identity verification, media cleanup, retention disclosure).
- **Status:** **PASS**.
- **Missing Functionality:** Live HTTPS URL for `/public/account-deletion` (available once Render API is deployed).
- **Severity / Priority:** Critical / P0.
- **Corrective Action Taken:** Verified in-app deletion (`POST /me/deletion-request`) and public web form (`GET/POST /public/account-deletion`), password verification, rate limiting, storage deletion (keeping `MediaObject` and marking `status="processing"` if storage delete fails), deactivating `Home` rows, atomically cancelling pending `Swap` rows, cancelling community listings, anonymizing PII, revoking sessions (`token_version += 1`), and disclosing audit retention.
- **Testing Evidence:** `test_blocking_reports_moderation_and_account_deletion` passed (`201`, `sessions_revoked: True`, subsequent `/me` -> `403`).
- **Owner Action Required:** Enter the live Render HTTPS URL for `/public/account-deletion` in Play Console Data Safety and App Store Connect.

### 11. Performance & Scalability
- **Guideline & Reference:** Indexed queries, pagination/limits, atomic concurrency, no N+1 unbounded queries on public feeds, Render free-tier cold-start awareness.
- **Status:** **PASS (Pilot) / NOTE (Free-Tier Cold Starts)**.
- **Missing Functionality:** Load testing against hosted PostgreSQL; Render free tier sleeps after 15 min idle (~30-60s cold start) and uses in-memory auth rate limiting (single instance).
- **Severity / Priority:** Medium / P2 for Charlotte pilot; P1 before broad public marketing.
- **Corrective Action Taken:** Verified SQL indexes in `001_initial_schema.sql` (`community_listings(city, listing_type, lifecycle_status)`, `community_offers(listing_id, status)`, `community_messages(offer_id, created_at)`), SQLite snapshot reset + PostgreSQL `SELECT ... FOR UPDATE` for atomic capacity.
- **Testing Evidence:** Concurrent 3-volunteer acceptance test passed deterministically (5/5 local runs + GitHub Actions CI).
- **Owner Action Required:** Upgrade Render API to Starter ($7/mo) + Supabase Pro ($25/mo) only when ready to onboard real customers at scale (requires your approval).

### 12. Database Backup & Recovery
- **Guideline & Reference:** Automated daily backups, point-in-time recovery (PITR) for production, separate object storage backup/manifest, tested restore procedure.
- **Status:** **UNTESTED (Hosted Restore) / PASS (Scripts Fixed)**.
- **Missing Functionality:** Hosted PostgreSQL dump/restore drill and durable offsite backup storage (e.g., S3/R2 or Supabase Pro daily backups + PITR).
- **Severity / Priority:** High / P0 before real customer onboarding.
- **Corrective Action Taken:** Fixed critical defect in `backend/scripts/backup.sh` (was querying obsolete `listing_images` table instead of `media_objects`); added `backend/scripts/restore.sh` with row-count and credit-sum verification; added `bash -n` check to CI.
- **Testing Evidence:** `bash -n backend/scripts/backup.sh backend/scripts/restore.sh` passed (exit 0). Live `pg_dump`/`pg_restore` untested until Supabase Postgres exists.
- **Owner Action Required:** Run one staging backup/restore drill against Supabase Postgres and enable automated backups before onboarding real customers.

### 13. Automated Testing & CI/CD
- **Guideline & Reference:** Automated backend + mobile + migration + doctor + web-export checks on every PR and push to `main`.
- **Status:** **PASS**.
- **Missing Functionality:** Hosted PostgreSQL service container in CI (optional enhancement once staging Postgres schema stabilizes).
- **Severity / Priority:** Medium / P1.
- **Corrective Action Taken:** Added `npx expo-doctor` to `mobile` CI job and `bash -n scripts/backup.sh scripts/restore.sh` to `backend` CI job in `.github/workflows/ci.yml`.
- **Testing Evidence:** Local: `pytest -q` (11 passed), `tsc --noEmit` (0 errors), `expo lint` (0 errors), `expo-doctor` (20/20), `expo export --platform web` (23 bundles), `bash -n` (pass). PR CI will verify on push.
- **Owner Action Required:** None.

### 14. Mobile Build & Signing Configuration
- **Guideline & Reference:** Expo SDK 58 compatibility, unique bundle ID / package (`com.srini1415.swapnest`), `eas.json` profiles (`development`, `preview` APK, `production` AAB/IPA), preserved signing keys.
- **Status:** **BLOCKED (Code/Config PASS; Cloud Signing Blocked on Credentials)**.
- **Missing Functionality:** `eas init` project ID, Apple distribution cert/provisioning profile, Android upload keystore / Play App Signing, actual signed `.ipa`/`.aab`/`.apk` artifacts.
- **Severity / Priority:** High / P0 for store release.
- **Corrective Action Taken:** Fixed all 9 SDK 58 package mismatches via `npx expo install --fix` (`expo-doctor` now 20/20); configured `ios.privacyManifests` and `android.blockedPermissions` in `mobile/app.json`.
- **Testing Evidence:** `npx expo-doctor` -> `20/20 checks passed. No issues detected!`.
- **Owner Action Required:** Run `cd mobile && npx eas-cli@latest login && npx eas-cli@latest init` and trigger preview/production builds.

### 15. App Store Screenshots & Descriptions
- **Guideline & Reference:** Truthful metadata, real device screenshots from working builds (no fabricated images), Google 1024x500 feature graphic, reviewer demo instructions.
- **Status:** **BLOCKED (Drafts Complete; Real Visual Assets Pending)**.
- **Missing Functionality:** Real iPhone (6.7"/6.5") and Android phone screenshots, Google Play 1024x500 feature graphic, confirmed support email & reviewer demo credentials.
- **Severity / Priority:** High / P0 for store submission.
- **Corrective Action Taken:** Verified `store/apple/LISTING.md` and `store/google/LISTING.md` contain accurate descriptions, privacy inventories, permission explanations, and explicit `[OWNER_REQUIRED]` placeholders (no fabricated claims).
- **Testing Evidence:** Manual audit of `store/apple/LISTING.md` and `store/google/LISTING.md`.
- **Owner Action Required:** Replace `[OWNER_REQUIRED]` placeholders and capture real screenshots from TestFlight / Android preview builds.

### 16. Privacy Policy & Terms and Conditions
- **Guideline & Reference:** Public HTTPS Privacy Policy, Terms of Service, Support, and Account Deletion pages accessible without login and linked inside the app and store listings.
- **Status:** **PASS (Endpoints Built) / BLOCKED (Live HTTPS Domain)**.
- **Missing Functionality:** Live hosted HTTPS URLs and owner-confirmed legal entity / support email (currently `support@swapnest.example` placeholder in `backend/app/policies.py`).
- **Severity / Priority:** High / P0 before store submission.
- **Corrective Action Taken:** Verified `/public/privacy`, `/public/terms`, `/public/support`, `/public/account-deletion` return valid HTML (`200`) and match in-app `Policies` screen.
- **Testing Evidence:** `pytest -q` asserted `200` on all 4 public policy/deletion endpoints.
- **Owner Action Required:** Update `support_email` in `backend/app/policies.py` to your real monitored support email and verify the live HTTPS URLs after Render deploy.

### 17. Monitoring & Exception Handling
- **Guideline & Reference:** Structured JSON logs, request correlation IDs, redacted sensitive fields, safe 500 error responses (no stack trace leaks), accurate `/health` HTTP status (`503` on DB failure).
- **Status:** **PASS (App Layer) / BLOCKED (External Alerting)**.
- **Missing Functionality:** External uptime monitor / error alerting (e.g., Sentry DSN or Render uptime alert — optional free tier, requires owner account).
- **Severity / Priority:** High / P1.
- **Corrective Action Taken:** Fixed `JsonFormatter` to serialize structured fields + redact sensitive keys; added `X-Request-ID` middleware, global `Exception` handler returning safe `500 {"detail": "Internal server error", "request_id": ...}`, and HTTP `503` on `/health` when DB is unhealthy.
- **Testing Evidence:** `test_production_hardening_headers_logging_and_guards` passed.
- **Owner Action Required:** Optionally enable Render health-check email alerts (free) or add a free Sentry DSN in staging/production.

### 18. Marketing & Public Launch Readiness
- **Guideline & Reference:** Never market an unverified or unapproved app; ensure production HTTPS, backups, moderation staffing, and approved store listings are live first.
- **Status:** **NO-GO (Blocked on Infra, Store Approvals & Moderation Ops)**.
- **Missing Functionality:** Live production URLs, approved Apple & Google store listings, physical-device QA sign-off, moderation staffing, production backup retention.
- **Severity / Priority:** Critical / P0 gate.
- **Corrective Action Taken:** Documented exact launch sequence and hard gates in this audit and `docs/RELEASE_RUNBOOK.md`.
- **Testing Evidence:** Full 18-area audit above.
- **Owner Action Required:** Complete Steps 1-5 in `docs/RELEASE_RUNBOOK.md` and wait for both store approvals before launching marketing.

---

## Answers to the 10 Production Readiness Questions

1. **Are we ready for Apple App Store submission?** **NO (BLOCKED).** Code & config are compliant (`expo-doctor` 20/20, privacy manifest, UGC safety, in-app deletion), but Apple Developer enrollment, signed EAS IPA, physical iPhone TestFlight QA, real screenshots, live HTTPS policy URLs, and owner support/moderator details are still pending.
2. **Are we ready for Google Play Store submission?** **NO (BLOCKED).** Code & config are compliant, but Google Play Console setup, signed EAS AAB, physical Android QA, 14-day closed testing (>=12 testers for personal Play accounts), real screenshots + 1024x500 feature graphic, and live HTTPS policy URLs are still pending.
3. **Are we ready for public web deployment?** **BLOCKED (Code Ready — Staging Can Launch Today).** The Expo web build and FastAPI backend pass all checks; deploying live only requires you to connect Supabase + Render (`render.yaml`, ~10 min, $0 free tier) and update `support_email`.
4. **Are we ready to onboard real customers?** **NO.** Wait until live HTTPS Supabase + Render are verified, a real PostgreSQL backup/restore drill passes, automated backups are enabled, and a human moderator is assigned to `/admin/reports`.
5. **Are we ready to start public marketing?** **NO.** Wait until production Web + API are live with backups AND both Apple App Store and Google Play approvals are granted.
6. **Are there any critical security vulnerabilities or unresolved security findings?** **No critical or high vulnerabilities remain.** Secret scan is clean, production guards fail closed on SQLite/weak `SECRET_KEY`/wildcard CORS, logs redact sensitive keys, and Devin Review on PR #2 reported 0 new findings. Two pre-existing `bddd6c7` home-exchange 3-way chain design items (multi-party consent & atomic escrow) are noted for your decision, and `npm audit` shows 3 moderate transitive dev/build advisories (0 high/critical).
7. **What exactly is pending from your side?**
   - Merge the audit PR into `main`.
   - Provision free-tier **Supabase** (`swapnest-staging` Postgres + private `swapnest-media` bucket) and **Render Blueprint** (`render.yaml`), then verify `GET /health`.
   - Replace `support@swapnest.example` (`backend/app/policies.py`) and `[OWNER_REQUIRED]` (`store/apple/LISTING.md`, `store/google/LISTING.md`) with your real support email, moderation lead, and live HTTPS domain.
   - Enroll in **Apple Developer ($99/yr)** and **Google Play ($25 one-time)**, run `eas login` / `eas init` / `eas build --profile production`.
   - Test on real iPhone (TestFlight) and Android phone (Internal + 14-day Closed Testing with >=12 testers if personal Play account), capture real screenshots + 1024x500 feature graphic, and submit for store review.
8. **What is the estimated monthly operating cost?**
   - **Controlled Staging / Charlotte Pilot (Free Tier):** **$0/mo** (Render Free API + Static Site, Supabase Free Postgres + Storage, Expo EAS Free tier). Note: Render free API sleeps after 15 min idle.
   - **Production (Always-On + Automated Backups):** **~$32–$45/mo** (Render Starter API $7/mo + Render Static Site $0 + Supabase Pro $25/mo with daily backups/PITR & private storage + optional custom domain ~$1/mo).
   - **Store Developer Accounts (separate):** Apple Developer **$99/yr**, Google Play **$25 one-time**.
9. **What external approvals are still required?**
   - **Apple App Store Review** (typically 1–3 days per review cycle after TestFlight QA).
   - **Google Play Production Access & Review** (for personal accounts created after Nov 2023: mandatory **14-day closed testing with >=12 opted-in testers**, followed by Production Access review + App Review, typically 2–7 days).
   - **Owner explicit approvals** before activating any paid tier, uploading builds, inviting external testers, or launching marketing.
10. **What is the earliest realistic launch date?** (From 2026-12-27):
    - **Web Staging Beta (controlled):** **Today / Dec 27–28, 2026** (10 min after you connect Supabase + Render).
    - **iOS TestFlight + Android Internal Testing Beta:** **Dec 29–31, 2026** (once developer accounts & EAS builds are run).
    - **Apple App Store Public Launch:** **~Jan 5–10, 2027** (assuming Apple Developer active, QA & screenshots done, 1–2 review cycles).
    - **Google Play Public Launch:** **~Jan 18–24, 2027** if using a **personal Play account** (due to Google's mandatory 14-day closed testing requirement), or **~Jan 7–12, 2027** if using a verified **organization Play account**.
