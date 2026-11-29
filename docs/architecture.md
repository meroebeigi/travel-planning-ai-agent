# Architecture

## Form and shared contract

`app.py` starts the full Gradio app; `preferences_form.py` starts the standalone team form. Both call `ui/preferences.py`: `render_form()` builds the fields, `bind_form()` handles save/edit events, and `build_preferences()` converts input to the authoritative `shared/models.py` contract. Editing invalidates saved preferences and downstream results. Money uses Decimal internally and strings in JSON.

`shared/sample_preferences.json` is the current schema 1.2 example. `shared/preferences.schema.json` is generated from `TripPreferences.model_json_schema()`; edit the Python schema, not the generated JSON. The schema 1.1 compatibility example is kept only in tests/fixtures.

## Restaurant path

Validated preferences → live Google Places or OpenStreetMap records → Python hard constraints and ranking → meal categories and price-range matching → one grounded Azure explanation → optional Google photo resolution → Gradio cards.

`modules/restaurants/main_restaurant.py` contains discovery, normalized result classes, filtering, meal grouping, model explanations and photo resolution. It has no UI framework dependency. `ui/restaurant_results.py` displays results and stores one visit choice per venue in Gradio session state. Switching meal categories or making choices does not call providers again. `ui/theme.py` contains shared presentation settings.

Google discovery sends city/country and venue category. Azure receives relevant food preferences and filtered candidates. Credentials are loaded server-side and are not sent in prompts or browser image URLs. Photo references are resolved fresh and removed from result output; no disk venue/photo cache is added.

## Team integration

The coordinator imports each specialist's `recommend(preferences)` interface. Accommodation and activities still have scaffold implementations; `agent/itinerary.py`, tools and memory are not a completed scheduling system. Results must remain labeled incomplete until those pieces work.

Current restaurant choices do not yet drive itinerary generation. Future coordination must exclude Not interested, prioritize Want to visit, check actual meal times, travel durations and cumulative budgets, and revise infeasible plans. One fixed search/filter/explain pipeline is not an autonomous tool-calling loop; no LangChain is currently used.

## Tests and limitations

Unit tests isolate HTTP/model calls. Runtime failures return honest errors or retain deterministic recommendations when Azure fails. General venue ranges are not meal-specific prices, source dietary claims are not allergy guarantees, weekly hours may miss holidays, and provider searches are not exhaustive geographic coverage. Supported budget currencies remain DKK, EUR, USD, GBP, SEK and NOK.
