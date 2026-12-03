import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sales_transactions (
    transaction_id TEXT PRIMARY KEY,
    transaction_timestamp TEXT NOT NULL,
    customer_id TEXT,
    product_id TEXT NOT NULL,
    product_name TEXT NOT NULL,
    category TEXT,
    quantity REAL NOT NULL,
    unit_price REAL NOT NULL,
    line_total REAL NOT NULL,
    transaction_date TEXT NOT NULL,
    transaction_hour INTEGER NOT NULL,
    payment_method TEXT,
    store_location TEXT,
    loaded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rejected_transactions (
    rejection_id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_key TEXT NOT NULL UNIQUE,
    transaction_id TEXT,
    source_file TEXT,
    raw_record TEXT,
    rejection_reason TEXT NOT NULL,
    is_duplicate INTEGER NOT NULL DEFAULT 0,
    rejected_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    extracted_count INTEGER NOT NULL DEFAULT 0,
    inserted_count INTEGER NOT NULL DEFAULT 0,
    rejected_count INTEGER NOT NULL DEFAULT 0,
    duplicate_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'running',
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS processed_records (
    record_key TEXT PRIMARY KEY,
    transaction_id TEXT,
    status TEXT NOT NULL,
    processed_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sales_timestamp ON sales_transactions(transaction_timestamp);
CREATE INDEX IF NOT EXISTS idx_sales_date ON sales_transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_sales_product ON sales_transactions(product_id);
CREATE INDEX IF NOT EXISTS idx_processed_tx ON processed_records(transaction_id);
"""

SALES_COLUMNS = [
    "transaction_id",
    "transaction_timestamp",
    "customer_id",
    "product_id",
    "product_name",
    "category",
    "quantity",
    "unit_price",
    "line_total",
    "transaction_date",
    "transaction_hour",
    "payment_method",
    "store_location",
    "loaded_at",
]


class SalesDatabase:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _initialize(self):
        conn = self._connect()
        try:
            conn.executescript(SCHEMA_SQL)
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def _now():
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    @staticmethod
    def _value(value):
        if value is None:
            return None
        try:
            if pd.isna(value):
                return None
        except (TypeError, ValueError):
            pass
        if hasattr(value, "item"):
            value = value.item()
        return value

    def start_run(self):
        conn = self._connect()
        try:
            cursor = conn.execute(
                "INSERT INTO pipeline_runs (started_at, status) VALUES (?, 'running')",
                (self._now(),),
            )
            conn.commit()
            return cursor.lastrowid
        finally:
            conn.close()

    def finish_run(self, run_id, counts=None, status="success", error_message=None):
        counts = counts or {}
        conn = self._connect()
        try:
            conn.execute(
                """
                UPDATE pipeline_runs
                SET finished_at = ?,
                    extracted_count = ?,
                    inserted_count = ?,
                    rejected_count = ?,
                    duplicate_count = ?,
                    status = ?,
                    error_message = ?
                WHERE run_id = ?
                """,
                (
                    self._now(),
                    int(counts.get("extracted_count", 0)),
                    int(counts.get("inserted_count", 0)),
                    int(counts.get("rejected_count", 0)),
                    int(counts.get("duplicate_count", 0)),
                    status,
                    error_message,
                    run_id,
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def get_latest_run(self):
        conn = self._connect()
        try:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM pipeline_runs ORDER BY run_id DESC LIMIT 1"
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def get_processed_record_keys(self):
        conn = self._connect()
        try:
            rows = conn.execute("SELECT record_key FROM processed_records").fetchall()
            return {row[0] for row in rows}
        finally:
            conn.close()

    def get_known_transaction_ids(self):
        conn = self._connect()
        try:
            sales_ids = {
                row[0]
                for row in conn.execute(
                    "SELECT transaction_id FROM sales_transactions WHERE transaction_id IS NOT NULL"
                ).fetchall()
            }
            processed_ids = {
                row[0]
                for row in conn.execute(
                    "SELECT transaction_id FROM processed_records WHERE transaction_id IS NOT NULL AND transaction_id != ''"
                ).fetchall()
            }
            return sales_ids | processed_ids
        finally:
            conn.close()

    def commit_batch(self, clean_df, rejected_df):
        clean_df = clean_df if isinstance(clean_df, pd.DataFrame) else pd.DataFrame()
        rejected_df = rejected_df if isinstance(rejected_df, pd.DataFrame) else pd.DataFrame()

        inserted_count = 0
        rejected_count = 0
        duplicate_count = 0
        processed_count = 0
        now = self._now()

        conn = self._connect()
        try:
            conn.execute("BEGIN")

            for row in clean_df.to_dict("records") if not clean_df.empty else []:
                values = [self._value(row.get(column)) for column in SALES_COLUMNS[:-1]]
                values.append(now)
                cursor = conn.execute(
                    f"""
                    INSERT OR IGNORE INTO sales_transactions
                    ({", ".join(SALES_COLUMNS)})
                    VALUES ({", ".join("?" for _ in SALES_COLUMNS)})
                    """,
                    values,
                )
                if cursor.rowcount:
                    inserted_count += 1
                    status = "inserted"
                else:
                    duplicate_count += 1
                    status = "duplicate"
                self._mark_processed(conn, row, status, now)
                processed_count += 1

            for row in rejected_df.to_dict("records") if not rejected_df.empty else []:
                is_duplicate = bool(self._value(row.get("is_duplicate")))
                if is_duplicate:
                    duplicate_count += 1
                    status = "duplicate"
                else:
                    rejected_count += 1
                    status = "rejected"

                conn.execute(
                    """
                    INSERT OR IGNORE INTO rejected_transactions
                    (record_key, transaction_id, source_file, raw_record, rejection_reason, is_duplicate, rejected_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        self._value(row.get("record_key")),
                        self._value(row.get("transaction_id")),
                        self._value(row.get("source_file")),
                        self._value(row.get("raw_record")),
                        self._value(row.get("rejection_reason")),
                        1 if is_duplicate else 0,
                        now,
                    ),
                )
                self._mark_processed(conn, row, status, now)
                processed_count += 1

            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        return {
            "inserted_count": inserted_count,
            "rejected_count": rejected_count,
            "duplicate_count": duplicate_count,
            "processed_count": processed_count,
        }

    def _mark_processed(self, conn, row, status, processed_at):
        record_key = self._value(row.get("record_key"))
        if not record_key:
            return
        conn.execute(
            """
            INSERT OR IGNORE INTO processed_records (record_key, transaction_id, status, processed_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                record_key,
                self._value(row.get("transaction_id")),
                status,
                processed_at,
            ),
        )
