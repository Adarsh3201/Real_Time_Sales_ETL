# Real-Time Sales ETL Pipeline

A beginner-friendly simulated near-real-time sales ETL project using Python, Pandas, SQLite, Streamlit, and Plotly.

The simulator generates synthetic sales transactions, the ETL pipeline validates and loads clean records into SQLite, rejected records are stored separately with reasons, and a Streamlit dashboard displays updated sales metrics and charts.

All customer, product, payment, and transaction data is synthetic.

## Architecture

```text
Transaction simulator
        |
        v
Raw JSONL / CSV / JSON files in data/raw
        |
        v
Extractor -> Transformer -> SQLite loader
        |                         |
        v                         v
Rejected records          sales.db + dashboard
```

## Project structure

```text
Real_Time_Sales_ETL/
├── data/
│   ├── raw/                 # generated raw sales events
│   └── processed/           # optional cleaned batch exports
├── database/
│   └── sales.db             # SQLite database created at runtime
├── logs/
│   └── pipeline.log         # pipeline execution logs
├── screenshots/             # evidence for report
├── sql/
│   └── analysis_queries.sql # reporting queries
├── src/
│   ├── simulator.py         # generates synthetic sales events
│   ├── extract.py           # reads new raw records
│   ├── transform.py         # validation and cleaning
│   ├── load.py              # inserts records into SQLite
│   ├── pipeline.py          # coordinates ETL and scheduling
│   └── dashboard.py         # Streamlit dashboard
├── tests/
│   └── test_pipeline.py
├── requirements.txt
└── README.md
```

## Setup

From the project root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks activation, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## Run the system

Terminal 1 - generate simulated sales events:

```powershell
python -m src.simulator
```

The simulator creates one synthetic sale every 5-10 seconds by default. For a quick demo batch:

```powershell
python -m src.simulator --count 10 --min-interval 0 --max-interval 0
```

Terminal 2 - run the ETL pipeline:

```powershell
python -m src.pipeline --interval 5
```

For a single processing cycle:

```powershell
python -m src.pipeline --once
```

Terminal 3 - open the dashboard:

```powershell
streamlit run src/dashboard.py
```

Then open the URL shown by Streamlit, usually `http://localhost:8501`.

## Useful simulator options

```powershell
python -m src.simulator --count 20 --min-interval 1 --max-interval 3
python -m src.simulator --output data/raw/custom_events.jsonl --count 5 --min-interval 0 --max-interval 0
```

## Database tables

- `sales_transactions` - accepted, cleaned sales records.
- `rejected_transactions` - invalid or duplicate records with rejection reasons.
- `pipeline_runs` - ETL execution history and counts.
- `processed_records` - prevents reprocessing records after restart.

## SQL analysis

See `sql/analysis_queries.sql` for revenue, transaction count, product, category, payment-method, rejected-record, and pipeline-run queries.

## Tests

```powershell
pytest
```

The tests cover valid inserts, missing fields, invalid quantity/price/timestamp, duplicate transaction IDs, empty sources, restart behavior, CSV ingestion, partial JSONL lines, and revenue reconciliation.

## Limitations

- This is a simulated near-real-time pipeline, not a production streaming system.
- The raw source is file-based; there is no Kafka, cloud warehouse, or payment gateway.
- Dashboard refresh is periodic and depends on ETL cycles.
- Data is synthetic and must not be treated as real retail or customer data.

## Future enhancements

- Add scheduling with Windows Task Scheduler or a process manager.
- Support S3/GCS raw-file ingestion.
- Add data-quality dashboards and alerting.
- Move from SQLite to PostgreSQL for concurrent production workloads.
- Add authentication and multi-user access controls for a real deployment.
