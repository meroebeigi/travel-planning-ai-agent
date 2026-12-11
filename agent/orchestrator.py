from shared.validation import validate_preferences, budget_warnings
from modules import flights_hotels, restaurants, activities

def plan(data: dict) -> dict:
    p = validate_preferences(data)
    results = [module.recommend(p) for module in (flights_hotels, restaurants, activities)]
    return {"trip_id": p.trip_id, "status": "prototype_incomplete", "modules": [r.model_dump(mode="json") for r in results], "warnings": budget_warnings(p)}
