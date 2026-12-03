# Health Information System - Tasks 1, 2 & 3

Sierra Leone DHIS2 - ANC Indicators

## What this project does

Pulls ANC data from DHIS2 into a local SQLite database,
serves it through a FastAPI API, and displays it in a
web dashboard by district.

Indicators:

- ANC 1-3 Dropout Rate
- ANC 3 Coverage
- ANC IPT 1 Coverage

Period covered: 202512 - 202611 (Dec 2025 - Nov 2026, 12 months)
Geography: 16 districts, Sierra Leone
Total observations: 444

## Project structure

task1/ - ETL from DHIS2 to SQLite (hic.db)
task2/ - FastAPI API
task3/frontend/ - Dashboard (index.html)

## How to run

### 1. Task 1 - Build the database

```bash
cd task1
python etl.py
```

### 2. Task 2 - Start the API

```bash
cd task2
uvicorn app:app --reload --port 8000

API runs at: http://127.0.0.1:8000

Test it:
http://127.0.0.1:8000/indicatorshttp://127.0.0.1:8000/data?indicator=ANC%201-3%20Dropout%20Rate&period=202611&level=districthttp://127.0.0.1:8000/completeness

Run tests:
pytest test_api.py

3. Task 3 - Open the dashboard
Open task3/frontend/index.html in your browser.

1.Select Indicator, Period, Level
2.Click Load Data
3.Table and chart will update

NotesDashboard reads from local hic.db via the API, not live from DHIS2.
To get fresh DHIS2 data, re-run Task 1.Coverage values over 100% are as reported in DHIS2,likely due to underestimated denominators.


 ## AI Tools Used

AI assistance was used during this project for:
- Debugging code (API, ETL script, and dashboard)
- Explaining DHIS2 concepts and error messages
- Drafting and formatting this README

Tool used: Meta AI (Muse Spark)
All data, code, and final decisions were reviewed and verified by me.
Data source: Sierra Leone DHIS2.
```
