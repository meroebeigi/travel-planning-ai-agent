"""Accommodation recommendation module."""

from shared.models import (
    TripPreferences,
    ModuleResult,
    Candidate,
)


def recommend(preferences: TripPreferences) -> ModuleResult:
    accommodation = preferences.accommodation

    recommendations = []

    area = accommodation.preferred_area or "central Copenhagen"

    if "hotel" in accommodation.types:
        recommendations.append(
            Candidate(
                id="hotel-1",
                name="Scandic Spectrum",
                address=area,
                currency=preferences.budget.currency,
                explanation="Well-rated hotel matching accommodation preferences."
            )
        )

    if "hostel" in accommodation.types:
        recommendations.append(
            Candidate(
                id="hostel-1",
                name="Steel House Copenhagen",
                address=area,
                currency=preferences.budget.currency,
                explanation="Popular hostel option for budget-conscious travelers."
            )
        )

    if "apartment" in accommodation.types:
        recommendations.append(
            Candidate(
                id="apartment-1",
                name="Copenhagen Serviced Apartment",
                address=area,
                currency=preferences.budget.currency,
                explanation="Apartment-style accommodation suitable for longer stays."
            )
        )

    if not recommendations:
        recommendations.append(
            Candidate(
                id="general-1",
                name="Accommodation Match",
                address=area,
                currency=preferences.budget.currency,
                explanation="General accommodation recommendation based on trip preferences."
            )
        )

    return ModuleResult(
        agent="accommodation",
        status="partial",
        recommendations=recommendations,
        warnings=[
            "Provider integration not implemented. Recommendations are prototype examples."
        ],
    )
