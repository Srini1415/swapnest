import os
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session

from .db import APP_ENV, get_session
from .models import User

_DEV_DEFAULT_SECRET = "dev-only-secret-change-me-in-production-32b"
SECRET_KEY = os.getenv("SECRET_KEY", _DEV_DEFAULT_SECRET)
if APP_ENV in ("staging", "production"):
    if not SECRET_KEY or SECRET_KEY == _DEV_DEFAULT_SECRET or len(SECRET_KEY) < 32:
        raise RuntimeError(
            f"APP_ENV={APP_ENV} requires a strong SECRET_KEY (>=32 chars, not the dev default)."
        )
ALGORITHM = "HS256"
TOKEN_DAYS = int(os.getenv("TOKEN_DAYS", "14"))

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_token(user_id: int, token_version: int = 1) -> str:
    exp = datetime.now(timezone.utc) + timedelta(days=TOKEN_DAYS)
    return jwt.encode({"sub": str(user_id), "tv": token_version, "exp": exp}, SECRET_KEY, algorithm=ALGORITHM)


def round_coord(value: float | None) -> float | None:
    if value is None:
        return None
    return round(value, 2)


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
) -> User:
    if creds is None:
        raise HTTPException(401, "Not signed in")
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired, please sign in again")
    try:
        uid = int(payload["sub"])
    except (KeyError, ValueError, TypeError):
        raise HTTPException(401, "Invalid session token")
    user = session.get(User, uid)
    if user is None:
        raise HTTPException(401, "Account not found")
    if user.account_status in ("suspended", "deleted"):
        raise HTTPException(403, "Account is not active")
    if payload.get("tv", 1) != user.token_version:
        raise HTTPException(401, "Session revoked, please sign in again")
    return user


def require_moderator(user: User = Depends(current_user)) -> User:
    if user.role not in ("moderator", "admin"):
        raise HTTPException(403, "Moderator access required")
    return user


class RateLimiter:
    def __init__(self, max_requests: int = 30, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        if os.getenv("DISABLE_RATE_LIMIT", "0") == "1":
            return
        now = time.monotonic()
        bucket = self._hits[key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(429, "Too many requests, please try again shortly")
        bucket.append(now)


auth_rate_limiter = RateLimiter(max_requests=30, window_seconds=60)


def rate_limit_auth(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    auth_rate_limiter.check(f"auth:{ip}")
