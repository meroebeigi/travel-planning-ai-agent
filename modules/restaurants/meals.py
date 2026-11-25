"""Meal-category suggestions, not a day-by-day schedule."""
MEALS = ("breakfast", "lunch", "dinner", "snacks")
from shared.models import TripPreferences

def budget_fit(candidate, meal, preferences=None):
    """Compare provider venue range with per-person meal preferences, never invent FX."""
    if preferences is None:
        return "not_set", "No per-person meal budget set.", False
    p = preferences
    budget = p.food.meal_budgets.get(meal)
    price = candidate.price_range
    if price is None or price.currency != p.budget.currency:
        reason = "Numeric price range unavailable." if price is None else "Price range uses a different currency; conversion is not available."
        return "unknown", reason, bool(budget and budget.strict_maximum)
    party = p.travelers.adults + p.travelers.children
    ceiling = min(v for v in (p.budget.total, p.budget.food_limit) if v is not None)
    if price.minimum * party > ceiling:
        return "above_budget", "Minimum party estimate exceeds the whole-trip food or total budget.", True
    if not budget:
        return "not_set", "No per-person budget set for this meal.", False
    if price.minimum > budget.maximum:
        return "above_budget", "Restaurant minimum exceeds your meal maximum.", True
    if price.maximum is None or price.maximum > budget.maximum:
        return "overlap", "May fit: only part of the general venue range is within your maximum. Check the menu.", budget.strict_maximum
    if price.maximum <= budget.minimum:
        return "cheaper", "Cheaper option: the venue range is at or below your preferred minimum.", False
    if price.minimum < budget.minimum:
        return "below_maximum", "Within your maximum; includes cheaper options below your preferred minimum.", False
    return "in_range", "Venue estimate is within your preferred range. Confirm meal-specific menu prices.", False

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

def group_meals(result, *, preferences=None, include_snacks=True, limit=5):
    if isinstance(preferences, dict):
        preferences = TripPreferences.model_validate(preferences)
    groups = {}
    for meal in MEALS:
        if meal == "snacks" and not include_snacks:
            continue
        items = []
        for candidate in result.recommendations:
            fit = suitability(candidate, meal)
            if fit:
                budget_status, budget_reason, excluded = budget_fit(candidate, meal, preferences)
                if excluded:
                    continue
                status, reason = fit
                items.append({"restaurant": candidate.model_dump(mode="json"),
                              "budget_fit": budget_status, "budget_reason": budget_reason,
                              "party_size": preferences.travelers.adults + preferences.travelers.children if preferences else None,
                              "meal_suitability": status, "meal_reason": reason})
        # Prefer explicit service tags, retain deterministic recommendation order within ties.
        priority = {"in_range":0,"below_maximum":1,"cheaper":1,"overlap":2,"not_set":3,"unknown":4}
        items.sort(key=lambda item: (priority[item["budget_fit"]], item["meal_suitability"] != "community_reported"))
        groups[meal] = {"options": items[:limit],
                        "message": "Confirm hours, menu, price and dietary requirements before visiting." if items else
                        "No matching live options found for this meal type. Try another area or confirm service directly."}
    return groups
