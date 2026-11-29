# Restaurant module

## Read the process

`modules/restaurants/main_restaurant.py` is Member 2's implementation. The order is: validate shared input → search live venues → enforce hard constraints → rank → group breakfast/lunch/dinner/snacks → explain existing options with Azure → resolve photos. ui/restaurant_results.py owns the Gradio display and visit choices.

```python
from modules.restaurants import recommend, recommend_with_reasoning
from shared.models import TripPreferences
import json

with open("shared/sample_preferences.json", encoding="utf-8") as file:
    preferences = TripPreferences.model_validate(json.load(file)).model_dump(mode="json")
result = recommend_with_reasoning(preferences, include_snacks=True, include_photos=True)
```

`recommend()` skips Azure and photo resolution. The complete helper returns restaurants, meals and ai sections. Neither function creates a timed itinerary.

## Configure credentials

Install the full requirements and set TRAVEL_ENV_FILE to your existing private environment file. Alternatively the ignored project .env.local can contain that path. Each teammate uses their own credentials/path.

```powershell
$env:TRAVEL_ENV_FILE = 'C:\path\to\your\.env'
.\.venv\Scripts\python.exe app.py
```

- Google: GOOGLE_PLACES_API_KEY. Google is selected when this key exists.
- Optional provider override: RESTAURANT_PROVIDER=google or overpass.
- Optional OpenStreetMap endpoint: OVERPASS_URL, an HTTPS interpreter; current default is https://maps.mail.ru/osm/tools/overpass/api/interpreter.
- Azure: AZURE_OPENAI_API_KEY, AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_DEPLOYMENT. Existing OPENAI_API_KEY / OPENAI_ENDPOINT aliases also work.
- Direct OpenAI: OPENAI_API_KEY and OPENAI_MODEL, with no Azure endpoint.

The key is never exposed in browser URLs or prompts. Restrict Google access to Places API (New) and the server's outbound IP. If the network/IP changes, update that restriction. Billing, enabled APIs and quotas must permit the requests. Do not remove restrictions to work around errors. Search/photo/model calls can incur charges.

## Discovery, constraints and ranking

Google requests restaurant, cafe and bakery categories, up to ten records per category, deduplicated by place ID. Only destination city/country/category go to Google. There is no pagination or automatic retry, and text search is not a guarantee of exhaustive or exact municipal coverage. OpenStreetMap resolves matching country/city administrative areas, up to 1,000 records; naming and service availability can limit results. There is no Copenhagen-specific boundary.

Explicit diets must be reported in the source; cuisine never proves a diet or allergy safety. Known allergen conflicts are excluded, and cross-contact requires direct confirmation. Optional coordinator-supplied area, distance and meal-time constraints are applied when available. The default form search does not provide a precise meal time or hotel routing origin.

Rank by cuisine match, known affordability, optional distance and known opening fit. Then group by reported meal services or cautious venue-type matches. Explicit service=no excludes that meal. Per-meal ranges are checked as described in [Shared preferences](SHARED_PREFERENCES.md). Missing numeric prices and currencies are never invented or converted.

## Azure and failure behavior

The direct OpenAI SDK calls the configured Azure deployment once over up to ten filtered candidates and accepts up to five existing IDs with short explanations. It validates IDs and duplicates, treats provider strings as untrusted data, and retains deterministic results if the model call fails. AI selections add explanations rather than replacing meal-group order. There is no LangChain or autonomous search/check/revise loop yet.

A failed discovery returns an error and no invented venues. Azure failures preserve live results. Unknown dietary information, opening times, prices and allergy suitability stay flagged. Raw provider exception details are not shown to users.

## Photos and visit choices

Search requests fresh Google photo metadata; displayed venues resolve at most one photo each per response, reused across meal categories. API keys stay in server-side headers. Cards show Google Maps and available author/profile/original-photo attribution. Expiring photo references are removed from output; no disk cache is used. Images may expire or be unavailable, without blocking recommendations.

Want to visit, Maybe and Not interested store one choice per venue ID in that browser session. Switching meal categories and making choices do not repeat provider calls. Preferences edits invalidate downstream results and choices. Choices do not book tables and are not yet consumed by the central itinerary coordinator.

## Verification and references

Tests use mocked HTTP/model calls and synthetic fixtures only. Actual observations and service failures are in [Experiments](EXPERIMENTS.md); live availability can change.

- [Google Places photos](https://developers.google.com/maps/documentation/places/web-service/place-photos)
- [Google attribution policies](https://developers.google.com/maps/documentation/places/web-service/policies)
- [Google price-range semantics](https://developers.google.com/maps/documentation/places/web-service/reference/rest/v1/places#PriceRange)
- [OpenStreetMap attribution](https://www.openstreetmap.org/copyright)
