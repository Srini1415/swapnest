# SwapNest app (Expo)

Runs on iPhone, Android and web from one codebase. See the root `README.md` for full setup.

```bash
npm install
npx expo start          # press w for web, or scan the QR code with Expo Go
npx tsc --noEmit        # typecheck
npx expo lint           # lint
```

The API URL defaults to port 8000 on the same host; override with `EXPO_PUBLIC_API_URL`.
