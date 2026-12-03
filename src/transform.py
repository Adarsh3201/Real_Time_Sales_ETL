import numpy as np
import pandas as pd


REQUIRED_FIELDS = [
    "transaction_id",
    "transaction_timestamp",
    "product_id",
    "product_name",
    "quantity",
    "unit_price",
]

TEXT_FIELDS = [
    "transaction_id",
    "transaction_timestamp",
    "customer_id",
    "product_id",
    "product_name",
    "category",
    "payment_method",
    "store_location",
]

OPTIONAL_TEXT_FIELDS = [
    "customer_id",
    "category",
    "payment_method",
    "store_location",
]

METADATA_COLUMNS = [
    "record_key",
    "source_file",
    "raw_record",
    "extract_error",
]

COLUMN_ALIASES = {
    "transaction_id": ["transaction_id", "transaction id", "transactionid", "tx_id", "txid", "id"],
    "transaction_timestamp": [
        "transaction_timestamp",
        "transaction timestamp",
        "timestamp",
        "datetime",
        "date_time",
        "transaction_date_time",
        "transactiondatetime",
    ],
    "customer_id": ["customer_id", "customer id", "customerid", "customer"],
    "product_id": ["product_id", "product id", "productid", "sku", "item_id", "itemid"],
    "product_name": ["product_name", "product name", "productname", "name", "item_name", "itemname", "product"],
    "category": ["category", "product_category", "department"],
    "quantity": ["quantity", "qty", "units", "unit_count", "unitcount"],
    "unit_price": ["unit_price", "unit price", "price", "unitprice", "rate"],
    "payment_method": ["payment_method", "payment method", "payment", "payment_type", "paymenttype", "payment_mode", "paymentmode"],
    "store_location": ["store_location", "store location", "store", "location", "branch"],
    "event_id": ["event_id", "eventid", "event"],
}

CLEAN_COLUMNS = [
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
    "record_key",
    "source_file",
    "raw_record",
    "rejection_reason",
    "is_duplicate",
]

REJECTED_COLUMNS = [
    "record_key",
    "transaction_id",
    "source_file",
    "raw_record",
    "rejection_reason",
    "is_duplicate",
]


def transform_records(df, known_transaction_ids=None):
    known_ids = {str(value) for value in (known_transaction_ids or set()) if value not in {None, ""}}
    empty_clean = pd.DataFrame(columns=CLEAN_COLUMNS)
    empty_rejected = pd.DataFrame(columns=REJECTED_COLUMNS)
    stats = {
        "extracted_count": 0,
        "clean_count": 0,
        "rejected_count": 0,
        "duplicate_count": 0,
    }

    if df is None or df.empty:
        return {"clean": empty_clean, "rejected": empty_rejected, "stats": stats}

    data = _normalize_columns(df.copy())
    stats["extracted_count"] = len(data)

    for column in TEXT_FIELDS:
        data[column] = data[column].map(_clean_text)

    extract_errors = data["extract_error"].fillna("").astype(str).str.strip()
    missing = {
        field: data[field].isna() | (data[field].astype(str).str.strip() == "")
        for field in REQUIRED_FIELDS
    }

    timestamps = pd.to_datetime(
        data["transaction_timestamp"], errors="coerce", format="mixed"
    )
    invalid_timestamp = timestamps.isna() & ~missing["transaction_timestamp"]

    quantity = pd.to_numeric(data["quantity"], errors="coerce")
    invalid_quantity = (
        quantity.isna()
        | ~np.isfinite(quantity)
        | (quantity <= 0)
    ) & ~missing["quantity"]

    unit_price = pd.to_numeric(data["unit_price"], errors="coerce")
    invalid_price = (
        unit_price.isna()
        | ~np.isfinite(unit_price)
        | (unit_price < 0)
    ) & ~missing["unit_price"]

    reasons = []
    for idx in data.index:
        row_reasons = []
        extract_error = extract_errors.loc[idx]
        if extract_error:
            row_reasons.append(extract_error)
        for field in REQUIRED_FIELDS:
            if missing[field].loc[idx]:
                row_reasons.append(f"missing {field}")
        if invalid_timestamp.loc[idx]:
            row_reasons.append("invalid transaction_timestamp")
        if invalid_quantity.loc[idx]:
            row_reasons.append("quantity must be numeric and greater than zero")
        if invalid_price.loc[idx]:
            row_reasons.append("unit_price must be numeric and greater than or equal to zero")
        reasons.append("; ".join(row_reasons))

    reason_series = pd.Series(reasons, index=data.index)
    valid_mask = reason_series == ""

    clean = data.loc[valid_mask].copy()
    clean["quantity"] = quantity.loc[valid_mask]
    clean["unit_price"] = unit_price.loc[valid_mask]
    clean["line_total"] = (clean["quantity"] * clean["unit_price"]).round(2)
    clean["transaction_timestamp"] = timestamps.loc[valid_mask].dt.strftime("%Y-%m-%d %H:%M:%S")
    clean["transaction_date"] = timestamps.loc[valid_mask].dt.strftime("%Y-%m-%d")
    clean["transaction_hour"] = timestamps.loc[valid_mask].dt.hour.astype(int)

    for column in OPTIONAL_TEXT_FIELDS:
        clean[column] = clean[column].map(
            lambda value: value if value not in {"", "Unknown"} else "Unknown"
        )

    clean["rejection_reason"] = None
    clean["is_duplicate"] = False

    transaction_ids = clean["transaction_id"].astype(str).str.strip()
    duplicate_mask = transaction_ids.isin(known_ids) | transaction_ids.duplicated(keep="first")

    duplicates = clean.loc[duplicate_mask].copy()
    duplicates["is_duplicate"] = True
    duplicates["rejection_reason"] = "duplicate transaction_id"
    clean = clean.loc[~duplicate_mask].copy()
    clean["is_duplicate"] = False
    clean["rejection_reason"] = None

    invalid = data.loc[~valid_mask].copy()
    invalid["rejection_reason"] = reason_series.loc[~valid_mask]
    invalid["is_duplicate"] = False

    rejected_parts = [frame for frame in [invalid, duplicates] if not frame.empty]
    rejected = (
        pd.concat(rejected_parts, ignore_index=True)
        if rejected_parts
        else empty_rejected
    )

    clean = clean.reindex(columns=CLEAN_COLUMNS)
    rejected = rejected.reindex(columns=REJECTED_COLUMNS)

    stats.update(
        {
            "clean_count": len(clean),
            "rejected_count": len(invalid),
            "duplicate_count": len(duplicates),
        }
    )
    return {"clean": clean, "rejected": rejected, "stats": stats}


def _normalize_columns(df):
    work = df.copy()
    work.columns = [str(column).strip().lower() for column in work.columns]
    normalized = pd.DataFrame(index=work.index)

    for canonical, aliases in COLUMN_ALIASES.items():
        source = canonical if canonical in work.columns else None
        if source is None:
            for alias in aliases:
                if alias in work.columns:
                    source = alias
                    break
        normalized[canonical] = work[source] if source is not None else None

    for column in METADATA_COLUMNS:
        normalized[column] = work[column] if column in work.columns else None

    return normalized


def _clean_text(value):
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()
