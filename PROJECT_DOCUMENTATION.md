# Real-Time Sales ETL Pipeline and Analytics Dashboard

## Project documentation

### 1. Project title

Design and Implementation of a Simulated Real-Time Sales Data ETL Pipeline and Analytics Dashboard Using Python, Pandas, SQLite and Streamlit.

### 2. Overview

This project simulates a small business sales system. A Python simulator continuously creates synthetic sales transactions. An ETL pipeline reads new transactions, validates and transforms them, stores clean records in SQLite, keeps rejected records separately, and a Streamlit dashboard displays live sales metrics and charts.

The project is intentionally beginner-friendly. It demonstrates Extract, Transform and Load (ETL), data quality checks, SQL analysis, automation and dashboard reporting without requiring a payment gateway, cloud infrastructure or a streaming platform such as Kafka.

All data is synthetic. No real customer personal information or payment details are collected or stored.

### 3. Problem statement

Small businesses may receive sales transactions throughout the day, but raw transaction files can contain missing values, duplicate records, invalid quantities or inconsistent formats. Manually cleaning and combining this information delays reporting and can produce inaccurate totals.

The proposed system automates the process: it collects new sales events, checks data quality, stores clean records and presents updated business information in a dashboard.

### 4. Aim and objectives

**Aim:** To build and demonstrate an automated, simulated near-real-time ETL pipeline for sales data.

Objectives:

- Generate sample sales transactions automatically at configurable intervals.
- Extract newly generated transactions from a raw JSONL/CSV/JSON event source.
- Clean and validate records using Python and Pandas.
- Calculate derived fields such as `line_total`, `transaction_date` and `transaction_hour`.
- Load valid records into SQLite while preventing duplicate inserts.
- Keep invalid and duplicate records separately with rejection reasons.
- Use SQL queries to calculate revenue, transaction counts, product performance and sales trends.
- Build a Streamlit dashboard that refreshes periodically and displays updated metrics.
- Test the pipeline with valid, missing, invalid and duplicate records.
- Document the design, implementation, results, limitations and future enhancements.

### 5. Scope and boundaries

Included:

- Synthetic sales transaction generation.
- Automated polling and ETL execution.
- JSONL/CSV/JSON ingestion and Pandas transformation.
- SQLite database and SQL analysis.
- Streamlit dashboard with periodic refresh.
- Logging, validation and duplicate prevention.

Not included:

- Real customer or payment data.
- Distributed streaming infrastructure such as Kafka.
- Cloud-scale data warehouse.
- Multi-user production transaction processing.
- Payment gateway integration.
- Guaranteed sub-second event processing.

Terminology: this is a simulated near-real-time pipeline. The simulator produces events and the ETL process checks for new events at short intervals. It is not a production live feed from a real retailer.

### 6. Technology stack

| Technology | Role | Reason for selection |
|---|---|---|
| Python 3.14 | Main programming language | Readable, widely used and beginner-friendly |
| Pandas | Data cleaning and transformation | Convenient tabular data operations |
| SQLite | Relational database | No separate database server required |
| SQL | Query and aggregate stored transactions | Demonstrates database skills |
| Streamlit | Interactive dashboard | Build a web-style dashboard with Python |
| Plotly | Charts and visualizations | Interactive charts |
| pytest | Automated tests | Verifies ETL rules and edge cases |
| Git/GitHub | Version control | Track changes and share the project |

### 7. System architecture

The application is divided into five logical layers:

| Layer | Component | Responsibility | Output |
|---|---|---|---|
| 1. Source | Transaction simulator | Creates synthetic sale events at configurable intervals | Raw event records |
| 2. Extract | Extractor | Reads records not yet processed | New batch of raw records |
| 3. Transform | Pandas transformation | Validates, standardizes, calculates and separates bad records | Clean and rejected records |
| 4. Load | SQLite loader | Inserts valid records using a unique transaction ID | Updated database tables |
| 5. Analytics | SQL + Streamlit | Queries stored data and displays metrics and charts | Dashboard and reports |

Data flow:

```text
simulator.py
    -> creates synthetic sale events
    -> appends JSON lines to data/raw/sales_events.jsonl

pipeline.py
    -> extract.py reads unprocessed records
    -> transform.py validates and calculates fields
    -> load.py inserts clean rows and rejected rows into SQLite

dashboard.py
    -> reads database/sales.db using SQL
    -> displays KPIs, charts, latest transactions and pipeline health
    -> auto-refreshes every 10 seconds
```

### 8. Project structure

```text
Real_Time_Sales_ETL/
├── data/
│   ├── raw/                     # generated raw sales events
│   └── processed/               # optional cleaned batch exports
├── database/
│   └── sales.db                 # SQLite database created at runtime
├── logs/
│   └── pipeline.log             # pipeline execution logs
├── screenshots/                 # evidence for report
├── sql/
│   └── analysis_queries.sql     # reporting queries
├── src/
│   ├── simulator.py             # generates synthetic sales events
│   ├── extract.py               # reads new raw records
│   ├── transform.py             # validation and cleaning
│   ├── load.py                  # inserts records into SQLite
│   ├── pipeline.py              # coordinates ETL and scheduling
│   └── dashboard.py             # Streamlit dashboard
├── tests/
│   └── test_pipeline.py         # automated ETL tests
├── requirements.txt
├── README.md
├── PROJECT_DETAILS.md           # simple runbook
└── PROJECT_DOCUMENTATION.md     # this file
```

### 9. Raw transaction fields

The simulator generates the following fields:

| Field | Example | Description |
|---|---|---|
| `event_id` | `EVT2715E68D8DE6` | Unique event identifier |
| `transaction_id` | `TX000001` | Unique identifier for each sale |
| `transaction_timestamp` | `2026-12-03 21:00:41` | Date and time the event was generated |
| `customer_id` | `CUST135` | Synthetic customer identifier |
| `product_id` | `P002` | Product identifier |
| `product_name` | `Mechanical Keyboard` | Product description |
| `category` | `Accessories` | Product category |
| `quantity` | `2` | Number of units sold |
| `unit_price` | `2499.00` | Price per unit in INR |
| `payment_method` | `UPI` | Synthetic payment category |
| `store_location` | `Mumbai` | Synthetic store location |

Product catalog includes items such as Wireless Mouse, Mechanical Keyboard, USB-C Hub, 27-inch Monitor, Noise-Cancel Headphones, Smartwatch, Coffee Maker, Air Purifier, Yoga Mat and Steel Water Bottle.

Store locations include Pune, Mumbai, Delhi, Bengaluru and Hyderabad. Payment methods include UPI, Card, Wallet and Cash.

### 10. Simulator implementation

File: `src/simulator.py`

Behavior:

- Creates one synthetic transaction per loop.
- Default interval is random between 5 and 10 seconds.
- Writes one complete JSON object per line to `data/raw/sales_events.jsonl`.
- Uses append mode and flushes after each write.
- Stores the last transaction number in `sales_events.jsonl.state` so restarted runs continue IDs.
- Supports `--count`, `--min-interval`, `--max-interval`, `--output` and `--seed`.

Example commands:

```powershell
# Continuous simulator
python -m src.simulator

# Quick demo batch
python -m src.simulator --count 10 --min-interval 0 --max-interval 0

# Custom output file
python -m src.simulator --output data/raw/custom_events.jsonl --count 5 --min-interval 0 --max-interval 0
```

### 11. ETL processing rules

#### Extract

- Reads supported files from `data/raw/`: `.jsonl`, `.ndjson`, `.json` and `.csv`.
- Skips hidden/state files.
- Skips records already present in `processed_records`.
- Avoids processing a partially written final JSONL line.
- Preserves the raw record for auditing rejected rows.

#### Transform

- Normalizes column names and trims text fields.
- Supports common aliases such as `timestamp`, `qty`, `price`, `payment` and `location`.
- Required fields: `transaction_id`, `transaction_timestamp`, `product_id`, `product_name`, `quantity`, `unit_price`.
- Rejects missing required fields.
- Rejects invalid timestamps.
- Rejects non-numeric, non-finite or non-positive quantity.
- Rejects non-numeric, non-finite or negative unit price.
- Detects duplicate `transaction_id` values within the batch and against previously processed IDs.
- Calculates `line_total = quantity × unit_price`.
- Calculates `transaction_date` and `transaction_hour`.
- Fills optional missing text fields with `Unknown`.

#### Load

- Creates SQLite tables automatically if they do not exist.
- Inserts clean records into `sales_transactions`.
- Uses `transaction_id` as the primary key.
- Uses parameterized SQL inserts.
- Stores rejected and duplicate records in `rejected_transactions` with reasons.
- Marks every extracted record in `processed_records` so restarts do not reprocess it.
- Records each run in `pipeline_runs` with extracted, inserted, rejected and duplicate counts.

### 12. Database design

Database file: `database/sales.db`

#### `sales_transactions`

Stores accepted cleaned sales.

| Column | Purpose |
|---|---|
| `transaction_id` | Primary key, unique sale ID |
| `transaction_timestamp` | Normalized sale timestamp |
| `customer_id` | Synthetic customer ID |
| `product_id` | Product ID |
| `product_name` | Product name |
| `category` | Product category |
| `quantity` | Units sold |
| `unit_price` | Price per unit |
| `line_total` | `quantity × unit_price` |
| `transaction_date` | Date extracted from timestamp |
| `transaction_hour` | Hour extracted from timestamp |
| `payment_method` | Payment category |
| `store_location` | Store location |
| `loaded_at` | Time the row was loaded |

#### `rejected_transactions`

Stores invalid or duplicate records.

| Column | Purpose |
|---|---|
| `rejection_id` | Auto-increment ID |
| `record_key` | Unique source record key |
| `transaction_id` | Transaction ID if available |
| `source_file` | Source filename |
| `raw_record` | Original raw record |
| `rejection_reason` | Why it was rejected |
| `is_duplicate` | Whether it was a duplicate |
| `rejected_at` | Rejection timestamp |

#### `pipeline_runs`

Tracks each ETL execution.

| Column | Purpose |
|---|---|
| `run_id` | Auto-increment run ID |
| `started_at` | Run start time |
| `finished_at` | Run finish time |
| `extracted_count` | Records read |
| `inserted_count` | Valid rows inserted |
| `rejected_count` | Invalid rows rejected |
| `duplicate_count` | Duplicate rows found |
| `status` | `success`, `failed` or `running` |
| `error_message` | Error details if failed |

#### `processed_records`

Prevents reprocessing after restart.

| Column | Purpose |
|---|---|
| `record_key` | Primary key for source record |
| `transaction_id` | Transaction ID if available |
| `status` | `inserted`, `rejected` or `duplicate` |
| `processed_at` | Processing timestamp |

### 13. SQL analysis queries

File: `sql/analysis_queries.sql`

Example revenue query:

```sql
SELECT product_name, SUM(line_total) AS total_revenue
FROM sales_transactions
GROUP BY product_name
ORDER BY total_revenue DESC;
```

The SQL file includes queries for:

- Total revenue
- Transaction count
- Units sold
- Average transaction value
- Revenue by day/hour
- Revenue by category
- Top products by revenue/quantity
- Payment method distribution
- Latest transactions
- Rejected record count
- Pipeline run history

### 14. Dashboard implementation

File: `src/dashboard.py`

Dashboard elements:

| Element | What it shows |
|---|---|
| KPI: Total revenue | Sum of `line_total` for accepted transactions |
| KPI: Transactions | Count of accepted transactions |
| KPI: Units sold | Sum of `quantity` |
| KPI: Average transaction value | Total revenue divided by transaction count |
| Revenue trend | Revenue grouped by date or hour |
| Category chart | Revenue grouped by product category |
| Top products | Products ranked by revenue |
| Payment chart | Revenue by payment method |
| Latest transactions | Most recent accepted transactions |
| Pipeline health | Last run status and extracted/inserted/rejected/duplicate counts |

The dashboard reads `database/sales.db` directly using SQL queries. It uses `@st.fragment(run_every=10)` so the data section refreshes every 10 seconds without reloading the whole page.

### 15. Running the project

Setup:

```powershell
cd C:\Users\GIGABYTE\Real_Time_Sales_ETL
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Live demo - open 3 terminals:

```powershell
# Terminal 1: simulator
.\.venv\Scripts\python.exe -m src.simulator

# Terminal 2: pipeline
.\.venv\Scripts\python.exe -m src.pipeline --interval 5

# Terminal 3: dashboard
.\.venv\Scripts\python.exe -m streamlit run src/dashboard.py --server.port 8501 --server.headless true
```

Open:

```text
http://localhost:8501
```

Quick one-time demo:

```powershell
.\.venv\Scripts\python.exe -m src.simulator --count 10 --min-interval 0 --max-interval 0
.\.venv\Scripts\python.exe -m src.pipeline --once
.\.venv\Scripts\python.exe -m streamlit run src/dashboard.py --server.port 8501 --server.headless true
```

Stop commands are documented in `PROJECT_DETAILS.md`.

### 16. Testing

Test file: `tests/test_pipeline.py`

Run tests:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Current result:

```text
15 passed
```

Test coverage includes:

- Valid transaction inserted.
- Missing product name rejected.
- Zero, negative and non-numeric quantity rejected.
- Negative unit price rejected.
- Invalid timestamp rejected.
- Duplicate transaction ID prevented.
- Empty raw source handled safely.
- New event processed on subsequent run.
- Restart does not reprocess records.
- Revenue reconciliation matches SQL `SUM(line_total)`.
- CSV ingestion.
- Hidden state files are not ingested.
- Partial JSONL line is not processed until completed.

### 17. Example pipeline log

```text
2026-12-03 20:37:29,285 INFO ETL run 1 completed: extracted=5 inserted=5 rejected=0 duplicates=0
2026-12-03 20:37:30,035 INFO ETL run 2 completed: extracted=0 inserted=0 rejected=0 duplicates=0
2026-12-03 21:00:42,818 INFO ETL run 3 completed: extracted=5 inserted=5 rejected=0 duplicates=0
```

During a continuous demo run, the pipeline log shows repeated successful runs as new simulator events are appended and processed.

### 18. Example results snapshot

The numbers below are examples only; during a live demo they keep changing as new synthetic sales are generated.

Example KPI query:

```sql
SELECT
    COUNT(*) AS transaction_count,
    SUM(line_total) AS total_revenue,
    SUM(quantity) AS units_sold,
    SUM(line_total) / COUNT(*) AS average_transaction_value
FROM sales_transactions;
```

Example output from a continuous demo run:

| Metric | Example value |
|---|---:|
| Transactions | 157 |
| Total revenue | ₹1,162,938.00 |
| Units sold | 262 |
| Average transaction value | ₹7,407.25 |

Top products example:

| Product | Revenue | Units | Transactions |
|---|---:|---:|---:|
| 27-inch Monitor | ₹294,481.00 | 19 | 10 |
| Air Purifier | ₹246,471.00 | 29 | 16 |
| Smartwatch | ₹181,986.00 | 14 | 12 |
| Noise-Cancel Headphones | ₹167,972.00 | 28 | 16 |
| Coffee Maker | ₹79,176.00 | 24 | 16 |

Category example:

| Category | Revenue | Transactions |
|---|---:|---:|
| Electronics | ₹644,439.00 | 38 |
| Home | ₹325,647.00 | 32 |
| Accessories | ₹151,103.00 | 54 |
| Sports | ₹41,749.00 | 33 |

Payment method example:

| Payment method | Transactions | Revenue |
|---|---:|---:|
| UPI | 80 | ₹562,571.00 |
| Card | 35 | ₹213,744.00 |
| Wallet | 28 | ₹294,743.00 |
| Cash | 14 | ₹91,880.00 |

For report screenshots, capture the dashboard after running the simulator and pipeline continuously.

### 19. Limitations

- This is a simulated near-real-time pipeline, not a production streaming system.
- The raw source is file-based; there is no Kafka, cloud warehouse or payment gateway.
- Dashboard refresh is periodic and depends on ETL cycles.
- SQLite is suitable for demonstration, not high-concurrency production workloads.
- Data is synthetic and must not be treated as real retail or customer data.

### 20. Future enhancements

- Add scheduling with Windows Task Scheduler or a process manager.
- Support S3/GCS raw-file ingestion.
- Add data-quality dashboards and alerting.
- Move from SQLite to PostgreSQL for concurrent production workloads.
- Add authentication and multi-user access controls for a real deployment.
- Add streaming with Kafka or a similar platform for true event-driven processing.

### 21. Viva preparation notes

- ETL means Extract, Transform and Load.
- Near-real-time means events are generated continuously and processed at short intervals; it is not guaranteed sub-second processing.
- Pandas is used for reading, cleaning, validating and calculating tabular data.
- SQLite is used because it is a lightweight file-based relational database.
- SQL is used for aggregation and reporting queries.
- Data validation checks required fields, timestamps, positive quantities and non-negative prices.
- Duplicates are prevented by `transaction_id` primary key, `processed_records` tracking and batch duplicate detection.
- Streamlit is used to create the interactive dashboard.
- The data is synthetic and generated by the simulator.
- Invalid records are stored in `rejected_transactions` with reasons.

### 22. References and resources

- Python documentation: https://docs.python.org/3/
- Pandas documentation: https://pandas.pydata.org/docs/
- SQLite documentation: https://www.sqlite.org/docs.html
- Streamlit documentation: https://docs.streamlit.io/
- Plotly documentation: https://plotly.com/python/
- GitHub repository: https://github.com/Adarsh3201/Real_Time_Sales_ETL
