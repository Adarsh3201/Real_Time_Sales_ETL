# Project Details - Simple Guide

## What this project does

This project makes **fake shop sales data**, checks and cleans it, saves it into a small database, and shows live sales charts on a web dashboard.

It is only for learning/demo. No real customer or payment data is used.

## Project folder

```text
C:\Users\GIGABYTE\Real_Time_Sales_ETL
```

GitHub repo:

```text
https://github.com/Adarsh3201/Real_Time_Sales_ETL
```

## Run on another laptop after cloning from GitHub

You need **Python 3.11 or newer** installed on the laptop.

Clone the project:

```powershell
git clone https://github.com/Adarsh3201/Real_Time_Sales_ETL.git
cd Real_Time_Sales_ETL
```

Create the virtual environment and install packages:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Note: `.venv`, `database/sales.db`, raw sales files and logs are **not** uploaded to GitHub, so you must create/install them again on the new laptop.

Then use the same start commands below. For a quick test, use **Quick test mode**.

## Main parts

- `src/simulator.py` - creates fake sales
- `src/pipeline.py` - reads new sales, checks them, cleans them
- `src/dashboard.py` - website dashboard
- `database/sales.db` - saved clean data
- `data/raw/sales_events.jsonl` - raw fake sales file
- `logs/pipeline.log` - pipeline activity log

## Start for live demo

Open **3 terminals** and run these commands.

First go to the project folder in each terminal:

```powershell
cd C:\Users\GIGABYTE\Real_Time_Sales_ETL
```

### Terminal 1 - start fake sales maker

```powershell
.\.venv\Scripts\python.exe -m src.simulator
```

This creates one fake sale every 5-10 seconds.

### Terminal 2 - start data cleaner/loader

```powershell
.\.venv\Scripts\python.exe -m src.pipeline --interval 5
```

This checks for new sales every 5 seconds and saves good ones into the database.

### Terminal 3 - start dashboard

```powershell
.\.venv\Scripts\python.exe -m streamlit run src/dashboard.py --server.port 8501 --server.headless true
```

Then open this in your browser:

```text
http://localhost:8501
```

The dashboard refreshes by itself every 10 seconds.

## Quick test mode

If you do not want live mode, create 10 fake sales and process once.

Terminal 1:

```powershell
cd C:\Users\GIGABYTE\Real_Time_Sales_ETL
.\.venv\Scripts\python.exe -m src.simulator --count 10 --min-interval 0 --max-interval 0
```

Terminal 2:

```powershell
cd C:\Users\GIGABYTE\Real_Time_Sales_ETL
.\.venv\Scripts\python.exe -m src.pipeline --once
```

Then open the dashboard at `http://localhost:8501`.

## Stop everything

Easiest way: press `Ctrl+C` in each terminal.

PowerShell cleanup commands:

```powershell
# Stop dashboard
Get-NetTCPConnection -LocalPort 8501 -State Listen -ErrorAction SilentlyContinue |
  Select-Object -ExpandProperty OwningProcess -Unique |
  ForEach-Object { Stop-Process -Id $_ -Force }

# Stop simulator and pipeline
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -match 'src\.(simulator|pipeline)' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
```

## Restart with clean data

This deletes demo data, database, and logs. Use only when you want a fresh start.

```powershell
cd C:\Users\GIGABYTE\Real_Time_Sales_ETL

# Stop running processes first using commands above

# Delete generated data
Remove-Item -Force `
  data\raw\sales_events.jsonl, `
  data\raw\sales_events.jsonl.state, `
  database\sales.db, `
  database\sales.db-journal, `
  database\sales.db-wal, `
  database\sales.db-shm, `
  logs\pipeline.log `
  -ErrorAction SilentlyContinue

# Start again
.\.venv\Scripts\python.exe -m src.simulator
.\.venv\Scripts\python.exe -m src.pipeline --interval 5
.\.venv\Scripts\python.exe -m streamlit run src/dashboard.py --server.port 8501 --server.headless true
```

If you want to keep old data, skip the `Remove-Item` step.

## Check it is working

Run tests:

```powershell
cd C:\Users\GIGABYTE\Real_Time_Sales_ETL
.\.venv\Scripts\python.exe -m pytest -q
```

Expected result:

```text
15 passed
```

Count raw sales lines:

```powershell
Get-Content data\raw\sales_events.jsonl | Measure-Object -Line
```

Check last pipeline runs:

```powershell
Get-Content logs\pipeline.log -Tail 10
```

Check database totals:

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('database/sales.db'); print(c.execute('select count(*), sum(line_total) from sales_transactions').fetchone())"
```

## If dashboard numbers are not changing

Check these 3 things:

1. Simulator is running: `python -m src.simulator`
2. Pipeline is running without `--once`: `python -m src.pipeline --interval 5`
3. Dashboard is open at `http://localhost:8501`

`--once` means run one time only, then stop. For live updating numbers, do not use `--once`.

## If `streamlit` command is not found

Do not use plain `streamlit`. Use:

```powershell
.\.venv\Scripts\python.exe -m streamlit run src/dashboard.py
```

## If port 8501 is already used

Use another port:

```powershell
.\.venv\Scripts\python.exe -m streamlit run src/dashboard.py --server.port 8502 --server.headless true
```

Then open `http://localhost:8502`.
