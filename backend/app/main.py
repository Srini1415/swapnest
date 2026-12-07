import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .db import init_db
from .routers import auth, circles, homes, swaps, wishes


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if os.getenv("SEED_ON_START", "1") == "1":
        from .seed import seed_if_empty

        seed_if_empty()
    yield


app = FastAPI(title="SwapNest API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth.router, homes.router, swaps.router, wishes.router, circles.router):
    app.include_router(r)


@app.get("/health")
def health():
    return {"ok": True}
