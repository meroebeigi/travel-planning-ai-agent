"""Meal-category suggestions, not a day-by-day schedule."""
MEALS = ("breakfast", "lunch", "dinner", "snacks")

def suitability(candidate, meal):
    tag = "snack" if meal == "snacks" else meal
    service = candidate.meal_services.get(tag, "").casefold()
    if service == "no":
        return None
    if service == "yes":
        source = "Google Maps" if candidate.data_status == "live_google_places" else "OpenStreetMap"
        return "community_reported", f"{source} lists {tag} service; confirm current service and hours."
    types = {
        "breakfast": {"cafe", "bakery"},
        "lunch": {"restaurant", "cafe", "fast_food", "food_court"},
        "dinner": {"restaurant", "fast_food", "food_court"},
        "snacks": {"cafe", "bakery", "ice_cream", "fast_food"},
    }
    if candidate.venue_type in types[meal]:
        return "requires_confirmation", f"Potential {meal} option based on venue type only; meal service, menu and hours are unverified."
    return None

def group_meals(result, *, include_snacks=True, limit=5):
    groups = {}
    for meal in MEALS:
        if meal == "snacks" and not include_snacks:
            continue
        items = []
        for candidate in result.recommendations:
            fit = suitability(candidate, meal)
            if fit:
                status, reason = fit
                items.append({"restaurant": candidate.model_dump(mode="json"),
                              "meal_suitability": status, "meal_reason": reason})
        # Prefer explicit service tags, retain deterministic recommendation order within ties.
        items.sort(key=lambda item: item["meal_suitability"] != "community_reported")
        groups[meal] = {"options": items[:limit],
                        "message": "Confirm hours, menu, price and dietary requirements before visiting." if items else
                        "No matching live options found for this meal type. Try another area or confirm service directly."}
    return groups
