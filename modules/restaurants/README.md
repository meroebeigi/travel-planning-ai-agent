# Member 2: Restaurants and meals

Per-meal price matching: shared/models.py defines MealBudget and VenuePriceRange. meals.py compares the provider's general per-person range with the meal's preferences. See docs/MEAL_BUDGETS.md for schema 1.2 and strict maximum behavior.

- recommendations.py: hard constraints and deterministic ranking
- provider.py: live city discovery through Google Places
- reasoning.py: Azure selection and explanations over filtered candidates
- meals.py: breakfast, lunch, dinner and optional snack groups
- __init__.py: stable public interface for the coordinator

Shared preferences and credentials remain in shared/ because they belong to the whole project. Tests remain under tests/ for a single team test command. No fictional restaurant data is used at runtime.

Existing imports remain valid:
```python
from modules.restaurants import recommend
from modules.restaurants.reasoning import recommend_with_reasoning
result = recommend_with_reasoning(preferences, include_snacks=True)
```

Each meal group contains ranked options with source records and a meal_suitability status. Explicit Google meal-service flags are community_reported, not independently verified. Venue-type matches require_confirmation. An explicit service=no excludes that meal. Unknown opening hours, prices and dietary information stay unknown. Options may appear in multiple meal groups; the coordinator selects dates/times, deduplicates venues if desired and enforces cumulative food budgets. No daily meal schedule is generated here.

All venues come from the destination-city discovery query. Cafés, bakeries, food courts, fast-food venues and ice-cream venues are included to support meals/snacks. No local dish or menu is invented from the city's name. Sparse dietary tagging may produce empty groups; never silently relax dietary constraints.
