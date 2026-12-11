"""Accommodation recommendation module."""

from shared.models import (
    TripPreferences,
    ModuleResult,
    Candidate,
)


def recommend(preferences: TripPreferences) -> ModuleResult:
    accommodation = preferences.accommodation
    currency = preferences.budget.currency

    # Skip accommodation search if not needed
    if not accommodation.needed:
        return ModuleResult(
            agent="accommodation",
            status="ok",
            warnings=["Accommodation not required for this trip."],
        )

    # Use existing booking if already booked
    if accommodation.already_booked:
        return ModuleResult(
            agent="accommodation",
            status="ok",
            recommendations=[
                Candidate(
                    id="booked-stay",
                    name=accommodation.name or "Booked Accommodation",
                    address=accommodation.address,
                    estimated_party_cost=accommodation.booked_total_cost,
                    currency=currency,
                    explanation=(
                        f"Traveler already has accommodation booked from "
                        f"{accommodation.check_in_date} to "
                        f"{accommodation.check_out_date}."
                    ),
                )
            ],
        )

    return ModuleResult(agent="accommodation", status="partial",
                        warnings=["Use the accommodation search for live property recommendations."])
