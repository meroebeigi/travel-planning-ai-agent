# Member 2: restaurant recommendation module

Owner: Meroe · Branch: feature/restaurants

## Run
```python
import json
from modules.restaurants import recommend
preferences = json.load(open("shared/sample_input.json"))
result = recommend(preferences)
print(result.model_dump_json(indent=2))
```

Run tests with python -m unittest tests.test_restaurants.

The same shared TripPreferences object or its dictionary is accepted. No preferences are asked again. search_restaurants(preferences) is the sample discovery adapter; recommend applies destination, optional coordinator area/radius, explicit diet, known allergen conflicts, party budget and optional meal-time filters, then ranks by cuisine match (4), affordability (up to 2), distance (up to 1) and known meal-time opening fit (1). Stable ties use id. Distances are straight-line estimates, not route times.

All fixture venues, addresses, prices, coordinates and hours are fictional. source_url and checked_at are null; data_status=fictional_sample. No live API is configured. Replace the adapter with a licensed provider and retain provenance and uncertainty; cuisine alone is never evidence of dietary or allergy safety.

The proposed meal_at must be timezone-aware and inside the trip. Opening hours use Monday=0, lists of local HH:mm intervals, overnight intervals permitted; [] means closed, null/missing weekday means unknown. Actual date exceptions and holidays need a live provider. No proposed time means hours are left for coordinator confirmation. Duration defaults to 60 minutes.

Prices are per person in the provider fixture, multiplied by adults plus children without assumed child discounts. Output estimated_meal_price and estimated_party_cost both mean a single meal for the entire party. The lowest of meal target, whole-trip food ceiling and total trip budget is an upper bound for a single candidate; the coordinator still enforces cumulative budgets. Unknown prices/currency conversions stay null and require confirmation.

Explicit diet labels must all be listed. Unknown dietary verification is marked for confirmation; absent options are excluded. Known allergen conflicts are excluded, while every other candidate requires direct confirmation when allergies are reported. No allergy-safe claim is made.

RestaurantCandidate and RestaurantResult extend the existing shared base models, preserving recommend(...).model_dump(mode="json") compatibility with the coordinator. Restaurant-specific fields are in modules/restaurants.py; shared input fields remain solely in shared/models.py.

Optional coordinator context: meal_at, meal_duration_minutes, area, origin=(lat, lon), max_distance_km. A strict radius excludes unknown coordinates. Ranked options never allocate daily meals. partial means no results or unresolved confirmation; ok requires complete candidate evidence.

Integration: review the branch pull request before merging into main.
