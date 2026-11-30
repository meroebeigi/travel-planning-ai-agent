# Live restaurant discovery

Update, 12 November 2026: Google Places is now selected automatically when GOOGLE_PLACES_API_KEY is configured. See GOOGLE_PLACES.md for the active adapter, quota, attribution and verification details. The Overpass discussion below describes the optional legacy provider.

The default search_restaurants(preferences) now calls the Private.coffee Overpass API for real OpenStreetMap restaurant records. No API key is required and there is no fictional fallback.

Only destination city/country are sent. The query selects administrative areas matching local or English names within the destination country. Coverage depends on OSM area naming; unsupported/ambiguous destinations need explicit geographic resolution before production use. Up to 1000 records are requested; results are not an exhaustive directory.

Source: https://overpass.kumi.systems/
Endpoint: https://overpass.private.coffee/api/interpreter
Attribution: © OpenStreetMap contributors, https://www.openstreetmap.org/copyright
Data may lag the live map and community tags require confirmation.
Optional OVERPASS_URL can point to another HTTPS instance you are authorized to use.

## Use
```python
import json
from modules.restaurants import recommend
preferences = json.load(open("shared/sample_input.json"))
result = recommend(preferences)
print(result.model_dump_json(indent=2))
```

Result data_status is live_openstreetmap, source_url points to the OSM record, checked_at is the fetch time (not a verification of the venue), website is provided when tagged, and opening_hours_raw preserves the original OSM text. The module does not guess how to interpret complex opening hours: structured hours stay unknown until a complete parser is integrated. Prices stay null because no reliable numeric meal price is supplied. Diet tags are community_reported, never allergy assurances. Missing required dietary tags exclude a candidate. Unknown price and hours require confirmation.

Existing destination, optional area/radius, dietary, allergy, price and meal-window filters/ranking remain. Coordinator must still schedule meals and enforce cumulative budget. Area filtering uses exact addr:suburb tags; records lacking that tag cannot satisfy it.

HTTP errors/timeouts produce status=error with no recommendations. Retry manually later; do not use automatic polling. Shared public API availability is outside the application's control. Timeouts are bounded, responses size-limited, queries escaped, and incomplete Overpass responses rejected.

## Verification
14 deterministic restaurant/provider tests pass using isolated test-only fixtures and mocked HTTP. Fictional data exists only in tests/fixtures, never the runtime discovery path. A real Copenhagen smoke request from the development machine timed out; successful end-to-end live retrieval remains unverified here.

## Run tests
python -m unittest tests.test_restaurants tests.test_restaurant_provider
