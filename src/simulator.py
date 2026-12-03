import argparse
import json
import random
import re
import time
import uuid
from datetime import datetime
from pathlib import Path


PRODUCTS = [
    {"product_id": "P001", "product_name": "Wireless Mouse", "category": "Accessories", "unit_price": 499.00},
    {"product_id": "P002", "product_name": "Mechanical Keyboard", "category": "Accessories", "unit_price": 2499.00},
    {"product_id": "P003", "product_name": "USB-C Hub", "category": "Accessories", "unit_price": 1799.00},
    {"product_id": "P004", "product_name": "27-inch Monitor", "category": "Electronics", "unit_price": 15499.00},
    {"product_id": "P005", "product_name": "Noise-Cancel Headphones", "category": "Electronics", "unit_price": 5999.00},
    {"product_id": "P006", "product_name": "Smartwatch", "category": "Electronics", "unit_price": 12999.00},
    {"product_id": "P007", "product_name": "Coffee Maker", "category": "Home", "unit_price": 3299.00},
    {"product_id": "P008", "product_name": "Air Purifier", "category": "Home", "unit_price": 8499.00},
    {"product_id": "P009", "product_name": "Yoga Mat", "category": "Sports", "unit_price": 999.00},
    {"product_id": "P010", "product_name": "Steel Water Bottle", "category": "Sports", "unit_price": 599.00},
]

PAYMENT_METHODS = ["UPI", "Card", "Wallet", "Cash"]
PAYMENT_WEIGHTS = [0.50, 0.25, 0.15, 0.10]
STORE_LOCATIONS = ["Pune", "Mumbai", "Delhi", "Bengaluru", "Hyderabad"]
QUANTITY_CHOICES = [1, 2, 3, 4]
QUANTITY_WEIGHTS = [0.60, 0.25, 0.10, 0.05]


def _state_path(output_path):
    output_path = Path(output_path)
    return output_path.parent / f"{output_path.name}.state"


def _next_transaction_number(output_path):
    state_path = _state_path(output_path)
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
            return int(state.get("last_transaction_number", 0)) + 1
        except (json.JSONDecodeError, ValueError, TypeError):
            pass

    highest = 0
    raw_dir = Path(output_path).parent
    if raw_dir.exists():
        for path in raw_dir.glob("*.jsonl"):
            text = path.read_text(encoding="utf-8", errors="replace")
            for match in re.finditer(r'"transaction_id"\s*:\s*"TX(\d+)"', text):
                highest = max(highest, int(match.group(1)))
    return highest + 1


def _save_state(output_path, transaction_number):
    state_path = _state_path(output_path)
    state_path.write_text(
        json.dumps({"last_transaction_number": transaction_number}, indent=2),
        encoding="utf-8",
    )


def create_event(transaction_number):
    product = random.choice(PRODUCTS)
    quantity = random.choices(QUANTITY_CHOICES, weights=QUANTITY_WEIGHTS, k=1)[0]
    return {
        "event_id": f"EVT{uuid.uuid4().hex[:12].upper()}",
        "transaction_id": f"TX{transaction_number:06d}",
        "transaction_timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "customer_id": f"CUST{random.randint(100, 199)}",
        "product_id": product["product_id"],
        "product_name": product["product_name"],
        "category": product["category"],
        "quantity": quantity,
        "unit_price": product["unit_price"],
        "payment_method": random.choices(PAYMENT_METHODS, weights=PAYMENT_WEIGHTS, k=1)[0],
        "store_location": random.choice(STORE_LOCATIONS),
    }


def append_event(output_path, event):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(event, ensure_ascii=False) + "\n")
        file.flush()


def run(output_path, min_interval, max_interval, count=None):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    transaction_number = _next_transaction_number(output_path)
    generated = 0

    while count is None or generated < count:
        event = create_event(transaction_number)
        append_event(output_path, event)
        _save_state(output_path, transaction_number)
        transaction_number += 1
        generated += 1

        if count is not None and generated >= count:
            break
        delay = random.uniform(min_interval, max_interval)
        if delay > 0:
            time.sleep(delay)

    return generated


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic sales events.")
    parser.add_argument(
        "--output",
        default=Path(__file__).resolve().parents[1] / "data" / "raw" / "sales_events.jsonl",
    )
    parser.add_argument("--min-interval", type=float, default=5.0)
    parser.add_argument("--max-interval", type=float, default=10.0)
    parser.add_argument("--count", type=int, default=None)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)
    if args.max_interval < args.min_interval:
        args.max_interval = args.min_interval

    generated = run(args.output, args.min_interval, args.max_interval, args.count)
    print(f"Generated {generated} synthetic sales event(s) in {args.output}")


if __name__ == "__main__":
    main()
