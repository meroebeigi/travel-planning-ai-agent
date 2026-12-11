
from datetime import time
from math import radians, sin, cos, sqrt, atan2
import json
import logging

from modules.activities.schemas import (
    DayOutline,
    DayPlan,
    Itinerary,
    ItineraryItemType,
    ItineraryPlanningInput,
    ItineraryOutline,
    Preference,
    TripPreferences,
    RecommendedRestaurant,
    RestaurantPreference,
    _validate_schedule_overlaps,
)

logger = logging.getLogger(__name__)

def _calculate_distance_km(lat1, lon1, lat2, lon2):
    """Calculate the straight-line distance between two coordinates."""

    earth_radius_km = 6371.0

    lat1, lon1, lat2, lon2 = map(
        radians,
        [lat1, lon1, lat2, lon2],
    )

    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1

    a = (
        sin(delta_lat / 2) ** 2
        + cos(lat1) * cos(lat2)
        * sin(delta_lon / 2) ** 2
    )

    return 2 * earth_radius_km * atan2(
        sqrt(a),
        sqrt(1 - a),
    )

def _restaurant_serves_meal(restaurant, meal_type):
    """Check whether a restaurant serves the requested meal type."""

    return meal_type in restaurant.meal_services

def _restaurant_is_open(restaurant, meal_date, meal_time):
    """Check opening hours for the weekday and time of a planned meal."""

    if not restaurant.opening_hours:
        return True

    try:
        opening_hours = json.loads(restaurant.opening_hours)
    except (TypeError, json.JSONDecodeError):
        return True

    weekday_hours = opening_hours.get(str(meal_date.weekday()))

    if not weekday_hours:
        return False

    for interval in weekday_hours:
        try:
            opening = time.fromisoformat(interval[0])
            closing = time.fromisoformat(interval[1])
        except (ValueError, TypeError, IndexError):
            continue

        if opening <= closing:
            if opening <= meal_time < closing:
                return True
        else:
            # Opening interval crosses midnight.
            if meal_time >= opening or meal_time < closing:
                return True

    return False

def _find_adjacent_activities(day, meal_item):
    """Find the closest activity before and after a meal in itinerary order."""

    meal_index = day.items.index(meal_item)

    previous_activity = next(
        (
            item
            for item in reversed(day.items[:meal_index])
            if item.item_type == ItineraryItemType.ACTIVITY
        ),
        None,
    )

    next_activity = next(
        (
            item
            for item in day.items[meal_index + 1:]
            if item.item_type == ItineraryItemType.ACTIVITY
        ),
        None,
    )

    return previous_activity, next_activity

def _restaurant_distance_km(restaurant, day, meal_item):
    """Return the shortest distance to the adjacent activities."""

    if (
        restaurant.latitude is None
        or restaurant.longitude is None
    ):
        return None

    previous_activity, next_activity = _find_adjacent_activities(
        day,
        meal_item,
    )

    distances = []

    # Distance to the end location of the previous activity.
    if (
        previous_activity is not None
        and previous_activity.latitude is not None
        and previous_activity.longitude is not None
    ):
        distances.append(
            _calculate_distance_km(
                restaurant.latitude,
                restaurant.longitude,
                previous_activity.latitude,
                previous_activity.longitude,
            )
        )

    # Distance to the start location of the next activity.
    if (
        next_activity is not None
        and next_activity.latitude is not None
        and next_activity.longitude is not None
    ):
        distances.append(
            _calculate_distance_km(
                restaurant.latitude,
                restaurant.longitude,
                next_activity.latitude,
                next_activity.longitude,
            )
        )

    return min(distances) if distances else None

def _restaurant_preference_rank(restaurant):
    """Return the priority rank of a restaurant preference."""

    if restaurant.preference == RestaurantPreference.WANT_TO_VISIT:
        return 0

    if restaurant.preference == RestaurantPreference.MAYBE:
        return 1

    return 2

def _get_eligible_restaurants(restaurants, meal_item, meal_date):
    """Filter restaurants by preference, meal service, and opening hours."""

    eligible = []

    for recommended in restaurants:
        if recommended.preference == RestaurantPreference.NOT_INTERESTED:
            continue

        restaurant = recommended.restaurant
        meal_type = meal_item.meal_details.meal_type

        logger.info(
            "Checking restaurant=%s, meal=%s, services=%s, preference=%s",
            restaurant.name,
            meal_type,
            recommended.meal_services,
            recommended.preference,
        )

        if not _restaurant_serves_meal(recommended, meal_type):
            continue

        if not _restaurant_is_open(
            restaurant,
            meal_date,
            meal_item.start_time,
        ):
            continue

        eligible.append(recommended)

    return sorted(
        eligible,
        key=_restaurant_preference_rank,
    )

def _restaurant_selection_rank(recommended, usage_counts, day, meal_item):
    """Rank restaurants by preference, usage count, and proximity."""

    restaurant = recommended.restaurant

    distance = _restaurant_distance_km(
        restaurant,
        day,
        meal_item,
    )

    return (
        _restaurant_preference_rank(recommended),
        usage_counts.get(recommended.id, 0),
        distance if distance is not None else float("inf"),
    )

def _select_restaurant(
    restaurants,
    day,
    meal_item,
    usage_counts,
):
    """Select the best restaurant within 3 km of the nearest activity."""

    MAX_RESTAURANT_DISTANCE_KM = 3.0

    if meal_item.start_time is None:
        return None

    eligible = _get_eligible_restaurants(
        restaurants,
        meal_item,
        day.date,
    )

    if not eligible:
        return None

    # Keep only restaurants within the maximum distance.
    nearby = []

    for recommended in eligible:
        distance = _restaurant_distance_km(
            recommended.restaurant,
            day,
            meal_item,
        )

        if distance is not None and distance <= MAX_RESTAURANT_DISTANCE_KM:
            nearby.append(recommended)

    if not nearby:
        logger.info(
            "No restaurant assigned: no eligible restaurant within %.1f km.",
            MAX_RESTAURANT_DISTANCE_KM,
        )
        return None

    selected = min(
        nearby,
        key=lambda recommended: _restaurant_selection_rank(
            recommended,
            usage_counts,
            day,
            meal_item,
        ),
    )

    usage_counts[selected.id] = usage_counts.get(selected.id, 0) + 1

    return selected.restaurant

def _assign_restaurants_to_meals(itinerary, restaurants):
    """Assign recommended restaurants to every meal in the itinerary."""

    usage_counts = {}

    for day in itinerary.days:
        for item in day.items:
            if item.item_type != ItineraryItemType.MEAL:
                continue

            if item.meal_details is None:
                continue

            logger.info(
                "Meal: type=%s, date=%s, time=%s, restaurants=%d",
                item.meal_details.meal_type,
                day.date,
                item.start_time,
                len(restaurants),
            )
            selected = _select_restaurant(
                restaurants,
                day,
                item,
                usage_counts,
            )

            generic_warning = (
                "Restaurant selection is left to a later stage; "
                "no specific venue is confirmed."
            )

            # Remove only the generic LLM-generated warning.
            item.notes = [
                note
                for note in item.notes
                if generic_warning.lower() not in note.lower()
            ]

            if selected is not None:
                item.meal_details.restaurant = selected
            else:
                item.meal_details.restaurant = None

                item.notes.append(
                    "No suitable restaurant was found among your selected "
                    "recommendations within 3 km. Please choose a venue independently."
                )

    return itinerary


def _clean_meal_restaurant_notes(itinerary: Itinerary) -> None:
    """Remove generic restaurant placeholders and report when no restaurant is assigned."""

    placeholder_phrases = (
        "restaurant selection is left to a later stage",
        "no specific venue is confirmed",
        "restaurant to be selected in a separate research stage",
        "restaurant selection will happen in a separate stage",
    )

    for day in itinerary.days:
        for item in day.items:
            if (
                item.item_type != ItineraryItemType.MEAL
                or item.meal_details is None
            ):
                continue

            item.notes = [
                note
                for note in item.notes
                if not any(
                    phrase in note.casefold()
                    for phrase in placeholder_phrases
                )
            ]

            if item.meal_details.restaurant is None:
                note = (
                    "No suitable restaurant was found among your "
                    "selected recommendations for this meal."
                )

                if note not in item.notes:
                    item.notes.append(note)
