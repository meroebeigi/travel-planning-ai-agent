"""Build a day-by-day draft from the traveler's chosen venues."""
from datetime import datetime, time, timedelta
import re
from zoneinfo import ZoneInfo

from shared.models import TripPreferences


MEAL_SLOTS = (
    (time(9), "breakfast"),
    (time(12, 30), "lunch"),
    (time(16), "snacks"),
    (time(19), "dinner"),
)
MORNING_ACTIVITY_TIMES = (
    (),
    (time(10, 30),),
    (time(10), time(11, 15)),
    (time(9, 45), time(10, 45), time(11, 45)),
)
AFTERNOON_ACTIVITY_TIMES = (
    (),
    (time(14, 30),),
    (time(14), time(17)),
    (time(13, 30), time(15), time(17)),
)
ACTIVITY_COUNTS = tuple(str(count) for count in range(len(MORNING_ACTIVITY_TIMES)))


def _plain(value):
    return re.sub(r"([\\`*_{}\[\]<>#|])", r"\\\1", " ".join(value.split()))


def selected_places(results, restaurant_choices, activity_ids):
    selected = restaurant_choices or {}
    meals = {
        meal: [
            item["restaurant"] for item in group["options"]
            if selected.get(meal, {}).get(item["restaurant"]["id"]) == "Want to visit"
        ]
        for meal, group in results.get("meals", {}).items()
    }
    activities = {
        item["id"]: item for item in results.get("activities", {}).get("recommendations", [])
        if item["id"] in (activity_ids or [])
    }
    return meals, activities


def build_itinerary(saved, results, restaurant_choices, activity_ids, morning_count="1", afternoon_count="1"):
    if not saved:
        return "Save your trip preferences first."
    if not results or results.get("trip_id") != saved.get("trip_id"):
        return "Search your destination before generating an itinerary."
    if str(morning_count) not in ACTIVITY_COUNTS or str(afternoon_count) not in ACTIVITY_COUNTS:
        return "Choose an activity count for each part of the day."

    trip = TripPreferences.model_validate(saved)
    zone = ZoneInfo(trip.destination.timezone)
    arrival = trip.trip.arrival_at.astimezone(zone)
    departure = trip.trip.departure_at.astimezone(zone)
    meals, activities = selected_places(results, restaurant_choices, activity_ids)
    restaurants = {(meal, venue["id"]): venue for meal, venues in meals.items() for venue in venues}
    if not restaurants and not activities:
        return "Select at least one activity or mark a restaurant **Want to visit**, then generate your itinerary."

    activity_times = MORNING_ACTIVITY_TIMES[int(morning_count)] + AFTERNOON_ACTIVITY_TIMES[int(afternoon_count)]
    slots = sorted(MEAL_SLOTS + tuple((at, "activity") for at in activity_times))
    lines = [f"## {_plain(trip.destination.city)} itinerary"]
    if trip.accommodation.already_booked:
        lines.append(f"**Stay** · {_plain(trip.accommodation.name or 'Accommodation already booked')}")
    lines.append("Times are local and suggested. Confirm opening hours, tickets, and travel time before visiting.")

    day = arrival.date()
    used_restaurants = set()
    used_activities = set()
    while day <= departure.date():
        lines.append(f"### {day:%A, %d %B %Y}")
        events = []
        if day == arrival.date():
            events.append(f"- **{arrival:%H:%M}** · Arrive at {_plain(trip.trip.arrival_location)}")
        for slot_time, kind in slots:
            moment = datetime.combine(day, slot_time, tzinfo=zone)
            if not arrival + timedelta(hours=1) <= moment <= departure - timedelta(hours=1):
                continue
            if kind == "activity":
                activity = next((item for key, item in activities.items() if key not in used_activities), None)
                if activity:
                    used_activities.add(activity["id"])
                    events.append(f"- **{moment:%H:%M}** · Visit {_plain(activity['name'])}")
                continue
            venue = next((item for item in meals.get(kind, []) if (kind, item["id"]) not in used_restaurants), None)
            if venue:
                used_restaurants.add((kind, venue["id"]))
                label = "Snack" if kind == "snacks" else kind.capitalize()
                events.append(f"- **{moment:%H:%M}** · {label} at {_plain(venue['name'])}")
        if day == departure.date():
            events.append(f"- **{departure:%H:%M}** · Depart from {_plain(trip.trip.departure_location)}")
        lines.extend(events or ["- Free day."])
        day += timedelta(days=1)

    remaining = [
        f"{venue['name']} · {'Snack' if meal == 'snacks' else meal.capitalize()}"
        for (meal, venue_id), venue in restaurants.items()
        if (meal, venue_id) not in used_restaurants
    ]
    remaining.extend(item["name"] for key, item in activities.items() if key not in used_activities)
    if remaining:
        lines.extend(["### Unscheduled picks", *[f"- {_plain(name)}" for name in remaining]])
    return "\n\n".join(lines)
