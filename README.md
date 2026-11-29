# Wander · Travel Planning AI Agent

A three-person course project. The Gradio planner uses one set of trip preferences to search for accommodation, restaurants, and activities. Pick restaurants by meal and choose activities to build a day-by-day itinerary.

## Run

Python 3.11+ is required. From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open http://localhost:7860. VS Code's **Run Travel Planner** configuration starts the same app.

Use `.env.example` as a template for `.env.local`, or set `TRAVEL_ENV_FILE` to an existing private environment file. Activity research uses `DEEPSEEK_API_KEY`. Restaurant discovery supports Google Places and OpenStreetMap.

For the shared form alone, with no API keys:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-form.txt
.\.venv\Scripts\python.exe preferences_form.py
```

Open http://localhost:7861. Both entry points use the exact form in `ui/preferences.py`.

## Where to work

```text
app.py                       Start full Gradio app
preferences_form.py          Start shared form only
ui/preferences.py            One form layout, conversion and save/edit handlers
ui/restaurant_results.py     Meal cards, photos and session choices
ui/theme.py                  Shared styling and localhost settings
shared/models.py             Authoritative team schema
shared/sample_preferences.json  Current schema 1.2 example
modules/restaurants/main_restaurant.py  Restaurant pipeline
modules/accommodation.py     Nariman's accommodation search
modules/activities/           Luiza's DeepSeek activity research
agent/itinerary.py           Day-by-day itinerary from selected places
tests/                      Deterministic checks and isolated fixtures
docs/                       Seven focused project guides
```

## Team workflow

| Person | Branch | Owns |
| --- | --- | --- |
| Nariman | — | Accommodation |
| Meroe | feature/restaurants | Restaurants |
| Luiza | feature/activities | Activities |

`main` is the shared integration branch. Work on your own branch and merge through a pull request with teammate review. Fetch before synchronizing; preserve local changes before merging. The old codex and integration branches were retired after their work was preserved or merged. Branches do not limit collaborators' repository access.

## Documentation

- [Shared preferences](docs/SHARED_PREFERENCES.md): form, fields, examples and per-meal budget semantics.
- [Architecture](docs/architecture.md): code flow, file responsibilities and current limitations.
- [Restaurants](docs/RESTAURANTS.md): live providers, Azure configuration, photos, choices and known limits.
- [Team](docs/TEAM.md): ownership and collaboration workflow.
- [Decisions](docs/decisions.md): agreed design decisions.
- [Experiments](docs/EXPERIMENTS.md): historical provider failures and observed live results.
- [Course alignment](docs/COURSE_ALIGNMENT.md): assessment expectations and presentation evidence.

## Validate

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Tests mock provider/model calls; they do not require keys or make live discovery requests. Synthetic venue data and the legacy schema 1.1 example exist only as test fixtures.

Keep credentials in a private `.env` file. See the restaurant guide for `TRAVEL_ENV_FILE`; copy `.env.example` only as a template. Environment files, logs, virtual environments and backups are ignored. Never commit real traveler details or API responses.
