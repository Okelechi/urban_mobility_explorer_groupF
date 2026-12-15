-- Urban Mobility Data Explorer: SQLite schema
-- Lookup tables (vendors, zones, time periods) keep the trips table narrow and
-- free of repeated text; trips reference them by foreign key.

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS trips;
DROP TABLE IF EXISTS excluded_records;
DROP TABLE IF EXISTS cleaning_stats;
DROP TABLE IF EXISTS zones;
DROP TABLE IF EXISTS vendors;
DROP TABLE IF EXISTS time_periods;

CREATE TABLE vendors (
    vendor_id   INTEGER PRIMARY KEY,
    name        TEXT NOT NULL
);

CREATE TABLE time_periods (
    period_code TEXT PRIMARY KEY,
    label       TEXT NOT NULL,
    start_hour  INTEGER NOT NULL CHECK (start_hour BETWEEN 0 AND 23),
    end_hour    INTEGER NOT NULL CHECK (end_hour BETWEEN 0 AND 23)
);

-- A zone is one cell of a ~1 km grid laid over the city
CREATE TABLE zones (
    zone_id     INTEGER PRIMARY KEY,
    lat_index   INTEGER NOT NULL,
    lon_index   INTEGER NOT NULL,
    center_lat  REAL NOT NULL,
    center_lon  REAL NOT NULL,
    airport     TEXT,
    UNIQUE (lat_index, lon_index)
);

CREATE TABLE trips (
    trip_id            TEXT PRIMARY KEY,
    vendor_id          INTEGER NOT NULL REFERENCES vendors (vendor_id),
    pickup_zone_id     INTEGER NOT NULL REFERENCES zones (zone_id),
    dropoff_zone_id    INTEGER NOT NULL REFERENCES zones (zone_id),
    time_period        TEXT NOT NULL REFERENCES time_periods (period_code),
    pickup_datetime    TEXT NOT NULL,
    dropoff_datetime   TEXT NOT NULL,
    passenger_count    INTEGER NOT NULL CHECK (passenger_count BETWEEN 1 AND 6),
    pickup_lat         REAL NOT NULL,
    pickup_lon         REAL NOT NULL,
    dropoff_lat        REAL NOT NULL,
    dropoff_lon        REAL NOT NULL,
    store_and_fwd      INTEGER NOT NULL CHECK (store_and_fwd IN (0, 1)),
    trip_duration_s    INTEGER NOT NULL CHECK (trip_duration_s > 0),
    distance_km        REAL NOT NULL CHECK (distance_km >= 0),
    avg_speed_kmh      REAL NOT NULL CHECK (avg_speed_kmh >= 0),
    pickup_hour        INTEGER NOT NULL CHECK (pickup_hour BETWEEN 0 AND 23),
    pickup_weekday     INTEGER NOT NULL CHECK (pickup_weekday BETWEEN 0 AND 6),
    is_weekend         INTEGER NOT NULL CHECK (is_weekend IN (0, 1)),
    is_airport_trip    INTEGER NOT NULL CHECK (is_airport_trip IN (0, 1)),
    is_suspicious      INTEGER NOT NULL CHECK (is_suspicious IN (0, 1)),
    CHECK (dropoff_datetime > pickup_datetime)
);

-- Transparency: every row dropped by the pipeline and why
CREATE TABLE excluded_records (
    record_id   TEXT,
    reason      TEXT NOT NULL
);

CREATE TABLE cleaning_stats (
    stat_key    TEXT PRIMARY KEY,
    stat_value  TEXT NOT NULL
);

-- @@INDEXES@@ (the loader runs everything below this line after the bulk insert)
-- Indexes follow the dashboard filters, groupings and sortable columns.
-- Several are "covering" (they include the averaged columns) so the chart
-- queries read only the index and never touch the main table.
CREATE INDEX idx_trips_pickup_datetime ON trips (pickup_datetime);
CREATE INDEX idx_trips_hour_cover      ON trips (pickup_hour, avg_speed_kmh, trip_duration_s);
CREATE INDEX idx_trips_week_cover      ON trips (pickup_weekday, pickup_hour, avg_speed_kmh);
CREATE INDEX idx_trips_distance        ON trips (distance_km, trip_duration_s);
CREATE INDEX idx_trips_speed           ON trips (avg_speed_kmh);
CREATE INDEX idx_trips_duration        ON trips (trip_duration_s);
CREATE INDEX idx_trips_passengers      ON trips (passenger_count);
CREATE INDEX idx_trips_pickup_cover    ON trips (pickup_zone_id, avg_speed_kmh, distance_km);
CREATE INDEX idx_trips_dropoff_cover   ON trips (dropoff_zone_id, avg_speed_kmh, distance_km);
CREATE INDEX idx_trips_route_cover     ON trips (pickup_zone_id, dropoff_zone_id,
                                                 trip_duration_s, avg_speed_kmh, distance_km);
CREATE INDEX idx_trips_time_period     ON trips (time_period, avg_speed_kmh);
CREATE INDEX idx_trips_airport         ON trips (is_airport_trip);
CREATE INDEX idx_trips_vendor          ON trips (vendor_id);

CREATE INDEX idx_excluded_reason ON excluded_records (reason);
