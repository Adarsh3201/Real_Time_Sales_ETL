import json
import sqlite3
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import PipelineConfig
from src.pipeline import Pipeline


def make_config(tmp_path):
    return PipelineConfig(
        base_dir=tmp_path,
        raw_dir=tmp_path / "data" / "raw",
        processed_dir=tmp_path / "data" / "processed",
        database_path=tmp_path / "database" / "sales.db",
        log_dir=tmp_path / "logs",
        poll_interval=0,
    )


def raw_path(config, filename="sales_events.jsonl"):
    return config.raw_dir / filename


def write_jsonl(config, events, filename="sales_events.jsonl"):
    path = raw_path(config, filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        for event in events:
            file.write(json.dumps(event) + "\n")
    return path


def valid_event(transaction_id="TXTEST01", event_id="EVTTEST01", **overrides):
    event = {
        "event_id": event_id,
        "transaction_id": transaction_id,
        "transaction_timestamp": "2026-01-01 10:00:00",
        "customer_id": "CUST101",
        "product_id": "P001",
        "product_name": "Wireless Mouse",
        "category": "Accessories",
        "quantity": 2,
        "unit_price": 499.00,
        "payment_method": "UPI",
        "store_location": "Pune",
    }
    event.update(overrides)
    return event


def run_once(config):
    return Pipeline(config).run_once()


def query_one(config, sql, params=()):
    conn = sqlite3.connect(config.database_path)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(sql, params).fetchone()
    finally:
        conn.close()


def scalar(config, sql, params=()):
    row = query_one(config, sql, params)
    return row[0] if row else None


def test_valid_transaction_is_inserted(tmp_path):
    config = make_config(tmp_path)
    write_jsonl(config, [valid_event()])

    stats = run_once(config)

    assert stats["extracted_count"] == 1
    assert stats["inserted_count"] == 1
    assert stats["rejected_count"] == 0
    assert stats["duplicate_count"] == 0

    row = query_one(
        config,
        """
        SELECT transaction_id, product_name, quantity, unit_price, line_total,
               transaction_date, transaction_hour, payment_method, store_location
        FROM sales_transactions
        """,
    )
    assert row["transaction_id"] == "TXTEST01"
    assert row["product_name"] == "Wireless Mouse"
    assert row["quantity"] == pytest.approx(2)
    assert row["line_total"] == pytest.approx(998.00)
    assert row["transaction_date"] == "2026-01-01"
    assert row["transaction_hour"] == 10

    run = query_one(
        config,
        "SELECT status, extracted_count, inserted_count FROM pipeline_runs ORDER BY run_id DESC LIMIT 1",
    )
    assert run["status"] == "success"
    assert run["inserted_count"] == 1


def test_missing_product_name_is_rejected(tmp_path):
    config = make_config(tmp_path)
    event = valid_event(event_id="EVT2", transaction_id="TX2")
    event.pop("product_name")
    write_jsonl(config, [event])

    stats = run_once(config)

    assert stats["inserted_count"] == 0
    assert stats["rejected_count"] == 1
    assert scalar(config, "SELECT COUNT(*) FROM sales_transactions") == 0
    reason = scalar(
        config,
        "SELECT rejection_reason FROM rejected_transactions ORDER BY rejection_id DESC LIMIT 1",
    )
    assert "product_name" in reason


@pytest.mark.parametrize("quantity", [0, -1, "abc"])
def test_invalid_quantity_is_rejected(tmp_path, quantity):
    config = make_config(tmp_path)
    write_jsonl(config, [valid_event(quantity=quantity, event_id=f"EVTQ{quantity}", transaction_id="TXQ")])

    stats = run_once(config)

    assert stats["inserted_count"] == 0
    assert stats["rejected_count"] == 1
    reason = scalar(
        config,
        "SELECT rejection_reason FROM rejected_transactions ORDER BY rejection_id DESC LIMIT 1",
    )
    assert "quantity" in reason


def test_negative_unit_price_is_rejected(tmp_path):
    config = make_config(tmp_path)
    write_jsonl(config, [valid_event(unit_price=-10, event_id="EVTP", transaction_id="TXP")])

    stats = run_once(config)

    assert stats["inserted_count"] == 0
    assert stats["rejected_count"] == 1
    reason = scalar(
        config,
        "SELECT rejection_reason FROM rejected_transactions ORDER BY rejection_id DESC LIMIT 1",
    )
    assert "unit_price" in reason


def test_invalid_timestamp_is_rejected(tmp_path):
    config = make_config(tmp_path)
    write_jsonl(
        config,
        [valid_event(transaction_timestamp="not-a-date", event_id="EVTT", transaction_id="TXT")],
    )

    stats = run_once(config)

    assert stats["inserted_count"] == 0
    assert stats["rejected_count"] == 1
    reason = scalar(
        config,
        "SELECT rejection_reason FROM rejected_transactions ORDER BY rejection_id DESC LIMIT 1",
    )
    assert "transaction_timestamp" in reason


def test_duplicate_transaction_id_is_prevented(tmp_path):
    config = make_config(tmp_path)
    write_jsonl(
        config,
        [
            valid_event(transaction_id="TXDUP", event_id="EVTD1"),
            valid_event(
                transaction_id="TXDUP",
                event_id="EVTD2",
                transaction_timestamp="2026-01-01 10:05:00",
            ),
        ],
    )

    stats = run_once(config)

    assert stats["inserted_count"] == 1
    assert stats["duplicate_count"] == 1
    assert scalar(config, "SELECT COUNT(*) FROM sales_transactions") == 1
    rejected = query_one(
        config,
        "SELECT transaction_id, rejection_reason, is_duplicate FROM rejected_transactions",
    )
    assert rejected["transaction_id"] == "TXDUP"
    assert rejected["is_duplicate"] == 1
    assert rejected["rejection_reason"] == "duplicate transaction_id"


def test_empty_raw_source_completes_safely(tmp_path):
    config = make_config(tmp_path)

    stats = run_once(config)

    assert stats["extracted_count"] == 0
    assert stats["inserted_count"] == 0
    run = query_one(
        config,
        "SELECT status, extracted_count FROM pipeline_runs ORDER BY run_id DESC LIMIT 1",
    )
    assert run["status"] == "success"
    assert run["extracted_count"] == 0


def test_new_event_is_processed_on_subsequent_run(tmp_path):
    config = make_config(tmp_path)
    pipeline = Pipeline(config)
    write_jsonl(config, [valid_event(transaction_id="TXN1", event_id="EVTN1")])
    pipeline.run_once()

    write_jsonl(config, [valid_event(transaction_id="TXN2", event_id="EVTN2")])
    stats = pipeline.run_once()

    assert stats["extracted_count"] == 1
    assert stats["inserted_count"] == 1
    assert scalar(config, "SELECT COUNT(*) FROM sales_transactions") == 2


def test_restart_does_not_reprocess_records(tmp_path):
    config = make_config(tmp_path)
    write_jsonl(config, [valid_event(transaction_id="TXR1", event_id="EVTR1")])
    run_once(config)

    stats = run_once(config)

    assert stats["extracted_count"] == 0
    assert stats["inserted_count"] == 0
    assert scalar(config, "SELECT COUNT(*) FROM sales_transactions") == 1


def test_revenue_reconciliation_matches_sql_sum(tmp_path):
    config = make_config(tmp_path)
    write_jsonl(
        config,
        [
            valid_event(transaction_id="TXV1", event_id="EVTV1", quantity=2, unit_price=499.00),
            valid_event(
                transaction_id="TXV2",
                event_id="EVTV2",
                quantity=1,
                unit_price=2499.00,
                transaction_timestamp="2026-01-01 11:00:00",
            ),
        ],
    )
    run_once(config)

    total = scalar(config, "SELECT SUM(line_total) FROM sales_transactions")
    count = scalar(config, "SELECT COUNT(*) FROM sales_transactions")

    assert total == pytest.approx(998.00 + 2499.00)
    assert count == 2


def test_csv_records_are_ingested(tmp_path):
    config = make_config(tmp_path)
    config.raw_dir.mkdir(parents=True, exist_ok=True)
    csv_path = config.raw_dir / "manual_sales.csv"
    csv_path.write_text(
        "transaction_id,transaction_timestamp,customer_id,product_id,product_name,category,quantity,unit_price,payment_method,store_location\n"
        "TXCSV1,2026-01-01 12:00:00,CUST102,P002,Mechanical Keyboard,Accessories,1,2499.00,Card,Mumbai\n",
        encoding="utf-8",
    )

    stats = run_once(config)

    assert stats["inserted_count"] == 1
    assert scalar(config, "SELECT product_name FROM sales_transactions") == "Mechanical Keyboard"


def test_hidden_state_files_are_not_ingested(tmp_path):
    config = make_config(tmp_path)
    config.raw_dir.mkdir(parents=True, exist_ok=True)
    (config.raw_dir / ".simulator_state.json").write_text(
        json.dumps({"last_transaction_number": 5}), encoding="utf-8"
    )

    stats = run_once(config)

    assert stats["extracted_count"] == 0
    assert stats["inserted_count"] == 0


def test_partial_jsonl_line_is_not_processed_until_completed(tmp_path):
    config = make_config(tmp_path)
    path = raw_path(config)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(valid_event(transaction_id="TXP1", event_id="EVTP1")) + "\n"
        + '{"event_id":"EVTP2","transaction_id":"TXP2"',
        encoding="utf-8",
    )

    stats = run_once(config)
    assert stats["extracted_count"] == 1
    assert scalar(config, "SELECT COUNT(*) FROM sales_transactions") == 1

    with path.open("a", encoding="utf-8") as file:
        file.write(
            ',"transaction_timestamp":"2026-01-01 10:05:00","product_id":"P001",'
            '"product_name":"Wireless Mouse","quantity":1,"unit_price":499.00}\n'
        )

    stats = run_once(config)
    assert stats["extracted_count"] == 1
    assert stats["inserted_count"] == 1
    assert scalar(config, "SELECT COUNT(*) FROM sales_transactions") == 2
