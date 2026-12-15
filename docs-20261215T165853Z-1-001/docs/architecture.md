# Architecture

```mermaid
flowchart LR
    A[train.csv / train.zip<br/>raw Kaggle file] --> B[Cleaning pipeline<br/>backend/pipeline/clean.py<br/>pandas]
    B -->|excluded rows + reasons| L[(data/logs/*.csv<br/>cleaning_summary.json)]
    B --> C[clean_trips.csv<br/>+ derived features]
    C --> D[Loader<br/>backend/db/load_db.py]
    D --> E[(SQLite<br/>data/mobility.db)]
    E --> F[Flask API<br/>backend/api/app.py]
    G[Custom algorithms<br/>heap top-k, merge sort, quickselect] --- B
    G --- F
    F -->|JSON| H[Dashboard<br/>HTML + CSS + JS<br/>Chart.js, Leaflet]
```

## Layers

| Layer | Code | Responsibility |
|---|---|---|
| Pipeline | `backend/pipeline/` | Load raw CSV, validate, remove bad rows (logged with a reason), compute derived features, flag suspicious speeds |
| Database | `backend/db/` | Normalised SQLite schema, bulk loader, indexes built after the insert |
| Algorithms | `backend/algorithms/` | Min-heap + top-k, merge sort, quickselect + IQR, written from scratch |
| API | `backend/api/` | Validated filters → parameterised SQL, aggregates for charts, response cache |
| Frontend | `frontend/` | Filters, KPIs, charts, heatmap, map, sortable trip table, trip detail dialog |

## Schema (ERD)

```mermaid
erDiagram
    VENDORS ||--o{ TRIPS : operates
    ZONES ||--o{ TRIPS : "pickup zone"
    ZONES ||--o{ TRIPS : "dropoff zone"
    TIME_PERIODS ||--o{ TRIPS : "falls in"
    VENDORS { int vendor_id PK
              text name }
    ZONES { int zone_id PK
            int lat_index
            int lon_index
            real center_lat
            real center_lon
            text airport }
    TIME_PERIODS { text period_code PK
                   text label
                   int start_hour
                   int end_hour }
    TRIPS { text trip_id PK
            int vendor_id FK
            int pickup_zone_id FK
            int dropoff_zone_id FK
            text time_period FK
            text pickup_datetime
            int trip_duration_s
            real distance_km
            real avg_speed_kmh
            int is_suspicious }
    EXCLUDED_RECORDS { text record_id
                       text reason }
    CLEANING_STATS { text stat_key PK
                     text stat_value }
```

## Performance notes (measured on 1.46 M generated rows)

- Cleaning: ~25 s. Database load: ~40 s (indexes are created after the bulk insert; creating them first took ~7 min).
- Covering indexes such as `(pickup_hour, avg_speed_kmh, trip_duration_s)` let chart queries read only the index: the hourly chart went from 3.5 s to 0.13 s.
- The API caches responses in memory (the data is read-only), so repeated filter combinations return instantly.
