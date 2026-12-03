import hashlib
import json
from datetime import datetime
from pathlib import Path

import pandas as pd


SUPPORTED_SUFFIXES = {".jsonl", ".ndjson", ".json", ".csv"}
BASE_COLUMNS = [
    "record_key",
    "source_file",
    "raw_record",
    "extract_error",
]


def extract_records(raw_dir, skip_record_keys=None):
    raw_dir = Path(raw_dir)
    skip_keys = set(skip_record_keys or [])
    records = []

    if raw_dir.exists():
        files = sorted(
            path
            for path in raw_dir.iterdir()
            if path.is_file()
            and not path.name.startswith(".")
            and path.suffix.lower() in SUPPORTED_SUFFIXES
        )
        for path in files:
            records.extend(_read_file(path, raw_dir))

    rows = [record for record in records if record.get("record_key") not in skip_keys]
    columns = BASE_COLUMNS + [
        "transaction_id",
        "transaction_timestamp",
        "customer_id",
        "product_id",
        "product_name",
        "category",
        "quantity",
        "unit_price",
        "payment_method",
        "store_location",
        "event_id",
    ]
    if rows:
        df = pd.DataFrame(rows)
    else:
        df = pd.DataFrame(columns=columns)
    return df, {
        "extracted_count": len(df),
        "extraction_timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def _read_file(path, raw_dir):
    suffix = path.suffix.lower()
    if suffix in {".jsonl", ".ndjson"}:
        return _read_jsonl(path, raw_dir)
    if suffix == ".json":
        return _read_json(path, raw_dir)
    if suffix == ".csv":
        return _read_csv(path, raw_dir)
    return []


def _source_name(path, raw_dir):
    try:
        return path.relative_to(raw_dir).as_posix()
    except ValueError:
        return path.name


def _make_record(obj, source_file, row_index, raw_record, extract_error=None):
    data = obj if isinstance(obj, dict) else {}
    record = dict(data)
    event_id = _clean_value(record.get("event_id"))
    if event_id:
        record_key = f"event:{event_id}"
    else:
        hash_source = raw_record if isinstance(raw_record, str) else json.dumps(
            obj, ensure_ascii=False, sort_keys=True, default=str
        )
        digest = hashlib.sha256(hash_source.encode("utf-8")).hexdigest()
        record_key = f"row:{source_file}:{row_index}:{digest}"

    record.update(
        {
            "record_key": record_key,
            "source_file": source_file,
            "raw_record": raw_record,
            "extract_error": extract_error,
        }
    )
    return record


def _clean_value(value):
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _read_jsonl(path, raw_dir):
    source_file = _source_name(path, raw_dir)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    if not text:
        return []

    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith(("\n", "\r")):
        lines = lines[:-1]

    records = []
    for index, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
            error = None
        except json.JSONDecodeError:
            obj = {}
            error = "invalid JSON"
        records.append(_make_record(obj, source_file, index, stripped, error))
    return records


def _read_json(path, raw_dir):
    source_file = _source_name(path, raw_dir)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    if not text.strip():
        return []

    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return _read_jsonl(path, raw_dir)

    if isinstance(obj, dict):
        items = [(1, obj)]
    elif isinstance(obj, list):
        items = list(enumerate(obj, start=1))
    else:
        items = [(1, obj)]

    records = []
    for index, item in items:
        raw_record = json.dumps(item, ensure_ascii=False, sort_keys=True, default=str)
        records.append(_make_record(item, source_file, index, raw_record))
    return records


def _read_csv(path, raw_dir):
    source_file = _source_name(path, raw_dir)
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    records = []
    for index, row in enumerate(df.to_dict("records"), start=2):
        record = {
            key: (value if value not in {"", None} else None)
            for key, value in row.items()
        }
        raw_record = json.dumps(record, ensure_ascii=False, sort_keys=True, default=str)
        records.append(_make_record(record, source_file, index, raw_record))
    return records
