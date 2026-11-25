"""UI conversion helpers; field validation remains in shared/models.py."""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

def entries(text):
    return [item.strip() for item in text.split(",") if item.strip()]

def amount(text, label):
    if not text.strip():
        return None
    try:
        result = Decimal(text.strip())
    except InvalidOperation as error:
        raise ValueError(f"{label}: enter a number") from error
    if not result.is_finite() or result < 0:
        raise ValueError(f"{label}: enter a finite nonnegative number")
    return result

def local_timestamp(day, clock, zone_name, label):
    if day is None or clock is None:
        raise ValueError(f"{label}: date and time are required")
    zone = ZoneInfo(zone_name)
    naive = datetime.combine(day, clock)
    candidates = []
    for fold in (0, 1):
        value = naive.replace(tzinfo=zone, fold=fold)
        if value.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None) == naive:
            if not any(c.utcoffset() == value.utcoffset() for c in candidates):
                candidates.append(value)
    if len(candidates) != 1:
        raise ValueError(f"{label}: local time is ambiguous or does not exist; select another time")
    return candidates[0].isoformat()

def collect_trip_preferences(*values):
    field_names = [
        "traveling_with_kids",
        "arrival_date",
        "arrival_time",
        "arrival_location",
        "departure_date",
        "departure_time",
        "departure_location",
        "arrival_mode",
        "departure_mode",
        "preferred_area",
        "currency",
        "activities_budget",
        "interests",
        "things_to_avoid",
        "meals_per_day",
        "travel_pace",
        "preferred_transport",
        "accessibility_needs",
        "must_visit_places",
        "additional_notes",
    ]

    return dict(zip(field_names, values))