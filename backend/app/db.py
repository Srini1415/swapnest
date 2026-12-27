import os
from collections.abc import Iterator

from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine


def normalize_database_url(raw_url: str) -> str:
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://") and "+psycopg" not in url:
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
RAW_DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

if APP_ENV in ("staging", "production"):
    if not RAW_DATABASE_URL or RAW_DATABASE_URL.startswith("sqlite"):
        raise RuntimeError(
            f"APP_ENV={APP_ENV} requires a PostgreSQL DATABASE_URL; SQLite fallback is forbidden."
        )

DATABASE_URL = normalize_database_url(RAW_DATABASE_URL or "sqlite:///./swapnest.db")
IS_SQLITE = DATABASE_URL.startswith("sqlite")

if IS_SQLITE:
    connect_args: dict = {"check_same_thread": False}
    engine = create_engine(DATABASE_URL, connect_args=connect_args)
else:
    connect_args = {}
    if "sslmode=" not in DATABASE_URL and os.getenv("DB_SSL_DISABLE", "0") != "1":
        connect_args["sslmode"] = "require"
    engine = create_engine(
        DATABASE_URL,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_size=int(os.getenv("DB_POOL_SIZE", "5")),
        max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "10")),
    )


def db_backend_name() -> str:
    return "sqlite" if IS_SQLITE else "postgresql"


def check_db_health() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def init_db() -> None:
    from . import models  # noqa: F401

    SQLModel.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
