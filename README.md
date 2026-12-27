# SwapNest

Hyperlocal, no-payment community network for sharing, exchanging, and helping neighbors (Charlotte, NC pilot).

- `backend/` — FastAPI + SQLModel API (`migrations/001_initial_schema.sql`, SQLite locally, PostgreSQL in staging/production via `DATABASE_URL`).
- `mobile/` — Expo (React Native + TypeScript) app (`com.srini1415.swapnest`) for iOS, Android, and web.
- `docs/` — Architecture audit and roadmap (`docs/ARCHITECTURE.md`).

## Run locally

```bash
# 1. Backend API on http://localhost:8000 (docs at /docs)
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows Git Bash: source .venv/Scripts/activate
pip install -r requirements-dev.txt
SEED_ON_START=1 uvicorn app.main:app --reload --port 8000

# 2. Mobile app (new terminal)
cd mobile
npm ci
npx expo start          # press w for web, or scan QR with Expo Go
```

Development-only sample login (when `SEED_ON_START=1`): `srini@example.com` / `password123` (or `maya@example.com` / `password123`).

## Tests & checks

```bash
cd backend && .venv/bin/pytest -q
cd mobile && npx tsc --noEmit && npx expo lint
```
