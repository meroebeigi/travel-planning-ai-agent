"""Validation entry point; field definitions live only in models.py."""
from shared.models import TripPreferences

def validate_preferences(data: dict) -> TripPreferences:
    return TripPreferences.model_validate(data)

def budget_warnings(p: TripPreferences) -> list[str]:
    warnings = []
    if p.accommodation.needed and p.accommodation.already_booked and p.accommodation.booked_total_cost is None:
        warnings.append("Booked accommodation cost is unknown")
    travel = p.flights.booked_total_cost if p.trip.arrival_mode == "flight" else p.trip.destination_travel_total_cost
    if p.budget.includes_destination_travel and travel is None:
        warnings.append("Destination travel cost is unknown")
    committed = (p.accommodation.booked_total_cost or 0) if p.accommodation.needed and p.accommodation.already_booked else 0
    if p.budget.includes_destination_travel:
        committed += travel or 0
    if committed > p.budget.total:
        warnings.append("Known committed costs exceed total budget")
    return warnings
