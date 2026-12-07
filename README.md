# SwapNest

Swap homes instead of paying for hotels. While you travel, your place hosts another member; you earn credits and spend them anywhere in the community.

- `backend/` — FastAPI + SQLModel API (SQLite locally, Postgres in production via `DATABASE_URL`).
- `mobile/` — Expo (React Native) app: one codebase for iPhone, Android and the web.

## Run locally

```bash
# API on http://localhost:8000 (docs at /docs). Seeds demo data on first start.
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows Git Bash: source .venv/Scripts/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000

# App
cd mobile
npm install
npx expo start          # press w for web, or scan the QR code with Expo Go on your iPhone
```

Demo login: `srini@example.com` / `password123` (also meera@, dan@, aisha@, priya@, mike@example.com).

On a phone, point the app at your computer's LAN IP: `EXPO_PUBLIC_API_URL=http://192.168.x.x:8000 npx expo start`.

## Tests

```bash
cd backend && pytest -q
cd mobile && npx tsc --noEmit && npx expo lint
```
