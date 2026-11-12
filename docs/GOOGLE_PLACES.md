# Google Places discovery

Store GOOGLE_PLACES_API_KEY in the existing local environment file and set TRAVEL_ENV_FILE to its path. Never commit the key. Google is selected automatically when the key is present. RESTAURANT_PROVIDER=google or overpass overrides selection; failures never silently switch sources.

The default search makes at most three Text Search (New) requests per click: restaurant, cafe and bakery, ten records each. Results are deduplicated by place ID. Only city/country and venue category are sent to Google; allergies and other private preferences are filtered locally. Requested meal-service and dietary fields use Google's Enterprise + Atmosphere SKU; configure quotas and billing alerts in Cloud Console. No wildcard field mask, photos, reviews, pagination or automatic retries.

Google price categories are shown separately from estimated meal costs. Numeric meal costs remain unknown. Missing meal-service flags are not treated as false; vegetarian flags are provider-reported, never proof of allergy safety or other dietary suitability. Weekly hours are normalized where supported; complex periods remain unknown and holiday exceptions still require confirmation.

Update: priceRange is now requested alongside priceLevel and retained in its original currency. It is displayed as a general venue range per person and used for meal-specific budget comparisons; it never becomes an exact meal cost. A live five-venue search on 12 November returned five valid numeric ranges. See MEAL_BUDGETS.md. 35 focused tests passed after the range integration.

Google venue data is attributed in the UI and links open Google Maps. No non-Google map is used to display these records. Do not commit or export returned business details or add disk caching. Review Google Maps Platform terms, EEA terms where applicable and attribution/privacy requirements before publishing outside the local course prototype:
https://developers.google.com/maps/documentation/places/web-service/policies

Verification, 12 November 2026: one real Copenhagen request returned three venues in 0.76 seconds. Key values and complete API responses were not written to the repository. Deterministic provider tests use artificial HTTP fixtures only.

Full discovery verification: three live restaurant/cafe/bakery requests completed in 1.55 seconds, returning 30 distinct venues; 18 remained under the sample vegetarian preferences and each meal group contained up to five options. Unknown numeric prices remain confirmation requirements, so this is not proof of budget compliance. 29 focused provider, ranking, reasoning, meal and form tests passed. Azure reasoning over this particular live response has not yet been exercised.
