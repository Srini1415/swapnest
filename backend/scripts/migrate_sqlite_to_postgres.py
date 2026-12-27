#!/usr/bin/env python3
"""Copy existing data from local SQLite into target PostgreSQL and verify row counts.

Usage:
  SOURCE_SQLITE_URL=sqlite:///./swapnest.db \
  TARGET_DATABASE_URL=postgresql://... \
  python scripts/migrate_sqlite_to_postgres.py
"""

import os
import pathlib
import sys

from sqlalchemy import create_engine, inspect, text

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.db import normalize_database_url  # noqa: E402
from scripts.migrate import run_migrations  # noqa: E402

# Ordered by foreign-key dependencies
TABLES_IN_ORDER = [
    "profiles",
    "verification_signals",
    "listings",
    "listing_images",
    "offers",
    "conversations",
    "conversation_participants",
    "messages",
    "reviews",
    "reports",
    "blocks",
    "audit_events",
    "deletion_requests",
]


def migrate_data(source_url: str, target_url: str) -> dict[str, tuple[int, int]]:
    src_engine = create_engine(normalize_database_url(source_url))
    dst_engine = create_engine(normalize_database_url(target_url))

    run_migrations(dst_engine)

    src_tables = set(inspect(src_engine).get_table_names())
    counts: dict[str, tuple[int, int]] = {}

    for table in TABLES_IN_ORDER:
        if table not in src_tables:
            continue
        with src_engine.connect() as sconn:
            rows = sconn.execute(text(f"SELECT * FROM {table}")).mappings().all()
        if not rows:
            counts[table] = (0, 0)
            continue

        cols = list(rows[0].keys())
        col_list = ", ".join(cols)
        param_list = ", ".join(f":{c}" for c in cols)
        insert_sql = text(
            f"INSERT INTO {table} ({col_list}) VALUES ({param_list}) ON CONFLICT (id) DO NOTHING"
        )

        with dst_engine.begin() as dconn:
            for row in rows:
                dconn.execute(insert_sql, dict(row))
            dst_count = dconn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()

        counts[table] = (len(rows), int(dst_count))
        if int(dst_count) < len(rows):
            raise RuntimeError(
                f"Validation failed for {table}: source={len(rows)}, target={dst_count}"
            )
    return counts


if __name__ == "__main__":
    src = os.getenv("SOURCE_SQLITE_URL", "sqlite:///./swapnest.db")
    dst = os.getenv("TARGET_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not dst or dst.startswith("sqlite"):
        print("Set TARGET_DATABASE_URL to your Supabase PostgreSQL URI.", file=sys.stderr)
        sys.exit(1)
    summary = migrate_data(src, dst)
    for tbl, (s_cnt, d_cnt) in summary.items():
        print(f"{tbl}: source={s_cnt}, target={d_cnt} [OK]")
