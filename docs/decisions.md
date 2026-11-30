# Decisions

- 9 November 2026: Retain version 1.1 field names from FORM_SPEC.md rather than introduce the illustrative singular flight/food_preferences aliases. Add trip_id. shared/models.py is authoritative; FORM_SPEC.md describes the UI.
- Flight search remains outside MVP; booked and provisional details and non-flight arrivals are supported.
- Initially supported currencies: DKK, EUR, USD, GBP, SEK, NOK; expand centrally when needed.
- Team now uses feature/flights-hotels (Nariman), feature/restaurants (Meroe), feature/activities (Luiza), feature/integration (shared). Existing codex branches remain preserved. Start new work on feature branches.
- Change the shared contract through a pull request reviewed by the team. Update model, sample, tests and documentation together; bump schema_version for incompatible changes.
