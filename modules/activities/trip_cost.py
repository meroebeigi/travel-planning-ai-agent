"""Build the group trip estimate from scheduled items and saved trip preferences."""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from html import escape


def trip_cost_summary(itinerary, saved=None, selected_hotel=None):
    saved = saved or {}
    budget = saved.get("budget", {})
    currency = budget.get("currency") or itinerary.currency
    travelers = saved.get("travelers", {})
    party = travelers.get("adults", 0) + travelers.get("children", 0)
    meal_budgets = saved.get("food", {}).get("meal_budgets", {})
    low = high = fixed = Decimal(0)
    covered = False
    notes = []
    missing = set()
    free = []
    tickets = []

    for day in itinerary.days:
        for item in day.items:
            kind = item.item_type.value
            if kind not in {"activity", "meal", "transport"}:
                continue
            if kind == "transport" and (item.transport_mode or "").lower() in {"walk", "walking", "on foot"}:
                continue
            lo, hi = item.estimated_cost_total_minimum, item.estimated_cost_total_maximum
            if lo is None and hi is None:
                lo = hi = item.estimated_cost_total
            if lo is None and hi is None and party:
                unit_lo = item.estimated_cost_per_person_minimum
                unit_hi = item.estimated_cost_per_person_maximum
                if unit_lo is None and unit_hi is None:
                    unit_lo = unit_hi = item.estimated_cost_per_person
                lo = unit_lo * party if unit_lo is not None else None
                hi = unit_hi * party if unit_hi is not None else None
            if item.currency != currency and (lo, hi) != (0, 0):
                lo = hi = None
            if kind == "meal" and (lo is None or hi is None) and item.meal_details and party:
                key = item.meal_details.meal_type
                bounds = meal_budgets.get("snacks" if key == "snack" else key) or {}
                if bounds.get("minimum") is not None and bounds.get("maximum") is not None:
                    lo = Decimal(str(bounds["minimum"])) * party
                    hi = Decimal(str(bounds["maximum"])) * party
                    notes.append("Meals without prices use your per-person meal budget ranges.")
            if lo is None or hi is None or hi < lo:
                if kind == "activity":
                    tickets.append(item.title)
                else:
                    missing.add("local transport fares" if kind == "transport" else "meal prices")
                continue
            covered = True
            low += Decimal(str(lo))
            high += Decimal(str(hi))
            if kind == "activity" and hi == 0:
                free.append(item.title)

    stay = saved.get("accommodation", {})
    hotel_estimate = (selected_hotel or {}).get("estimated_party_cost")
    if hotel_estimate is not None and selected_hotel.get("currency") == currency and not stay.get("already_booked"):
        low += Decimal(str(hotel_estimate))
        high += Decimal(str(hotel_estimate))
        covered = True
    else:
        hotel_estimate = None
    for needed, value, label in [
        (stay.get("needed") and hotel_estimate is None, stay.get("booked_total_cost"), "accommodation"),
        (budget.get("includes_destination_travel"), saved.get("trip", {}).get("destination_travel_total_cost"), "travel to and from the destination"),
    ]:
        if needed:
            if value is None:
                missing.add(label)
            else:
                fixed += Decimal(str(value))
                covered = True
    if not saved:
        missing.add("trip preferences and booking costs")
    if free:
        notes.append("Listed as free: " + ", ".join(dict.fromkeys(free)) + ".")
    if tickets:
        notes.append("Confirm exact admission ticket prices for " + ", ".join(dict.fromkeys(tickets)) + ". Some venues may offer free entry.")
    if missing:
        notes.append("Still to price: " + ", ".join(sorted(missing)) + ".")
    total = "Awaiting prices"
    if covered:
        lower = (fixed + low * Decimal("0.90")).to_integral_value(rounding=ROUND_FLOOR)
        upper = (fixed + high * Decimal("1.10")).to_integral_value(rounding=ROUND_CEILING)
        total = f"{currency or ''} {lower:,}–{upper:,}" if lower != upper else f"{currency or ''} {upper:,}"
        notes.insert(0, ("Partial estimate for priced items. " if missing or tickets else "") +
                     "Includes ±10% on estimates. Entered booking costs are counted at face value.")
    return ["Estimated total trip cost · whole group", total, *dict.fromkeys(notes)]


def trip_cost_card(itinerary, saved=None, selected_hotel=None):
    title, total, *notes = trip_cost_summary(itinerary, saved, selected_hotel)
    details = "".join(f'<p class="cost-note">{escape(note)}</p>' for note in notes)
    return f'<div class="activities-cost"><strong>{title}</strong><p>{escape(total)}</p>{details}</div>'
