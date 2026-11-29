# Shared preferences: all three team modules

This standalone Gradio form requires no restaurant implementation, API keys or external service. Both the standalone form and full app build the same layout and event handlers from ui/preferences.py.

## Run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-form.txt
.\.venv\Scripts\python.exe preferences_form.py
```

Open http://localhost:7861. Review all four tabs, save, and copy the JSON from **Shared preferences JSON**. Editable Aarhus values are a test trip, not restaurant recommendations. Nothing is booked or searched.

## One contract

`ui/preferences.py` owns the only form layout, conversion and save/edit handlers. `shared/models.py` is authoritative for field names, types and conditional validation. `shared/preferences.schema.json` is its generated JSON Schema, and `shared/sample_preferences.json` is a validated schema 1.2 example. Coordinate shared field changes through a pull request; do not independently rename fields.

```python
import json
from shared.models import TripPreferences

with open("shared/sample_preferences.json", encoding="utf-8") as file:
    preferences = TripPreferences.model_validate(json.load(file))
shared_input = preferences.model_dump(mode="json")
```

- Nariman: use `destination`, `travelers`, `trip`, `accommodation` and `budget`.
- Meroe: use `destination`, `travelers`, `trip`, `food` and `budget`.
- Luiza: use `destination`, `travelers`, `trip`, `interests`, `travel_style` and `budget`.

Every module receives the same complete dictionary. Read the fields your part needs without asking the traveler again. Dates include the destination timezone offset. Money serializes as decimal strings to preserve precision. Unknown optional money is `null`, not zero.

`budget.total` and optional category ceilings cover the whole party and whole trip. `food.meal_budgets` contains **per-person** minimum/maximum ranges for breakfast, lunch, dinner and optionally snacks in `budget.currency`. `strict_maximum` means unknown, currency-mismatched and partly over-budget venue ranges should be excluded. Provider estimates still need confirmation.

Conditional hotel fields are cleared when not applicable. Child ages must match the number of children, and departure must follow arrival. Enter both meal bounds when either is supplied. Editing the form invalidates the saved JSON until it is validated again.

## Verify

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_shared_preferences_form
```

Session data stays local. Do not commit completed forms containing real traveler details, secrets or `.env` files.

## Meal budget interpretation

Each food.meal_budgets entry has a nonnegative minimum, positive maximum and strict_maximum flag. Both bounds are required together; minimum cannot exceed maximum. Leave both blank to omit a meal range.

Compare against the provider's general per-person venue range in the same currency. Prefer within-range options; cheaper options remain acceptable. Partial overlaps require confirmation and are excluded when strict_maximum is true. Missing ranges or different currencies remain unknown and are also excluded in strict mode. Provider ranges do not guarantee final meal prices.

The legacy food.preferred_meal_budget is a whole-party target used for older inputs. When per-meal ranges are present they govern meal-specific matching. Known minimum party estimates still cannot exceed the whole-trip food/total ceilings. No child discounts are assumed.

## Scope and validation

The planner supports one city per trip, with bookings and payments handled outside the app. Supported budget currencies are DKK, EUR, USD, GBP, SEK and NOK. Review the IANA timezone and enter amounts in the selected currency when changing cities. Nonexistent or ambiguous daylight-saving times are rejected. Optional hotel fields are ignored when accommodation is unnecessary. A booked stay needs a name or address.
