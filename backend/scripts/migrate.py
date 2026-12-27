#!/usr/bin/env python3
"""Idempotent SQL migration runner for SQLite and PostgreSQL (Supabase)."""

import os
import pathlib
import sys

from sqlalchemy import text

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.db import engine  # noqa: E402

MIGRATIONS_DIR = pathlib.Path(__file__).resolve().parents[1] / "migrations"


def split_sql_statements(sql: str) -> list[str]:
    statements: list[str] = []
    current: list[str] = []
    for line in sql.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        current.append(line)
        if stripped.endswith(";"):
            statements.append("\n".join(current).rstrip(";").strip())
            current = []
    tail = "\n".join(current).strip()
    if tail:
        statements.append(tail)
    return [s for s in statements if s]


def run_migrations(target_engine=engine) -> list[str]:
    if isinstance(target_engine, str):
        from sqlalchemy import create_engine as _create_engine
        from app.db import normalize_database_url as _norm

        target_engine = _create_engine(_norm(target_engine))
    applied_now: list[str] = []
    with target_engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
        already_applied = {
            row[0] for row in conn.execute(text("SELECT version FROM schema_migrations")).fetchall()
        }
        for sql_file in sorted(MIGRATIONS_DIR.glob("*.sql")):
            version = sql_file.name
            if version in already_applied:
                continue
            sql = sql_file.read_text(encoding="utf-8")
            if target_engine.dialect.name == "postgresql":
                sql = sql.replace("INTEGER PRIMARY KEY", "SERIAL PRIMARY KEY")
            for stmt in split_sql_statements(sql):
                conn.execute(text(stmt))
            conn.execute(
                text("INSERT INTO schema_migrations (version) VALUES (:version)"),
                {"version": version},
            )
            applied_now.append(version)
    return applied_now


if __name__ == "__main__":
    applied = run_migrations()
    if applied:
        print(f"Applied migrations: {', '.join(applied)}")
    else:
        print(f"Schema up to date ({os.getenv('DATABASE_URL', 'sqlite:///./swapnest.db').split('@')[-1]}).")
