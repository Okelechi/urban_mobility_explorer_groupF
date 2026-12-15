"""Derived features computed from the raw trip columns."""
import numpy as np
import pandas as pd

from backend import config

EARTH_RADIUS_KM = 6371.0088

TIME_OF_DAY_BINS = [
    (0, 5, "late_night"),
    (6, 9, "morning_rush"),
    (10, 15, "midday"),
    (16, 19, "evening_rush"),
    (20, 23, "night"),
]


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km between two arrays of coordinates.

    The raw file has no trip distance, so this is the straight-line distance
    between pickup and dropoff: a lower bound on the real road distance.
    """
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def time_of_day(hours):
    """Map an hour (0-23) Series to a named period of the day."""
    labels = pd.Series("night", index=hours.index, dtype="object")
    for start, end, label in TIME_OF_DAY_BINS:
        labels[(hours >= start) & (hours <= end)] = label
    return labels


def zone_index(lat, lon):
    """Integer grid-cell coordinates used to group nearby points into zones."""
    cell = config.ZONE_CELL_DEG
    return (np.floor(lat / cell).astype("int64"),
            np.floor(lon / cell).astype("int64"))


def airport_name(lat, lon):
    """Return the airport name for each point, or None when not at an airport."""
    names = pd.Series(None, index=lat.index, dtype="object")
    for name, (lat_min, lat_max, lon_min, lon_max) in config.AIRPORTS.items():
        inside = lat.between(lat_min, lat_max) & lon.between(lon_min, lon_max)
        names[inside] = name
    return names


def add_features(df):
    """Add distance, speed, time and location features to a cleaned frame."""
    df["distance_km"] = haversine_km(df["pickup_latitude"], df["pickup_longitude"],
                                     df["dropoff_latitude"], df["dropoff_longitude"])
    df["avg_speed_kmh"] = df["distance_km"] / (df["trip_duration"] / 3600.0)
    df["pickup_hour"] = df["pickup_datetime"].dt.hour
    df["pickup_weekday"] = df["pickup_datetime"].dt.weekday   # 0 = Monday
    df["is_weekend"] = (df["pickup_weekday"] >= 5).astype(int)
    df["time_of_day"] = time_of_day(df["pickup_hour"])
    df["pickup_airport"] = airport_name(df["pickup_latitude"], df["pickup_longitude"])
    df["dropoff_airport"] = airport_name(df["dropoff_latitude"], df["dropoff_longitude"])
    df["is_airport_trip"] = (df["pickup_airport"].notna()
                             | df["dropoff_airport"].notna()).astype(int)
    return df
