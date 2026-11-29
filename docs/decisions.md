# Design decisions

- One city per trip, with editable city/country/timezone. Copenhagen was the initial demonstration city; Aarhus has also been tested live. No city-specific search box remains.
- One shared form and contract: shared/models.py is authoritative; both Gradio entry points use ui/preferences.py. The generated JSON Schema and schema 1.2 example must match that model. Version 1.1 remains accepted for compatibility.
- Trip/category budgets cover the whole party; meal ranges are per person. Unknown costs remain null. Supported currencies: DKK, EUR, USD, GBP, SEK, NOK. No automatic exchange-rate conversion.
- The planner accepts arrival and departure details. Bookings and payments are outside the MVP.
- Google Places supplies live restaurant facts when configured; OpenStreetMap is an explicitly selected alternative. Failed discovery never falls back to invented venues.
- Python enforces hard constraints. Azure can explain only provided candidate IDs. No LangChain or autonomous search/revise loop has been added.
- UI is Gradio. The Streamlit implementation and test page were retired after Gradio validation passed. Source code before cleanup is preserved in a verified local backup, excluding secrets and logs.
- One restaurant implementation file is retained for Member 2's readability preference. Presentation belongs in ui/restaurant_results.py; restaurant logic has no UI dependency.
- main is the integration branch. Nariman, Meroe and Luiza work on the three feature branches. PR #2 merged the shared form; old branches were removed after checking for unique commits. PR #1 is closed without merging.
- Schema changes go through a focused, teammate-reviewed pull request with model, example, tests and documentation updated together. Incompatible changes require a version decision.
