import logging
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from .db import APP_ENV, check_db_health, db_backend_name, init_db
from .logging_config import configure_logging
from .policies import POLICIES
from .policy import FULL_REFUND_DAYS, HALF_REFUND_DAYS, HOST_CANCEL_PENALTY
from .routers import auth, circles, community, homes, media, policies, safety, swaps, wishes
from .seed import seed_if_empty
from .storage import storage_backend_name

configure_logging()
logger = logging.getLogger("swapnest.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if os.getenv("SEED_ON_START", "0") == "1" and APP_ENV == "development":
        seed_if_empty()
    logger.info(
        "swapnest_started",
        extra={"env": APP_ENV, "db_backend": db_backend_name(), "storage_backend": storage_backend_name()},
    )
    yield


app = FastAPI(title="SwapNest API", version="1.0.0", lifespan=lifespan)

origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_and_request_log(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    logger.info(
        "http_request",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
        },
    )
    return response


# Home-exchange + unified auth routers
app.include_router(auth.router)
app.include_router(homes.router)
app.include_router(wishes.router)
app.include_router(swaps.router)
app.include_router(circles.router)

# Free community marketplace, safety/moderation, private media, policies
app.include_router(community.router)
app.include_router(safety.router)
app.include_router(media.router)
app.include_router(policies.router)


@app.get("/health")
def health():
    db_ok = check_db_health()
    return {
        "ok": db_ok,
        "app": "swapnest",
        "version": "1.0.0",
        "env": APP_ENV,
        "db_backend": db_backend_name(),
        "db_healthy": db_ok,
        "storage_backend": storage_backend_name(),
    }


@app.get("/policy")
def home_exchange_policy():
    return {
        "cancellation": {
            "full_refund_days": FULL_REFUND_DAYS,
            "half_refund_days": HALF_REFUND_DAYS,
            "host_cancel_penalty": HOST_CANCEL_PENALTY,
        },
        "community": POLICIES,
    }


@app.get("/public/privacy", response_class=HTMLResponse)
def public_privacy():
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>SwapNest Privacy Policy</title></head>
<body style="font-family:system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 16px;line-height:1.6">
<h1>SwapNest Privacy Policy ({POLICIES["privacy_version"]})</h1>
<p>SwapNest collects only the information needed to run home exchanges and free local community sharing: account name, email, approximate city/ZIP/neighborhood, listings, messages, and optional user-uploaded photos (EXIF location metadata is stripped on upload).</p>
<p>Exact home addresses and email addresses are never exposed in public member profiles. Uploaded images are stored privately and served only via short-lived signed URLs.</p>
<p>You can delete your account inside Settings or at <a href="/public/account-deletion">/public/account-deletion</a>. Support: {POLICIES["support_email"]}</p>
</body></html>"""


@app.get("/public/terms", response_class=HTMLResponse)
def public_terms():
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>SwapNest Terms of Service</title></head>
<body style="font-family:system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 16px;line-height:1.6">
<h1>SwapNest Terms of Service ({POLICIES["terms_version"]})</h1>
<p>Members must be 18 or older. Home exchanges use SwapNest credits under the published cancellation policy. Free community listings (help requests/offers, giveaways, item swaps, borrowing/lending) are strictly non-commercial and never require or change home-exchange credits.</p>
<p>Prohibited: paid solicitation, vehicle sharing/rides, weapons, controlled substances, harassment, and unsupervised services for minors. Support: {POLICIES["support_email"]}</p>
</body></html>"""


@app.get("/public/support", response_class=HTMLResponse)
def public_support():
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>SwapNest Support</title></head>
<body style="font-family:system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 16px;line-height:1.6">
<h1>SwapNest Support &amp; Safety</h1>
<p>Contact: <a href="mailto:{POLICIES["support_email"]}">{POLICIES["support_email"]}</a></p>
<p>In an emergency, call 911 immediately. To report a member or listing, use the in-app Report button. To delete your account, visit <a href="/public/account-deletion">/public/account-deletion</a>.</p>
</body></html>"""
