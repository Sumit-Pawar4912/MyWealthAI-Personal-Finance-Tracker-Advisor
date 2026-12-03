"""
Safe data migration utility: merges existing SQLite (instance/mywelthai.db)
users and transactions into PostgreSQL (DATABASE_URL) without overwriting
existing PostgreSQL users/transactions, preserving password hashes,
and resetting PostgreSQL SERIAL sequences.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from decimal import Decimal

import psycopg
from dotenv import load_dotenv


def migrate_sqlite_to_postgres(
    sqlite_path: str = "instance/mywelthai.db",
    database_url: str | None = None,
) -> dict:
    load_dotenv()
    db_url = database_url or os.getenv("DATABASE_URL", "")
    if not db_url or db_url.startswith("sqlite"):
        raise RuntimeError("DATABASE_URL must point to PostgreSQL to run this migration.")

    pg_url = db_url.replace("postgresql+psycopg://", "postgresql://").replace(
        "postgres://", "postgresql://"
    )

    if not os.path.exists(sqlite_path):
        return {"status": "skipped", "reason": f"SQLite file not found: {sqlite_path}"}

    sconn = sqlite3.connect(sqlite_path)
    sconn.row_factory = sqlite3.Row
    scur = sconn.cursor()

    sqlite_users = scur.execute(
        "SELECT id, email, password_hash, first_name, last_name, phone, is_admin, created_at, updated_at FROM users"
    ).fetchall()
    sqlite_txs = scur.execute(
        "SELECT id, user_id, type, category, description, amount, date, created_at FROM transactions"
    ).fetchall()
    sconn.close()

    users_inserted = 0
    users_skipped = 0
    tx_inserted = 0
    user_id_map: dict[int, int] = {}

    with psycopg.connect(pg_url) as pconn:
        with pconn.cursor() as pcur:
            # Map existing PG emails to their IDs
            pcur.execute("SELECT id, email FROM users")
            existing_emails = {row[1].lower(): row[0] for row in pcur.fetchall()}

            for u in sqlite_users:
                email_lower = (u["email"] or "").strip().lower()
                if not email_lower:
                    continue
                # Skip ephemeral pytest throwaway users unless needed? Preserve all real accounts!
                if email_lower in existing_emails:
                    user_id_map[u["id"]] = existing_emails[email_lower]
                    users_skipped += 1
                    continue

                created_at = u["created_at"] or datetime.utcnow().isoformat()
                updated_at = u["updated_at"] or created_at
                pcur.execute(
                    """
                    INSERT INTO users (email, password_hash, first_name, last_name, phone, is_admin, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        u["email"],
                        u["password_hash"],
                        u["first_name"] or "",
                        u["last_name"] or "",
                        u["phone"],
                        bool(u["is_admin"]),
                        created_at,
                        updated_at,
                    ),
                )
                new_id = pcur.fetchone()[0]
                user_id_map[u["id"]] = new_id
                existing_emails[email_lower] = new_id
                users_inserted += 1

            # Insert transactions if not already present (idempotent check on user_id, type, category, description, amount, date)
            for tx in sqlite_txs:
                target_uid = user_id_map.get(tx["user_id"])
                if not target_uid:
                    continue
                amt = Decimal(str(round(float(tx["amount"]), 2)))
                pcur.execute(
                    """
                    SELECT id FROM transactions
                    WHERE user_id = %s AND type = %s AND category = %s
                      AND description = %s AND amount = %s AND date = %s
                    LIMIT 1
                    """,
                    (target_uid, tx["type"], tx["category"], tx["description"], amt, tx["date"]),
                )
                if pcur.fetchone():
                    continue

                created_at = tx["created_at"] or datetime.utcnow().isoformat()
                pcur.execute(
                    """
                    INSERT INTO transactions (user_id, type, category, description, amount, date, is_recurring, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, FALSE, %s, %s)
                    """,
                    (
                        target_uid,
                        tx["type"],
                        tx["category"],
                        tx["description"],
                        amt,
                        tx["date"],
                        created_at,
                        created_at,
                    ),
                )
                tx_inserted += 1

            # Sync PostgreSQL sequences
            pcur.execute("SELECT setval(pg_get_serial_sequence('users', 'id'), COALESCE((SELECT MAX(id) FROM users), 1), true)")
            pcur.execute("SELECT setval(pg_get_serial_sequence('transactions', 'id'), COALESCE((SELECT MAX(id) FROM transactions), 1), true)")

        pconn.commit()

    return {
        "status": "success",
        "users_inserted": users_inserted,
        "users_skipped_existing": users_skipped,
        "transactions_inserted": tx_inserted,
    }


if __name__ == "__main__":
    result = migrate_sqlite_to_postgres()
    print("Migration result:", result)
