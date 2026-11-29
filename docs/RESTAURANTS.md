# Live restaurant discovery

Restaurant search requires `GOOGLE_PLACES_API_KEY`. See [Google Places](GOOGLE_PLACES.md) for setup, coverage and attribution.

## Use
```python
import json
from modules.restaurants import recommend
preferences = json.load(open("shared/sample_input.json"))
result = recommend(preferences)
print(result.model_dump_json(indent=2))
```

Google Places search failures return an error with no recommendations. The coordinator schedules meals and applies the cumulative food budget.

## Run tests
python -m unittest tests.test_restaurants tests.test_restaurant_provider
