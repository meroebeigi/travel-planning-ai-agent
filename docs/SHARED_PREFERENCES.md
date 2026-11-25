# Shared preferences: all three team modules

This standalone Gradio form requires no restaurant implementation, API keys or external service. The full local app imports the same conversion functions.

## Run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-form.txt
.\.venv\Scripts\python.exe preferences_form.py
```

Open http://localhost:7861. Review all four tabs, save, and copy the JSON from **Shared preferences JSON**. Editable Aarhus values are a test trip, not restaurant recommendations. Nothing is booked or searched.

## One contract

`shared/models.py` is authoritative. `shared/preferences.schema.json` is its generated JSON Schema, and `shared/sample_preferences.json` is a validated schema 1.2 example. Coordinate shared field changes through a pull request; do not independently rename fields.

```python
import json
from shared.models import TripPreferences

with open("shared/sample_preferences.json", encoding="utf-8") as file:
    preferences = TripPreferences.model_validate(json.load(file))
shared_input = preferences.model_dump(mode="json")
```

- Nariman: use `destination`, `travelers`, `trip`, `flights`, `accommodation` and `budget`.
- Meroe: use `destination`, `travelers`, `trip`, `food` and `budget`.
- Luiza: use `destination`, `travelers`, `trip`, `interests`, `travel_style` and `budget`.

Every module receives the same complete dictionary. Read the fields your part needs without asking the traveler again. Dates include the destination timezone offset. Money serializes as decimal strings to preserve precision. Unknown optional money is `null`, not zero.

`budget.total` and optional category ceilings cover the whole party and whole trip. `food.meal_budgets` contains **per-person** minimum/maximum ranges for breakfast, lunch, dinner and optionally snacks in `budget.currency`. `strict_maximum` means unknown, currency-mismatched and partly over-budget venue ranges should be excluded. Provider estimates still need confirmation.

Conditional hotel fields are cleared when not applicable. Non-flight arrival clears flight details. Child ages must match the number of children; departure must follow arrival; both meal bounds are required when either is supplied. Editing the form invalidates the saved JSON until it is validated again.

## Verify

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_shared_preferences_form
```

Session data stays local. Do not commit completed forms containing real traveler details, secrets or `.env` files.
