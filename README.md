# Urban Mobility Data Explorer: How New York Moves

A fullstack app that cleans the raw **NYC Taxi Trip Duration** dataset (about
1.46 million trips, January to June 2016), stores it in a normalised SQLite
database, serves it through a Flask API, and lets you explore it in an
interactive dashboard: when the city moves, where it moves and how fast.

- **Video walkthrough:** _add your link here_
- **Team participation sheet:** _add your link here_
- **Technical report (PDF):** `docs/report.pdf` _(add before submitting)_

---

## Contents

1. [Features](#features)
2. [Project structure](#project-structure)
3. [Requirements](#requirements)
4. [Setup and run](#setup-and-run)
5. [Trying it without the Kaggle file](#trying-it-without-the-kaggle-file)
6. [Data cleaning rules](#data-cleaning-rules)
7. [Derived features](#derived-features)
8. [Database](#database)
9. [API reference](#api-reference)
10. [Custom algorithms](#custom-algorithms)
11. [Tests](#tests)
12. [Troubleshooting](#troubleshooting)

---

## Features

- **Cleaning pipeline** with 16 rules. Every dropped row is logged with its reason.
- **Derived features:** straight-line distance, average speed, time-of-day
  period, weekday and weekend, airport trips, and ~1 km grid zones.
- **Normalised SQLite schema** with lookup tables, foreign keys, CHECK
  constraints and covering indexes.
- **Flask API** with validated filters, sorting, pagination and a response cache.
- **Dashboard** with:
  - key figures
  - a chart of hourly demand against speed
  - a weekday × hour heatmap
  - the speed spread by period
  - a distance histogram
  - a map of the busiest and slowest zones, plus the top routes
  - a sortable, paginated trip table with a detail view
  - a data-quality panel
- **Hand-written algorithms:** min-heap top-k, merge sort, quickselect and the
  IQR outlier rule.

## Project structure

```
urban-mobility-explorer/
├── backend/
│   ├── config.py              # paths and cleaning thresholds
│   ├── pipeline/
│   │   ├── clean.py           # cleaning + logging (step 1)
│   │   └── features.py        # derived features
│   ├── db/
│   │   ├── schema.sql         # tables, constraints, indexes
│   │   └── load_db.py         # builds data/mobility.db (step 2)
│   ├── algorithms/            # heap.py, merge_sort.py, quickselect.py
│   └── api/
│       ├── app.py             # Flask routes (also serves the frontend)
│       └── filters.py         # query-string → safe SQL WHERE clause
├── frontend/
│   ├── index.html
│   ├── css/style.css
│   └── js/                    # api.js, charts.js, map.js, app.js
├── data/
│   ├── raw/                   # put train.csv or train.zip here
│   ├── processed/             # clean_trips.csv (generated)
│   └── logs/                  # excluded / suspicious records (generated)
├── database/                  # sample SQL dump for submission
├── docs/                      # architecture.md, algorithms.md, report
├── tests/                     # unit and end-to-end tests
├── tools/
│   ├── make_sample.py         # fake data with the same columns
│   └── export_dump.py         # writes database/sample_dump.sql
├── setup_data.py              # runs step 1 + step 2
├── run_server.py              # starts the API + dashboard
└── requirements.txt
```

## Requirements

- **Python 3.9 or newer**. Check with `python --version`, or `python3 --version` on macOS/Linux.
- About **2 GB of free disk space** for the raw file, the cleaned CSV and the database.
- An internet connection in the browser. The dashboard loads Chart.js, Leaflet
  and the map tiles from public CDNs.

## Setup and run

All commands are run from the project folder.

### 1. Get the code and install dependencies

```bash
git clone <your-repo-url>
cd urban-mobility-explorer
```

Create a virtual environment and install the two dependencies, Flask and pandas.

**Windows (PowerShell)**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
If PowerShell blocks the activation script, run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then try again.

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Download the dataset

1. Sign in to Kaggle and open the
   [NYC Taxi Trip Duration competition data](https://www.kaggle.com/competitions/nyc-taxi-trip-duration/data?select=train.zip).
   You may need to click **Join competition** to accept the rules before downloading.
2. Download **train.zip** (about 65 MB).
3. Put it in `data/raw/`. You can leave it zipped (`data/raw/train.zip`) or
   extract it (`data/raw/train.csv`). Both work.

### 3. Clean the data and build the database

```bash
python setup_data.py
```

This takes about 1–2 minutes for the full file. It prints a cleaning summary and creates:

- `data/processed/clean_trips.csv`, the cleaned and enriched trips
- `data/logs/excluded_records.csv`, every removed row with its reason
- `data/logs/suspicious_records.csv`, kept rows with unusual speeds
- `data/logs/cleaning_summary.json`, counts per rule
- `data/mobility.db`, the SQLite database

You can also run the two steps separately:
```bash
python -m backend.pipeline.clean
python -m backend.db.load_db
```

### 4. Start the dashboard

```bash
python run_server.py
```

Open **http://127.0.0.1:5000** in your browser. The same server provides the
API under `/api/...`. Stop it with `Ctrl+C`.

To use another port: `PORT=8000 python run_server.py` (macOS/Linux) or
`$env:PORT=8000; python run_server.py` (PowerShell).

## Trying it without the Kaggle file

To try the app before downloading the real data, generate a fake file with the
same columns. It includes broken rows that exercise the cleaning rules:

```bash
python tools/make_sample.py --rows 20000 --out data/raw/sample.csv
python setup_data.py --input data/raw/sample.csv
python run_server.py
```

Rebuild with the real file afterwards: `python setup_data.py`.

## Data cleaning rules

Rules run in this order. A row is logged with the **first** rule it breaks.
Thresholds are in `backend/config.py`.

| # | Rule | Why |
|---|---|---|
| 1 | `missing_value`: any required field empty | can't be placed in time or space |
| 2 | `duplicate_id`, `duplicate_trip`: same id, or identical trip under another id | double counting |
| 3 | `invalid_number`, `invalid_timestamp` | unparseable values |
| 4 | `invalid_vendor` (not 1/2), `invalid_store_and_fwd_flag` (not Y/N), `invalid_passenger_count` (not 1–6) | outside the documented domain; 0 passengers are meter tests |
| 5 | `dropoff_before_pickup`, `duration_mismatch` (`trip_duration` differs from the timestamps by more than 60 s) | inconsistent records |
| 6 | `too_short` (< 1 min), `too_long` (> 6 h) | meter errors; some raw trips last over 40 days |
| 7 | `pickup_outside_nyc`, `dropoff_outside_nyc` | coordinates of 0,0 or far outside the city |
| 8 | `zero_distance` (< 100 m), `impossible_speed` (> 120 km/h) | physically implausible |
| — | **suspicious, kept**: speed outside Q1 − 3·IQR … Q3 + 3·IQR | unusual but possible; flagged, and can be hidden in the UI |

Timestamps are normalised to `YYYY-MM-DD HH:MM:SS`, coordinates are rounded to
6 decimals (~10 cm) and `store_and_fwd_flag` is stored as 0/1.

## Derived features

| Feature | How | Why it's useful |
|---|---|---|
| `distance_km` | Haversine distance between pickup and drop-off | the raw file has **no distance, fare or tip columns**, so this is our only distance measure (a lower bound on road distance) |
| `avg_speed_kmh` | `distance_km / (trip_duration / 3600)` | a congestion proxy: lower speed means slower traffic |
| `time_period`, `pickup_hour`, `pickup_weekday`, `is_weekend` | from the pickup timestamp | compares rush hours, nights and weekends |
| `is_airport_trip` | pickup or drop-off inside the JFK, LaGuardia or Newark boxes | airport trips behave very differently (long, highway) |
| `pickup_zone_id`, `dropoff_zone_id` | 0.01° grid cells (~1.1 × 0.85 km) | groups points into areas for rankings and routes |
| `is_suspicious` | IQR rule above | transparency without throwing data away |

## Database

- Schema: [`backend/db/schema.sql`](backend/db/schema.sql). ERD and architecture diagram: [`docs/architecture.md`](docs/architecture.md).
- Tables: `trips` (fact table), `vendors`, `zones`, `time_periods` (lookups),
  `excluded_records`, `cleaning_stats` (transparency).
- The full database is about 600 MB, too big for GitHub. Rebuild it with `python setup_data.py`.
- A small **sample dump** for submission, with the schema, the lookups and 5,000 trips:
  ```bash
  python tools/export_dump.py --trips 5000
  ```
  This writes `database/sample_dump.sql`. Load it with `sqlite3 sample.db < database/sample_dump.sql`.

## API reference

All list and chart endpoints accept the same optional filters:

| Filter | Example | Meaning |
|---|---|---|
| `start_date`, `end_date` | `2016-03-01` | pickup date range (inclusive) |
| `hour_min`, `hour_max` | `7`, `9` | pickup hour range |
| `weekday` | `0` (Mon) … `6` (Sun) | day of week |
| `time_period` | `morning_rush` | `late_night`, `morning_rush`, `midday`, `evening_rush`, `night` |
| `min_distance`, `max_distance` | `2.5` | kilometres |
| `min_duration`, `max_duration` | `30` | minutes |
| `passengers` | `1`–`6` | passenger count |
| `vendor` | `1` or `2` | taxi vendor |
| `trip_type` | `airport` / `city` | airport trips only, or none |
| `include_suspicious` | `0` | hide suspicious-speed trips |

| Endpoint | Returns |
|---|---|
| `GET /api/meta` | date range and trip count |
| `GET /api/summary` | trips, average duration, distance, speed, airport share |
| `GET /api/trips?sort=&order=&page=&page_size=` | paginated trips; sort by `pickup_datetime`, `trip_duration_s`, `distance_km`, `avg_speed_kmh`, `passenger_count`, `pickup_hour` |
| `GET /api/trips/<id>` | one trip with lookups and the average for its hour |
| `GET /api/stats/hourly` | trips, speed and duration per hour |
| `GET /api/stats/weekly-heatmap` | trips and speed per weekday × hour |
| `GET /api/stats/distance-histogram` | trips and duration per distance band |
| `GET /api/stats/speed-spread` | percentiles of speed per period (quickselect) |
| `GET /api/zones/top?side=pickup\|dropoff&k=` | busiest zones (heap top-k) |
| `GET /api/zones/slowest?k=&min_trips=` | slowest pickup zones (heap top-k) |
| `GET /api/routes/top?k=` | most frequent zone-to-zone routes (heap top-k) |
| `GET /api/data-quality` | cleaning summary and excluded rows per reason |

Invalid filters return `400` with an error message. Unknown trips return `404`.

## Custom algorithms

`backend/algorithms/` contains a **min-heap with top-k selection**, a **stable
merge sort** and **quickselect** with percentile and IQR helpers, all written
without built-in sorting, `heapq` or `Counter`. Explanations, pseudo-code and
complexity are in [`docs/algorithms.md`](docs/algorithms.md).

## Tests

```bash
python -m unittest discover -s tests -v
```

These check the algorithms against Python's built-ins on random data, and run
the whole pipeline, loader and API on generated data.

## Troubleshooting

| Problem | Fix |
|---|---|
| `No raw data found` | put `train.csv` or `train.zip` in `data/raw/`, or pass `--input` |
| Dashboard shows "Database not found" | run `python setup_data.py` first |
| `ModuleNotFoundError: flask` / `pandas` | activate the virtual environment, then `pip install -r requirements.txt` |
| Map or charts are blank | the browser needs internet access for the Chart.js, Leaflet and map tile CDNs |
| Port 5000 already in use | start on another port (see step 4) |
