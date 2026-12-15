"""Generate a small fake file with the same columns as Kaggle's train.csv.

Only for trying the app without the real dataset; it includes broken rows so
every cleaning rule gets exercised. Usage:
    python tools/make_sample.py --rows 20000 --out data/raw/sample.csv
"""
import argparse
import csv
import math
import random
from datetime import datetime, timedelta

HOTSPOTS = [  # (lat, lon, weight): Midtown, Downtown, UES, UWS, Brooklyn, JFK, LGA
    (40.754, -73.984, 30), (40.715, -74.006, 15), (40.773, -73.957, 15),
    (40.785, -73.976, 12), (40.689, -73.981, 8), (40.645, -73.785, 6),
    (40.774, -73.872, 6),
]
HOURLY_DEMAND = [3, 2, 1.5, 1, 1, 1.5, 3, 5, 6, 6, 5.5, 5.5, 6, 6, 6, 6,
                 6, 7, 8, 8.5, 8, 7.5, 7, 5]


def pick_point(rng):
    total = sum(w for _, _, w in HOTSPOTS)
    r = rng.uniform(0, total)
    for lat, lon, w in HOTSPOTS:
        r -= w
        if r <= 0:
            return lat + rng.gauss(0, 0.01), lon + rng.gauss(0, 0.01)
    return HOTSPOTS[0][:2]


def speed_for_hour(hour, rng):
    base = 22 if hour < 6 or hour >= 21 else (12 if 8 <= hour <= 18 else 16)
    return max(3, rng.gauss(base, 4))


def make_rows(n, seed=42):
    rng = random.Random(seed)
    start = datetime(2016, 1, 1)
    rows = []
    for i in range(n):
        day = rng.randrange(182)
        hour = rng.choices(range(24), weights=HOURLY_DEMAND)[0]
        pickup = start + timedelta(days=day, hours=hour,
                                   seconds=rng.randrange(3600))
        plat, plon = pick_point(rng)
        dlat, dlon = pick_point(rng)
        km = math.hypot((dlat - plat) * 111, (dlon - plon) * 84) or 0.5
        duration = int(km / speed_for_hour(hour, rng) * 3600) + 60
        rows.append({
            "id": "id{:07d}".format(i),
            "vendor_id": rng.choice([1, 2]),
            "pickup_datetime": pickup.strftime("%Y-%m-%d %H:%M:%S"),
            "dropoff_datetime": (pickup + timedelta(seconds=duration)).strftime("%Y-%m-%d %H:%M:%S"),
            "passenger_count": rng.choices([1, 2, 3, 4, 5, 6], [70, 14, 4, 2, 6, 4])[0],
            "pickup_longitude": round(plon, 6), "pickup_latitude": round(plat, 6),
            "dropoff_longitude": round(dlon, 6), "dropoff_latitude": round(dlat, 6),
            "store_and_fwd_flag": rng.choices(["N", "Y"], [99, 1])[0],
            "trip_duration": duration,
        })
    # Broken rows, one kind per cleaning rule
    bad = [dict(rows[j]) for j in range(12)]
    bad[0]["passenger_count"] = ""
    bad[2]["pickup_datetime"] = "not a date"
    bad[3]["passenger_count"] = 0
    bad[4]["trip_duration"] = 3526282
    bad[5]["trip_duration"] = 2
    bad[6]["pickup_latitude"] = 0.0
    bad[7]["dropoff_longitude"] = bad[7]["pickup_longitude"]
    bad[7]["dropoff_latitude"] = bad[7]["pickup_latitude"]
    bad[8]["vendor_id"] = 7
    bad[9]["trip_duration"] = int(bad[9]["trip_duration"]) + 500
    bad[10]["store_and_fwd_flag"] = "?"
    bad[11]["pickup_longitude"] = -73.70
    bad[11]["pickup_latitude"] = 40.90
    bad[11]["dropoff_longitude"] = -74.20
    bad[11]["dropoff_latitude"] = 40.55
    bad[11]["trip_duration"] = 120
    bad[11]["dropoff_datetime"] = (datetime.strptime(bad[11]["pickup_datetime"], "%Y-%m-%d %H:%M:%S") + timedelta(seconds=120)).strftime("%Y-%m-%d %H:%M:%S")
    for k, row in enumerate(bad):
        row["id"] = "bad{:03d}".format(k)
    bad[1] = dict(rows[1])  # exact duplicate id
    return rows + bad


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=20000)
    parser.add_argument("--out", default="data/raw/sample.csv")
    args = parser.parse_args()
    data = make_rows(args.rows)
    with open(args.out, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)
    print("wrote {} rows to {}".format(len(data), args.out))
