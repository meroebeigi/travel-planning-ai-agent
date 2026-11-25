# Travel Planning AI Agent

Private three-person course prototype. Copenhagen demo; Streamlit UI and three specialist modules. This commit provides a validated shared contract and a working preferences form and starter modules, not a completed AI itinerary planner.

## Setup

Requires Python 3.11 or newer.

```sh
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python -m streamlit run app.py
```

## Shared contract

Import TripPreferences and ModuleResult from shared/models.py. Validate input with shared/validation.py. Use shared/sample_input.json as the fictional Copenhagen example. Unknown fields are rejected to catch independently renamed fields. See docs/FORM_SPEC.md, docs/architecture.md and docs/decisions.md.

## Team workflow

| Person | Branch | Module |
| --- | --- | --- |
| Nariman | feature/flights-hotels | modules/flights_hotels.py |
| Meroe | feature/restaurants | modules/restaurants/recommendations.py |
| Luiza | feature/activities | modules/activities.py |
| Shared | feature/integration | app.py and agent/ |

```sh
git clone https://github.com/meroebeigi/travel-planning-ai-agent.git
cd travel-planning-ai-agent
git fetch origin
git switch feature/restaurants
```

Each member selects their branch, commits and pushes, then opens a pull request into main for teammate review. Existing codex branches are retained; use feature branches for new work. Synchronize main regularly. Coordinate schema changes together.

## Next implementation

The preferences form is implemented; see [form quickstart](docs/FORM_QUICKSTART.md). Next, integrate sourced provider tools, implement itinerary scheduling and constraint-driven revisions, and maintain experiment evidence for the presentation. No actual booking or payments. Never commit secrets or traveler data.
