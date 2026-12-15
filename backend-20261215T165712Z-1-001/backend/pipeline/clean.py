"""Clean the raw NYC taxi trips file and write an enriched CSV plus logs.

Run from the project root:
    python -m backend.pipeline.clean            # uses data/raw/train.csv or train.zip
    python -m backend.pipeline.clean --input path/to/file.csv

Every dropped row is written to data/logs/excluded_records.csv with the first
rule it broke; rows kept but unusual are written to suspicious_records.csv.
"""
import argparse
import json
import os
import time

import pandas as pd

from backend import config
from backend.algorithms import iqr_bounds
from backend.pipeline.features import add_features, haversine_km

REQUIRED_COLUMNS = [
    "id", "vendor_id", "pickup_datetime", "dropoff_datetime", "passenger_count",
    "pickup_longitude", "pickup_latitude", "dropoff_longitude",
    "dropoff_latitude", "store_and_fwd_flag", "trip_duration",
]
NUMERIC_COLUMNS = [
    "vendor_id", "passenger_count", "pickup_longitude", "pickup_latitude",
    "dropoff_longitude", "dropoff_latitude", "trip_duration",
]


class Excluder:
    """Tracks, for every row, the first cleaning rule it failed."""

    def __init__(self, index):
        self.reason = pd.Series("", index=index, dtype="object")
        self.counts = {}

    def flag(self, mask, reason):
        """Mark rows matching mask that have not already been excluded."""
        new = mask.fillna(False).astype(bool) & (self.reason == "")
        self.reason[new] = reason
        self.counts[reason] = int(new.sum())

    @property
    def kept(self):
        return self.reason == ""


def find_input(path=None):
    if path:
        return path
    for candidate in config.RAW_CANDIDATES:
        if os.path.exists(candidate):
            return candidate
    raise FileNotFoundError(
        "No raw data found. Put train.csv or train.zip in data/raw/ "
        "(download it from the Kaggle NYC Taxi Trip Duration competition).")


def in_nyc(lat, lon):
    return (lat.between(config.NYC_LAT_MIN, config.NYC_LAT_MAX)
            & lon.between(config.NYC_LON_MIN, config.NYC_LON_MAX))


def clean(raw):
    """Apply every cleaning rule in order; return (clean frame, excluder, stats)."""
    df = raw.copy()
    ex = Excluder(df.index)

    # 1. Missing values in any required column
    ex.flag(df[REQUIRED_COLUMNS].isna().any(axis=1), "missing_value")

    # 2. Duplicates: the same trip id twice, or the same trip under two ids
    ex.flag(df["id"].duplicated(keep="first"), "duplicate_id")
    same_trip = df.duplicated(subset=REQUIRED_COLUMNS[1:], keep="first")
    ex.flag(same_trip, "duplicate_trip")

    # 3. Types: numbers and timestamps that cannot be parsed
    for column in NUMERIC_COLUMNS:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    ex.flag(df[NUMERIC_COLUMNS].isna().any(axis=1), "invalid_number")
    for column in ("pickup_datetime", "dropoff_datetime"):
        df[column] = pd.to_datetime(df[column], errors="coerce",
                                    format="%Y-%m-%d %H:%M:%S")
    ex.flag(df["pickup_datetime"].isna() | df["dropoff_datetime"].isna(),
            "invalid_timestamp")

    # 4. Categorical fields
    ex.flag(~df["vendor_id"].isin(config.VALID_VENDORS), "invalid_vendor")
    flag = df["store_and_fwd_flag"].astype("string").str.strip().str.upper()
    ex.flag(~flag.isin(["Y", "N"]), "invalid_store_and_fwd_flag")
    df["store_and_fwd_flag"] = (flag == "Y").astype(int)
    ex.flag(~df["passenger_count"].between(config.PASSENGERS_MIN,
                                           config.PASSENGERS_MAX),
            "invalid_passenger_count")

    # 5. Time consistency
    elapsed = (df["dropoff_datetime"] - df["pickup_datetime"]).dt.total_seconds()
    ex.flag(elapsed <= 0, "dropoff_before_pickup")
    ex.flag((elapsed - df["trip_duration"]).abs() > config.DURATION_TOLERANCE_S,
            "duration_mismatch")
    ex.flag(df["trip_duration"] < config.MIN_DURATION_S, "too_short")
    ex.flag(df["trip_duration"] > config.MAX_DURATION_S, "too_long")

    # 6. Location: both ends must be inside NYC
    ex.flag(~in_nyc(df["pickup_latitude"], df["pickup_longitude"]),
            "pickup_outside_nyc")
    ex.flag(~in_nyc(df["dropoff_latitude"], df["dropoff_longitude"]),
            "dropoff_outside_nyc")

    # 7. Physical plausibility, using the straight-line distance
    distance = haversine_km(df["pickup_latitude"], df["pickup_longitude"],
                            df["dropoff_latitude"], df["dropoff_longitude"])
    speed = distance / (df["trip_duration"] / 3600.0)
    ex.flag(distance < config.MIN_DISTANCE_KM, "zero_distance")
    ex.flag(speed > config.MAX_SPEED_KMH, "impossible_speed")

    kept = df[ex.kept].copy()
    kept["passenger_count"] = kept["passenger_count"].astype(int)
    kept["vendor_id"] = kept["vendor_id"].astype(int)
    kept["trip_duration"] = kept["trip_duration"].astype(int)
    kept = add_features(kept)

    # 8. Suspicious (kept, but flagged): speed far outside the normal spread,
    #    found with our own quickselect-based IQR (see backend/algorithms)
    q1, q3, low, high = iqr_bounds(kept["avg_speed_kmh"].tolist(),
                                   factor=config.SUSPICIOUS_IQR_FACTOR)
    kept["is_suspicious"] = ((kept["avg_speed_kmh"] < low)
                             | (kept["avg_speed_kmh"] > high)).astype(int)
    stats = {"speed_q1_kmh": round(q1, 2), "speed_q3_kmh": round(q3, 2),
             "suspicious_low_kmh": round(max(0.0, low), 2),
             "suspicious_high_kmh": round(high, 2)}
    return kept, ex, stats


def normalise(df):
    """Format columns consistently before saving."""
    for column in ("pickup_datetime", "dropoff_datetime"):
        df[column] = df[column].dt.strftime("%Y-%m-%d %H:%M:%S")
    for column in ("pickup_latitude", "pickup_longitude",
                   "dropoff_latitude", "dropoff_longitude"):
        df[column] = df[column].round(6)
    df["distance_km"] = df["distance_km"].round(3)
    df["avg_speed_kmh"] = df["avg_speed_kmh"].round(2)
    return df


def run(input_path=None):
    started = time.time()
    path = find_input(input_path)
    print("Reading {}".format(path))
    raw = pd.read_csv(path, dtype=str, keep_default_na=True)
    missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing:
        raise ValueError("Input is missing columns: {}".format(missing))

    kept, ex, stats = clean(raw)
    kept = normalise(kept)

    os.makedirs(config.LOG_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(config.PROCESSED_CSV), exist_ok=True)

    excluded = raw[~ex.kept].copy()
    excluded.insert(0, "exclusion_reason", ex.reason[~ex.kept])
    excluded.to_csv(config.EXCLUDED_LOG, index=False)
    kept[kept["is_suspicious"] == 1].to_csv(config.SUSPICIOUS_LOG, index=False)
    kept.to_csv(config.PROCESSED_CSV, index=False)

    summary = {
        "input_file": os.path.basename(path),
        "raw_rows": int(len(raw)),
        "kept_rows": int(len(kept)),
        "excluded_rows": int((~ex.kept).sum()),
        "suspicious_rows": int(kept["is_suspicious"].sum()),
        "excluded_by_reason": {k: v for k, v in ex.counts.items() if v},
        "speed_outlier_rule": stats,
        "seconds": round(time.time() - started, 1),
    }
    with open(config.CLEANING_SUMMARY, "w") as handle:
        json.dump(summary, handle, indent=2)
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", help="raw CSV or ZIP (default: data/raw/)")
    run(parser.parse_args().input)
