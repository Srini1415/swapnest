# SwapNest — Architecture & Repo Audit (Task 1 Foundation)

## 1. Repo audit & pivot decision
- Previous `main` (`bddd6c7`) implemented a home-exchange app (FastAPI + SQLModel + Expo SDK 58, bundle ID `com.srini1415.swapnest`).
- Owner selected pivoting `Srini1415/swapnest` to the hyperlocal no-payment community spec (Charlotte pilot) while keeping the existing **FastAPI + SQLModel** backend and **Expo SDK 58** mobile stack so everything runs and tests locally with zero external paid accounts.

## 2. Implemented in Task 1 (Foundation)
- **Domain schema (`backend/app/models.py`, `backend/migrations/001_initial_schema.sql`):**
  All 13 tables with UUID PKs, UTC timestamps, enums/check constraints, foreign keys, and query indexes: `profiles`, `verification_signals`, `listings`, `listing_images`, `offers`, `conversations`, `conversation_participants`, `messages`, `reviews`, `reports`, `blocks`, `audit_events`, `deletion_requests`.
- **Auth, profile & privacy (`backend/app/routers/auth.py`, `backend/app/security.py`):**
  - Email/password signup requiring 18+ adult confirmation and Terms/Community Rules consent.
  - Strict Pydantic schemas (`extra="forbid"`) prevent forging `role`, `account_status`, or `verification_signals` via `PATCH /me`.
  - Server-side coordinate rounding (`round_coord`, 2 decimals / ~1.1 km) prevents exact address leaks.
  - Public profiles (`/profiles/{id}`) strip private fields and enforce bidirectional `blocks`.
  - Server-owned verification signals report `unavailable` for unconfigured providers (never fake badges).
  - Account deletion request workflow (`/me/deletion-requests`, `/public/account-deletion`) with `audit_events`.
  - Role guard (`require_moderator`) and basic auth rate limiting + security headers.
- **Mobile app shell (`mobile/`):**
  - Preserves `com.srini1415.swapnest`, Plus Jakarta Sans theme, and shared UI kit.
  - Auth flow (Welcome, Login, Signup with Charlotte defaults, 18+ check, Terms consent).
  - 5-tab bottom nav: **Explore · My Activity · Post · Messages · Profile**.
  - Live Profile edit, independent Verification Signals display, Account Deletion request, Policies/Support screen, and Public Member Profile screen.
- **CI (`.github/workflows/ci.yml`):** Backend `pytest` + SQL migration check, Mobile `tsc --noEmit` + `expo lint`.

## 3. Remaining roadmap (Tasks 2–4)
- **Task 2 (Marketplace & free-help workflow):** Create/edit/search/filter listings (`help_request`, `help_offer`, `giveaway`, `swap`, `borrow`, `lend`), atomic offer acceptance with capacity/single-counterpart enforcement, mutual completion, concurrency tests, and dev-only Charlotte sample listings.
- **Task 3 (Trust, chat & moderation):** Participant-only messaging bound to listings/offers, email/phone OTP & optional LinkedIn OIDC (when credentials configured), completion-gated reviews, report/block endpoints, lightweight admin moderation UI.
- **Task 4 (Release candidate):** Staging Postgres deployment, EAS preview/production build config, device UAT, store metadata & privacy/data-safety mapping.
