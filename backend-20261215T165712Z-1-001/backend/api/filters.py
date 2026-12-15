"""Turn query-string filters into a safe SQL WHERE clause."""
import re

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_PERIODS = {"late_night", "morning_rush", "midday", "evening_rush", "night"}


class FilterError(ValueError):
    """Raised when a filter value is invalid; the API returns HTTP 400."""


def _number(args, name, cast, low=None, high=None):
    raw = args.get(name, "").strip()
    if raw == "":
        return None
    try:
        value = cast(raw)
    except ValueError:
        raise FilterError("{} must be a number".format(name))
    if (low is not None and value < low) or (high is not None and value > high):
        raise FilterError("{} must be between {} and {}".format(name, low, high))
    return value


def build_where(args, alias="t"):
    """Return (where_sql, params) for the filters present in args."""
    clauses, params = [], []
    col = (alias + ".") if alias else ""

    for name, op in (("start_date", ">="), ("end_date", "<")):
        value = args.get(name, "").strip()
        if value:
            if not DATE_RE.match(value):
                raise FilterError("{} must look like YYYY-MM-DD".format(name))
            if name == "end_date":   # inclusive end date
                clauses.append("{}pickup_datetime < date(?, '+1 day')".format(col))
            else:
                clauses.append("{}pickup_datetime >= ?".format(col))
            params.append(value)

    hour_min = _number(args, "hour_min", int, 0, 23)
    hour_max = _number(args, "hour_max", int, 0, 23)
    if hour_min is not None:
        clauses.append("{}pickup_hour >= ?".format(col))
        params.append(hour_min)
    if hour_max is not None:
        clauses.append("{}pickup_hour <= ?".format(col))
        params.append(hour_max)

    weekday = _number(args, "weekday", int, 0, 6)
    if weekday is not None:
        clauses.append("{}pickup_weekday = ?".format(col))
        params.append(weekday)

    for name, column, op in (("min_distance", "distance_km", ">="),
                             ("max_distance", "distance_km", "<="),
                             ("min_duration", "trip_duration_s", ">="),
                             ("max_duration", "trip_duration_s", "<=")):
        value = _number(args, name, float, 0)
        if value is not None:
            if "duration" in name:
                value *= 60          # the UI sends minutes
            clauses.append("{}{} {} ?".format(col, column, op))
            params.append(value)

    passengers = _number(args, "passengers", int, 1, 6)
    if passengers is not None:
        clauses.append("{}passenger_count = ?".format(col))
        params.append(passengers)

    vendor = _number(args, "vendor", int, 1, 2)
    if vendor is not None:
        clauses.append("{}vendor_id = ?".format(col))
        params.append(vendor)

    period = args.get("time_period", "").strip()
    if period:
        if period not in TIME_PERIODS:
            raise FilterError("unknown time_period")
        clauses.append("{}time_period = ?".format(col))
        params.append(period)

    trip_type = args.get("trip_type", "").strip()
    if trip_type == "airport":
        clauses.append("{}is_airport_trip = 1".format(col))
    elif trip_type == "city":
        clauses.append("{}is_airport_trip = 0".format(col))

    if args.get("include_suspicious", "1") == "0":
        clauses.append("{}is_suspicious = 0".format(col))

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params
