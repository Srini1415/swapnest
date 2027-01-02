"""Idempotent SQLite -> PostgreSQL data migration with row-count and credit-balance validation.

Usage:
    python scripts/migrate_sqlite_to_postgres.py \
        --source sqlite:///./swapnest.db \
        --target postgresql://user:pass@host:5432/postgres?sslmode=require
"""

import argparse
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db import normalize_database_url  # noqa: E402
from scripts.migrate import run_migrations  # noqa: E402

TABLE_ORDER = [
    "user",
    "home",
    "availability",
    "wish",
    "swap",
    "message",
    "review",
    "circle",
    "circlemember",
    "credittxn",
    "report",
    "community_listings",
    "community_offers",
    "community_messages",
    "community_reviews",
    "media_objects",
    "verification_signals",
    "user_blocks",
    "community_reports",
    "audit_events",
    "deletion_requests",
    "auth_tokens",
    "saved_items",
    "listing_likes",
    "listing_comments",
    "user_follows",
    "notification_prefs",
]


def _quote(ident: str) -> str:
    return f'"{ident}"'


def migrate_data(source_url: str, target_url: str) -> dict[str, tuple[int, int]]:
    src_engine = create_engine(normalize_database_url(source_url))
    dst_engine = create_engine(normalize_database_url(target_url))

    run_migrations(target_url)

    src_tables = set(inspect(src_engine).get_table_names())
    dst_tables = set(inspect(dst_engine).get_table_names())
    dst_inspector = inspect(dst_engine)
    is_pg = dst_engine.dialect.name == "postgresql"
    report: dict[str, tuple[int, int]] = {}

    with src_engine.connect() as src, dst_engine.begin() as dst:
        for table in TABLE_ORDER:
            if table not in src_tables or table not in dst_tables:
                continue
            qt = _quote(table)
            dst_cols = dst_inspector.get_columns(table)
            bool_cols = {c["name"] for c in dst_cols if "BOOL" in str(c["type"]).upper()}
            int_id_col = any(c["name"] == "id" and "INT" in str(c["type"]).upper() for c in dst_cols)
            rows = src.execute(text(f"SELECT * FROM {qt}")).mappings().all()
            if rows:
                cols = list(rows[0].keys())
                col_list = ", ".join(_quote(c) for c in cols)
                val_list = ", ".join(f":{c}" for c in cols)
                payload = []
                for r in rows:
                    item = dict(r)
                    for bc in bool_cols:
                        if bc in item and item[bc] is not None:
                            item[bc] = bool(item[bc])
                    payload.append(item)
                dst.execute(
                    text(f"INSERT INTO {qt} ({col_list}) VALUES ({val_list}) ON CONFLICT DO NOTHING"),
                    payload,
                )
                if is_pg and int_id_col:
                    dst.execute(
                        text(
                            f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                            f"COALESCE((SELECT MAX(id) FROM {qt}), 1), true)"
                        )
                    )
            src_count = int(src.execute(text(f"SELECT COUNT(*) FROM {qt}")).scalar() or 0)
            dst_count = int(dst.execute(text(f"SELECT COUNT(*) FROM {qt}")).scalar() or 0)
            report[table] = (src_count, dst_count)
            if dst_count < src_count:
                raise RuntimeError(f"Row count mismatch on {table}: source={src_count}, target={dst_count}")

        # Verify credit balance sum parity across users
        if "user" in src_tables and "user" in dst_tables:
            src_credits = int(src.execute(text('SELECT COALESCE(SUM(credits), 0) FROM "user"')).scalar() or 0)
            dst_credits = int(dst.execute(text('SELECT COALESCE(SUM(credits), 0) FROM "user"')).scalar() or 0)
            if dst_credits < src_credits:
                raise RuntimeError(f"Credit balance mismatch: source={src_credits}, target={dst_credits}")

    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--target", required=True)
    args = parser.parse_args()
    summary = migrate_data(args.source, args.target)
    print("Migration validation summary (table: source -> target):")
    for table, (s_cnt, d_cnt) in summary.items():
        print(f"  {table}: {s_cnt} -> {d_cnt}")
