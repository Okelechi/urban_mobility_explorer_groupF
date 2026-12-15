"""Create the SQLite database and load the cleaned trips into it.

Run after the cleaning step, from the project root:
    python -m backend.db.load_db
"""
import json
import os
import sqlite3
import time

import pandas as pd

from backend import config
from backend.pipeline.features import TIME_OF_DAY_BINS, zone_index

SCHEMA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql")
VENDORS = [(1, "Creative Mobile Technologies"), (2, "VeriFone Inc.")]
PERIOD_LABELS = {
    "late_night": "Late night", "morning_rush": "Morning rush",
    "midday": "Midday", "evening_rush": "Evening rush", "night": "Night",
}
CHUNK = 50000


def build_zones(df):
    """Give every grid cell used by a pickup or dropoff a zone id."""
    p_lat, p_lon = zone_index(df["pickup_latitude"], df["pickup_longitude"])
    d_lat, d_lon = zone_index(df["dropoff_latitude"], df["dropoff_longitude"])
    df["p_cell"] = list(zip(p_lat, p_lon))
    df["d_cell"] = list(zip(d_lat, d_lon))

    airports = {}
    for cells, names in ((df["p_cell"], df["pickup_airport"]),
                         (df["d_cell"], df["dropoff_airport"])):
        for cell, name in zip(cells, names):
            if isinstance(name, str) and cell not in airports:
                airports[cell] = name

    cells = pd.unique(pd.concat([df["p_cell"], df["d_cell"]], ignore_index=True))
    size = config.ZONE_CELL_DEG
    zone_ids = {}
    rows = []
    for zone_id, (lat_i, lon_i) in enumerate(cells, start=1):
        zone_ids[(lat_i, lon_i)] = zone_id
        rows.append((zone_id, int(lat_i), int(lon_i),
                     round((lat_i + 0.5) * size, 5), round((lon_i + 0.5) * size, 5),
                     airports.get((lat_i, lon_i))))
    df["pickup_zone_id"] = df["p_cell"].map(zone_ids)
    df["dropoff_zone_id"] = df["d_cell"].map(zone_ids)
    return rows


def trip_rows(df):
    columns = [
        "id", "vendor_id", "pickup_zone_id", "dropoff_zone_id", "time_of_day",
        "pickup_datetime", "dropoff_datetime", "passenger_count",
        "pickup_latitude", "pickup_longitude", "dropoff_latitude",
        "dropoff_longitude", "store_and_fwd_flag", "trip_duration",
        "distance_km", "avg_speed_kmh", "pickup_hour", "pickup_weekday",
        "is_weekend", "is_airport_trip", "is_suspicious",
    ]
    for record in df[columns].itertuples(index=False, name=None):
        yield tuple(v.item() if hasattr(v, "item") else v for v in record)


def load(db_path=config.DB_PATH):
    started = time.time()
    if not os.path.exists(config.PROCESSED_CSV):
        raise FileNotFoundError("Run the cleaning step first: "
                                "python -m backend.pipeline.clean")
    df = pd.read_csv(config.PROCESSED_CSV)
    zones = build_zones(df)

    if os.path.exists(db_path):
        os.remove(db_path)
    conn = sqlite3.connect(db_path)
    # Faster bulk load: the file is rebuilt from scratch if anything fails
    conn.execute("PRAGMA journal_mode = OFF")
    conn.execute("PRAGMA synchronous = OFF")
    with open(SCHEMA_PATH) as handle:
        tables_sql, indexes_sql = handle.read().split("-- @@INDEXES@@", 1)
    conn.executescript(tables_sql)

    conn.executemany("INSERT INTO vendors VALUES (?, ?)", VENDORS)
    conn.executemany("INSERT INTO time_periods VALUES (?, ?, ?, ?)",
                     [(code, PERIOD_LABELS[code], start, end)
                      for start, end, code in TIME_OF_DAY_BINS])
    conn.executemany("INSERT INTO zones VALUES (?, ?, ?, ?, ?, ?)", zones)

    insert = "INSERT INTO trips VALUES ({})".format(",".join("?" * 21))
    batch = []
    for row in trip_rows(df):
        batch.append(row)
        if len(batch) >= CHUNK:
            conn.executemany(insert, batch)
            batch = []
    if batch:
        conn.executemany(insert, batch)

    if os.path.exists(config.EXCLUDED_LOG):
        excluded = pd.read_csv(config.EXCLUDED_LOG, usecols=["exclusion_reason", "id"],
                               dtype=str)
        conn.executemany("INSERT INTO excluded_records VALUES (?, ?)",
                         excluded[["id", "exclusion_reason"]].itertuples(index=False, name=None))
    if os.path.exists(config.CLEANING_SUMMARY):
        with open(config.CLEANING_SUMMARY) as handle:
            summary = json.load(handle)
        conn.executemany("INSERT INTO cleaning_stats VALUES (?, ?)",
                         [(key, json.dumps(value)) for key, value in summary.items()])

    conn.commit()
    print("Building indexes...")
    conn.executescript("--" + indexes_sql)
    conn.commit()
    conn.execute("ANALYZE")
    count = conn.execute("SELECT COUNT(*) FROM trips").fetchone()[0]
    conn.close()
    print("Loaded {} trips and {} zones into {} in {:.1f}s".format(
        count, len(zones), db_path, time.time() - started))


if __name__ == "__main__":
    load()
