# Architecture

Streamlit input → shared.validation.validate_preferences → shared.models.TripPreferences → three module recommend functions → coordinator → future itinerary scheduler.

shared/models.py is the only executable schema source. Modules import it; never copy or rename its fields independently. Money is Decimal internally; model_dump(mode="json") serializes it as a decimal string. Sample input accepts JSON numeric amounts. All money covers the party. Unknown costs use null.

The scaffold reports partial results and prototype_incomplete honestly. Live tools, persistent session context, constraint-driven revision, the complete form and scheduling remain implementation tasks.
