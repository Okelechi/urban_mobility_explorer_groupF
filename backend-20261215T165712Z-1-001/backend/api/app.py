"""Flask API for the Urban Mobility Data Explorer; also serves the dashboard.

Run from the project root:
    python -m backend.api.app        (then open http://127.0.0.1:5000)
"""
import json
import math
from collections import OrderedDict
import os
import sqlite3

from flask import Flask, g, jsonify, request, send_from_directory

from backend import config
from backend.algorithms import iqr_bounds, merge_sort, percentile, top_k
from backend.api.filters import FilterError, build_where

app = Flask(__name__, static_folder=None)

SORTABLE = {
    "pickup_datetime", "trip_duration_s", "distance_km", "avg_speed_kmh",
    "passenger_count", "pickup_hour",
}
MAX_PAGE_SIZE = 100
SPEED_SAMPLE_LIMIT = 200000
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def db():
    """One read-only SQLite connection per request."""
    if "db" not in g:
        if not os.path.exists(config.DB_PATH):
            raise FileNotFoundError("Database not found. Run the data setup first "
                                    "(see README).")
        uri = "file:{}?mode=ro".format(config.DB_PATH.replace("\\", "/"))
        g.db = sqlite3.connect(uri, uri=True)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA mmap_size = 536870912")
        g.db.execute("PRAGMA cache_size = -131072")
    return g.db


@app.teardown_appcontext
def close_db(_error):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


_cache = OrderedDict()
CACHE_SIZE = 256


@app.before_request
def serve_from_cache():
    """Return a stored response for a repeated API request (data is read-only)."""
    if request.path.startswith("/api/"):
        hit = _cache.get(request.full_path)
        if hit is not None:
            _cache.move_to_end(request.full_path)
            return app.response_class(hit, mimetype="application/json")
    return None


@app.after_request
def store_in_cache(response):
    if (request.path.startswith("/api/") and response.status_code == 200
            and request.full_path not in _cache):
        _cache[request.full_path] = response.get_data()
        if len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    return response


@app.errorhandler(FilterError)
def bad_filter(error):
    return jsonify(error=str(error)), 400


@app.errorhandler(FileNotFoundError)
def no_database(error):
    return jsonify(error=str(error)), 503


def query(sql, params=()):
    return [dict(row) for row in db().execute(sql, params).fetchall()]


def where():
    return build_where(request.args)


def int_arg(name, default, low, high):
    """Read an integer query argument and clamp it to [low, high]."""
    try:
        value = int(request.args.get(name, default))
    except ValueError:
        raise FilterError("{} must be a whole number".format(name))
    return min(high, max(low, value))


# ---------- Frontend ----------

@app.route("/")
def index():
    return send_from_directory(config.FRONTEND_DIR, "index.html")


@app.route("/<path:path>")
def static_files(path):
    return send_from_directory(config.FRONTEND_DIR, path)


# ---------- Summary and trips ----------

@app.route("/api/summary")
def summary():
    clause, params = where()
    row = query("""
        SELECT COUNT(*)                         AS trips,
               ROUND(AVG(trip_duration_s) / 60.0, 1) AS avg_duration_min,
               ROUND(AVG(distance_km), 2)       AS avg_distance_km,
               ROUND(AVG(avg_speed_kmh), 1)     AS avg_speed_kmh,
               ROUND(AVG(passenger_count), 2)   AS avg_passengers,
               ROUND(100.0 * AVG(is_airport_trip), 1) AS airport_share_pct,
               SUM(is_suspicious)               AS suspicious_trips,
               MIN(pickup_datetime)             AS first_pickup,
               MAX(pickup_datetime)             AS last_pickup
        FROM trips t {}""".format(clause), params)[0]
    return jsonify(row)


@app.route("/api/trips")
def trips():
    clause, params = where()
    sort = request.args.get("sort", "pickup_datetime")
    if sort not in SORTABLE:
        raise FilterError("cannot sort by {}".format(sort))
    order = "ASC" if request.args.get("order", "desc").lower() == "asc" else "DESC"
    page = int_arg("page", 1, 1, 10 ** 9)
    size = int_arg("page_size", 25, 1, MAX_PAGE_SIZE)
    total = query("SELECT COUNT(*) AS n FROM trips t {}".format(clause), params)[0]["n"]
    rows = query("""
        SELECT trip_id, pickup_datetime, dropoff_datetime, passenger_count,
               trip_duration_s, distance_km, avg_speed_kmh, time_period,
               is_airport_trip, is_suspicious
        FROM trips t {} ORDER BY {} {}, trip_id LIMIT ? OFFSET ?""".format(
        clause, sort, order), params + [size, (page - 1) * size])
    return jsonify(total=total, page=page, page_size=size,
                   pages=max(1, math.ceil(total / size)), trips=rows)


@app.route("/api/trips/<trip_id>")
def trip_detail(trip_id):
    rows = query("""
        SELECT t.*, v.name AS vendor_name, p.label AS time_period_label,
               pz.airport AS pickup_airport, dz.airport AS dropoff_airport,
               ROUND(t.trip_duration_s / 60.0, 1) AS duration_min
        FROM trips t
        JOIN vendors v ON v.vendor_id = t.vendor_id
        JOIN time_periods p ON p.period_code = t.time_period
        JOIN zones pz ON pz.zone_id = t.pickup_zone_id
        JOIN zones dz ON dz.zone_id = t.dropoff_zone_id
        WHERE t.trip_id = ?""", (trip_id,))
    if not rows:
        return jsonify(error="trip not found"), 404
    trip = rows[0]
    # How this trip compares with others in the same hour
    peers = query("""SELECT ROUND(AVG(avg_speed_kmh), 1) AS speed,
                            ROUND(AVG(trip_duration_s) / 60.0, 1) AS duration
                     FROM trips WHERE pickup_hour = ?""", (trip["pickup_hour"],))[0]
    trip["hour_avg_speed_kmh"] = peers["speed"]
    trip["hour_avg_duration_min"] = peers["duration"]
    return jsonify(trip)


# ---------- Aggregates for charts ----------

@app.route("/api/stats/hourly")
def hourly():
    clause, params = where()
    rows = query("""
        SELECT pickup_hour AS hour, COUNT(*) AS trips,
               ROUND(AVG(avg_speed_kmh), 2) AS avg_speed_kmh,
               ROUND(AVG(trip_duration_s) / 60.0, 2) AS avg_duration_min
        FROM trips t {} GROUP BY pickup_hour ORDER BY pickup_hour""".format(clause),
        params)
    by_hour = {row["hour"]: row for row in rows}
    filled = [by_hour.get(h, {"hour": h, "trips": 0, "avg_speed_kmh": None,
                              "avg_duration_min": None}) for h in range(24)]
    return jsonify(filled)


@app.route("/api/stats/weekly-heatmap")
def weekly_heatmap():
    clause, params = where()
    rows = query("""
        SELECT pickup_weekday AS weekday, pickup_hour AS hour, COUNT(*) AS trips,
               ROUND(AVG(avg_speed_kmh), 1) AS avg_speed_kmh
        FROM trips t {} GROUP BY pickup_weekday, pickup_hour""".format(clause), params)
    return jsonify(weekdays=WEEKDAYS, cells=rows)


@app.route("/api/stats/distance-histogram")
def distance_histogram():
    clause, params = where()
    edges = [0, 1, 2, 3, 4, 5, 7.5, 10, 15, 20, 30]
    cases = " ".join("WHEN distance_km < {} THEN {}".format(edges[i + 1], i)
                     for i in range(len(edges) - 1))
    rows = query("""
        SELECT CASE {} ELSE {} END AS bucket, COUNT(*) AS trips,
               ROUND(AVG(trip_duration_s) / 60.0, 1) AS avg_duration_min
        FROM trips t {} GROUP BY bucket""".format(cases, len(edges) - 1, clause), params)
    by_bucket = {row["bucket"]: row for row in rows}
    labels = ["{}-{} km".format(edges[i], edges[i + 1]) for i in range(len(edges) - 1)]
    labels.append("{}+ km".format(edges[-1]))
    return jsonify([{"label": label,
                     "trips": by_bucket.get(i, {}).get("trips", 0),
                     "avg_duration_min": by_bucket.get(i, {}).get("avg_duration_min")}
                    for i, label in enumerate(labels)])


@app.route("/api/stats/speed-spread")
def speed_spread():
    """Median and quartiles of speed per period, computed with our quickselect.

    For very large selections we take every n-th matching row (a systematic
    sample of at most SPEED_SAMPLE_LIMIT rows) to keep the response fast.
    """
    clause, params = where()
    total = query("SELECT COUNT(*) AS n FROM trips t {}".format(clause), params)[0]["n"]
    stride = max(1, math.ceil(total / SPEED_SAMPLE_LIMIT))
    sample_clause = clause + (" AND " if clause else "WHERE ") + "t.rowid % ? = 0"
    rows = db().execute(
        "SELECT time_period, avg_speed_kmh FROM trips t {}".format(sample_clause),
        params + [stride]).fetchall()
    groups = {}
    for period, speed in rows:
        groups.setdefault(period, []).append(speed)
    order = ["late_night", "morning_rush", "midday", "evening_rush", "night"]
    result = []
    for period in order:
        speeds = groups.get(period)
        if not speeds:
            continue
        q1, q3, _low, high = iqr_bounds(speeds, 1.5)
        result.append({
            "time_period": period, "sample_size": len(speeds),
            "p10": round(percentile(speeds, 10), 1), "q1": round(q1, 1),
            "median": round(percentile(speeds, 50), 1), "q3": round(q3, 1),
            "p90": round(percentile(speeds, 90), 1),
            "fast_outliers": sum(1 for s in speeds if s > high),
        })
    return jsonify(sampled_every=stride, periods=result)


# ---------- Rankings (custom heap top-k) ----------

@app.route("/api/zones/top")
def top_zones():
    """Busiest pickup (or dropoff) zones, ranked with our own heap."""
    clause, params = where()
    side = request.args.get("side", "pickup")
    if side not in ("pickup", "dropoff"):
        raise FilterError("side must be pickup or dropoff")
    k = int_arg("k", 15, 1, 50)
    column = "{}_zone_id".format(side)
    groups = query("""
        SELECT z.zone_id, z.center_lat, z.center_lon, z.airport,
               COUNT(*) AS trips, ROUND(AVG(t.avg_speed_kmh), 1) AS avg_speed_kmh,
               ROUND(AVG(t.distance_km), 2) AS avg_distance_km
        FROM trips t JOIN zones z ON z.zone_id = t.{}
        {} GROUP BY z.zone_id""".format(column, clause), params)
    return jsonify(side=side, zones_considered=len(groups),
                   zones=top_k(groups, k, key=lambda z: z["trips"]))


@app.route("/api/routes/top")
def top_routes():
    """Most frequent zone-to-zone routes, ranked with our own heap."""
    clause, params = where()
    k = int_arg("k", 10, 1, 50)
    extra = (" AND " if clause else "WHERE ") + "t.pickup_zone_id != t.dropoff_zone_id"
    groups = query("""
        SELECT t.pickup_zone_id, t.dropoff_zone_id, COUNT(*) AS trips,
               ROUND(AVG(t.trip_duration_s) / 60.0, 1) AS avg_duration_min,
               ROUND(AVG(t.avg_speed_kmh), 1) AS avg_speed_kmh,
               ROUND(AVG(t.distance_km), 2) AS avg_distance_km
        FROM trips t {}{} GROUP BY t.pickup_zone_id, t.dropoff_zone_id""".format(
        clause, extra), params)
    best = top_k(groups, k, key=lambda r: r["trips"])
    zone_ids = set()
    for route in best:
        zone_ids.update((route["pickup_zone_id"], route["dropoff_zone_id"]))
    zones = {}
    if zone_ids:
        marks = ",".join("?" * len(zone_ids))
        for z in query("SELECT * FROM zones WHERE zone_id IN ({})".format(marks),
                       list(zone_ids)):
            zones[z["zone_id"]] = z
    for route in best:
        route["pickup"] = zones[route["pickup_zone_id"]]
        route["dropoff"] = zones[route["dropoff_zone_id"]]
    return jsonify(routes_considered=len(groups), routes=best)


@app.route("/api/zones/slowest")
def slowest_zones():
    """Pickup zones with the lowest average speed (at least min_trips trips).

    Uses top_k on the negative speed, so the heap keeps the k slowest zones.
    """
    clause, params = where()
    k = int_arg("k", 10, 1, 50)
    min_trips = int_arg("min_trips", 50, 1, 1000000)
    groups = query("""
        SELECT z.zone_id, z.center_lat, z.center_lon, z.airport, COUNT(*) AS trips,
               ROUND(AVG(t.avg_speed_kmh), 1) AS avg_speed_kmh
        FROM trips t JOIN zones z ON z.zone_id = t.pickup_zone_id
        {} GROUP BY z.zone_id HAVING COUNT(*) >= ?""".format(clause),
        params + [min_trips])
    slowest = top_k(groups, k, key=lambda z: -z["avg_speed_kmh"])
    return jsonify(zones=slowest)


# ---------- Data quality ----------

@app.route("/api/data-quality")
def data_quality():
    stats = {row["stat_key"]: json.loads(row["stat_value"])
             for row in query("SELECT * FROM cleaning_stats")}
    reasons = query("SELECT reason, COUNT(*) AS rows FROM excluded_records "
                    "GROUP BY reason")
    stats["excluded_by_reason"] = merge_sort(reasons, key=lambda r: r["rows"],
                                             reverse=True)
    return jsonify(stats)


@app.route("/api/meta")
def meta():
    row = query("SELECT MIN(pickup_datetime) AS first, MAX(pickup_datetime) AS last, "
                "COUNT(*) AS trips FROM trips")[0]
    return jsonify(first_date=(row["first"] or "")[:10],
                   last_date=(row["last"] or "")[:10], trips=row["trips"])


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
