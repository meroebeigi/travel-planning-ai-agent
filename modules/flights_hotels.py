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

    area = accommodation.preferred_area or preferences.destination.city

    travelers = (
        preferences.travelers.adults
        + preferences.travelers.children
    )

    recommendations = []

    if "hotel" in accommodation.types:
        recommendations.append(
            Candidate(
                id="hotel-1",
                name="Example Hotel",
                address=area,
                estimated_party_cost=None,
                source_url=None,
                currency=currency,
                explanation=(
                    f"Prototype hotel recommendation for {travelers} traveler(s), "
                    f"{accommodation.rooms} room(s), staying from "
                    f"{accommodation.check_in_date} to "
                    f"{accommodation.check_out_date}. "
                    f"Maximum nightly budget: "
                    f"{accommodation.max_price_per_night} {currency}."
                ),
            )
        )

    if "hostel" in accommodation.types:
        recommendations.append(
            Candidate(
                id="hostel-1",
                name="Example Hostel",
                address=area,
                estimated_party_cost=None,
                source_url=None,
                currency=currency,
                explanation=(
                    "Prototype hostel recommendation matching accommodation preferences."
                ),
            )
        )

    if "apartment" in accommodation.types:
        recommendations.append(
            Candidate(
                id="apartment-1",
                name="Example Apartment",
                address=area,
                estimated_party_cost=None,
                source_url=None,
                currency=currency,
                explanation=(
                    "Prototype apartment recommendation matching accommodation preferences."
                ),
            )
        )

    return ModuleResult(
        agent="accommodation",
        status="partial",
        recommendations=recommendations,
        warnings=[
            "Provider integration not implemented. Estimated costs and source URLs are unavailable because recommendations are prototype examples."
        ],
    )
