from datetime import datetime, time

from modules.activities.schemas import ItineraryItem, MealDetails
from modules.restaurants.main_restaurant import distance, open_for_meal


def minutes(value):
    return value.hour * 60 + value.minute


def add_requested_break(day, kind, prefs):
    """Use a free interval within the traveler's local trip window."""
    start, stop, length = (7 * 60, 11 * 60, 30) if kind == "breakfast" else (14 * 60, 18 * 60, 20)
    if day.date == prefs.arrival_date and prefs.arrival_time:
        start = max(start, minutes(prefs.arrival_time))
    if day.date == prefs.departure_date and prefs.departure_time:
        stop = min(stop, minutes(prefs.departure_time))
    for item in sorted(day.items, key=lambda item: item.start_time):
        if minutes(item.end_time) <= start:
            continue
        if start + length <= minutes(item.start_time):
            break
        start = max(start, minutes(item.end_time))
    if start + length > stop:
        return
    title = "Coffee or snack break" if kind == "snack" else "Breakfast"
    day.items.append(ItineraryItem(
        item_type="meal", title=title, description=title,
        start_time=time(*divmod(start, 60)), end_time=time(*divmod(start + length, 60)),
        meal_details=MealDetails(meal_type=kind, location_strategy="near_next_activity"),
    ))
    day.items.sort(key=lambda item: item.start_time)


def assign_meal_venues(itinerary, planning_input):
    remaining = {kind: list(venues) for kind, venues in planning_input.selected_meals.items()}
    activities = {activity.id: activity for activity in planning_input.activities}
    for day in itinerary.days:
        stops = [i for i in day.items if i.activity_id in activities]
        for kind in ("breakfast", "snack"):
            if remaining.get(kind) and not any(i.meal_details and i.meal_details.meal_type == kind for i in day.items):
                add_requested_break(day, kind, planning_input.preferences)
        for item in day.items:
            meal = item.meal_details
            if not meal:
                continue
            meal.restaurant = None
            options = remaining.get(meal.meal_type, [])
            if not options or not stops:
                continue
            def gap(stop):
                return max(0, minutes(stop.start_time) - minutes(item.end_time),
                           minutes(item.start_time) - minutes(stop.end_time))
            stop = min(stops, key=gap)
            anchor = activities[stop.activity_id]
            if anchor.latitude is None or anchor.longitude is None:
                continue
            start = datetime.combine(day.date, item.start_time)
            duration = minutes(item.end_time) - minutes(item.start_time)
            nearby = [(distance((anchor.latitude, anchor.longitude),
                                {"latitude": v.latitude, "longitude": v.longitude}), v)
                      for v in options if v.latitude is not None and v.longitude is not None
                      and open_for_meal(v.weekly_hours, start, duration) is not False]
            if nearby:
                km, venue = min(nearby, key=lambda pair: pair[0])
                if km <= 3:
                    meal.restaurant = venue
                    meal.anchor_activity_id = anchor.id
                    options.remove(venue)
    for kind, venues in remaining.items():
        for venue in venues:
            itinerary.warnings.append(
                f"Unscheduled {kind} pick: {venue.name}. No matching slot within 3 km "
                "of a verified stop and compatible with the venue's known hours."
            )
