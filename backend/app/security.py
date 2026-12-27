import os
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session

from .db import get_session
from .models import AccountStatus, Profile, UserRole

SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret-change-me-in-production-32b")
ALGORITHM = "HS256"
TOKEN_DAYS = int(os.getenv("TOKEN_DAYS", "14"))

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_token(user_id: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(days=TOKEN_DAYS)
    return jwt.encode({"sub": user_id, "exp": exp}, SECRET_KEY, algorithm=ALGORITHM)


def round_coord(value: float | None) -> float | None:
    """Round coordinates to 2 decimal places (~1.1 km) to prevent exact address leaks."""
    if value is None:
        return None
    return round(value, 2)


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
) -> Profile:
    if creds is None:
        raise HTTPException(401, "Not signed in")
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired, please sign in again")
    user = session.get(Profile, str(payload.get("sub", "")))
    if user is None:
        raise HTTPException(401, "Account not found")
    if user.account_status in (AccountStatus.suspended, AccountStatus.deleted):
        raise HTTPException(403, "Account is not active")
    return user


def require_moderator(user: Profile = Depends(current_user)) -> Profile:
    if user.role not in (UserRole.moderator, UserRole.admin):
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


auth_rate_limiter = RateLimiter(max_requests=20, window_seconds=60)


def rate_limit_auth(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    auth_rate_limiter.check(f"auth:{ip}")
