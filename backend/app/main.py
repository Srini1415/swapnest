import os
import time
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .db import check_db_health, db_backend_name, init_db
from .logging_config import configure_logging
from .routers import auth, media, policies
from .storage import storage_backend_name

logger = configure_logging()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if os.getenv("SEED_ON_START", "0") == "1":
        from .seed import seed_if_empty

        seed_if_empty()
    logger.info(
        "swapnest.startup",
        extra={
            "extra_data": {
                "env": os.getenv("APP_ENV", "development"),
                "db_backend": db_backend_name(),
                "storage_backend": storage_backend_name(),
            }
        },
    )
    yield


app = FastAPI(title="SwapNest API", version="2.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_and_security_headers(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid4())[:8]
    start = time.monotonic()
    response = await call_next(request)
    elapsed_ms = round((time.monotonic() - start) * 1000, 1)

    response.headers["X-Request-ID"] = req_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    logger.info(
        "http.request",
        extra={
            "extra_data": {
                "request_id": req_id,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "latency_ms": elapsed_ms,
            }
        },
    )
    return response


for router in (auth.router, media.router, policies.router):
    app.include_router(router)


@app.get("/health")
def health():
    db_ok = check_db_health()
    return {
        "ok": db_ok,
        "service": "swapnest-api",
        "env": os.getenv("APP_ENV", "development"),
        "pilot": "Charlotte, NC",
        "db_backend": db_backend_name(),
        "db_ok": db_ok,
        "storage_backend": storage_backend_name(),
    }
