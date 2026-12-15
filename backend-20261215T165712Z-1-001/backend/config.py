"""Central configuration: file paths and data-cleaning thresholds."""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

# The raw Kaggle file can be used as train.zip or extracted to train.csv
RAW_CANDIDATES = [
    os.path.join(DATA_DIR, "raw", "train.csv"),
    os.path.join(DATA_DIR, "raw", "train.zip"),
]
PROCESSED_CSV = os.path.join(DATA_DIR, "processed", "clean_trips.csv")
LOG_DIR = os.path.join(DATA_DIR, "logs")
EXCLUDED_LOG = os.path.join(LOG_DIR, "excluded_records.csv")
SUSPICIOUS_LOG = os.path.join(LOG_DIR, "suspicious_records.csv")
CLEANING_SUMMARY = os.path.join(LOG_DIR, "cleaning_summary.json")
DB_PATH = os.environ.get("MOBILITY_DB", os.path.join(DATA_DIR, "mobility.db"))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")

# NYC bounding box (covers the five boroughs and the three airports)
NYC_LAT_MIN, NYC_LAT_MAX = 40.49, 40.92
NYC_LON_MIN, NYC_LON_MAX = -74.27, -73.68

MIN_DURATION_S = 60            # shorter trips are almost always meter errors
MAX_DURATION_S = 6 * 3600      # longer trips are forgotten meters
MIN_DISTANCE_KM = 0.1          # pickup and dropoff at the same point
MAX_SPEED_KMH = 120            # faster than any legal road in NYC
DURATION_TOLERANCE_S = 60      # allowed gap between trip_duration and timestamps
PASSENGERS_MIN, PASSENGERS_MAX = 1, 6
VALID_VENDORS = (1, 2)

# Zones are a grid of cells about 1.1 km x 0.85 km
ZONE_CELL_DEG = 0.01

# Speed outliers kept but flagged as suspicious: outside Q1/Q3 -/+ k * IQR
SUSPICIOUS_IQR_FACTOR = 3.0

AIRPORTS = {
    "JFK Airport": (40.620, 40.670, -73.830, -73.745),
    "LaGuardia Airport": (40.765, 40.785, -73.890, -73.855),
    "Newark Airport": (40.670, 40.710, -74.195, -74.155),
}
