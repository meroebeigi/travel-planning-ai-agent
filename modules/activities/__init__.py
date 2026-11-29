"""Adapt Luiza's activity research to the shared trip result contract."""
from openai import APIError
from pydantic import ValidationError

from shared.models import Candidate, ModuleResult, TripPreferences
from .research import ResearchConfigurationError, search_activities


def recommend(preferences: TripPreferences) -> ModuleResult:
    destination = preferences.destination
    saved = preferences.model_dump(mode="json")
    criteria = {
        "arrival_at": saved["trip"]["arrival_at"],
        "departure_at": saved["trip"]["departure_at"],
        "children": preferences.travelers.children,
        "interests": saved["interests"],
        "travel_style": saved["travel_style"],
    }
    try:
        activities = search_activities(f"{destination.city}, {destination.country}", criteria)
    except ResearchConfigurationError as error:
        return ModuleResult(agent="activities", status="partial", warnings=[str(error)])
    except (APIError, ValidationError):
        return ModuleResult(
            agent="activities",
            status="error",
            warnings=["DeepSeek activity search failed. Check your API key, model access, or connection and try again."],
        )

    recommendations = [
        Candidate(
            id=activity.id,
            name=activity.name,
            address=activity.address or activity.location or destination.city,
            source_url=activity.source_url,
            currency=preferences.budget.currency,
            explanation=" ".join([activity.description, *activity.special_notes]),
        )
        for activity in activities
    ]
    return ModuleResult(
        agent="activities",
        status="ok" if recommendations else "partial",
        recommendations=recommendations,
        warnings=[] if recommendations else ["DeepSeek found no activities with a verified search source."],
    )
