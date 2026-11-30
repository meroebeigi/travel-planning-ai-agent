"""activities module. Replace the scaffold with sourced tool results."""
from shared.models import TripPreferences, ModuleResult

def recommend(preferences: TripPreferences) -> ModuleResult:
    return ModuleResult(agent="activities", status="partial", warnings=["Provider integration not implemented"])
