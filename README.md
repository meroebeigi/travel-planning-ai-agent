# Wander · Travel Planning AI Agent

Wander is a ReDI School team project for the Agentic AI Systems course. Travelers enter one set of preferences, search their destination, and choose the restaurants and activities that go into their day-by-day itinerary.

## Plan a trip

1. Enter the destination, dates, arrival and departure times, travelers, interests, and budget. The total trip budget covers the whole group. Breakfast, lunch, dinner, and snack ranges are **per person, per meal**.
2. If accommodation is already reserved, enter the reservation details. Select **Save preferences**, then **Search restaurants, hotels, and activities**.
3. Choose restaurants separately for each meal. To visit the same café for breakfast and lunch, select it in both sections. Select the activities you want to include and review **Your picks**.
4. Choose how many activities to schedule between breakfast and lunch and between lunch and dinner. Select **Generate itinerary** to see the plan by date. Picks that do not fit appear under **Unscheduled picks**.

The itinerary uses meal and activity time slots within the trip’s arrival and departure window. Travel distances and transit times between stops are outside the current planner’s scope.

## How the team built it

| Module | Owner | Approach |
| --- | --- | --- |
| Accommodation | Nariman Moustafa | Uses existing reservation details or searches OpenStreetMap through Overpass for places to stay. Confirm estimated rates and availability with the property. |
| Restaurants | Meroe Asgharbeigi | Searches Google Places, groups venues by meal, and compares price estimates with the traveler’s per-person range. The traveler makes the final choice. |
| Activities | Luiza Marnet | Uses DeepSeek to research activities based on the destination, dates, interests, and travel preferences. Selected activities feed the itinerary. |

## Run locally

Clone the project and open its directory.

```powershell
git clone https://github.com/meroebeigi/travel-planning-ai-agent.git
cd travel-planning-ai-agent
```

Use Python 3.11 or later. From the project root in PowerShell, create the environment and install the app dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env.local)) { Copy-Item .env.example .env.local }
```

The standalone preferences form can be tried without provider credentials. For live searches in the full app, set the relevant keys in your private `.env.local`. If your keys already live in another file, set `$env:TRAVEL_ENV_FILE` to its full path before starting the app.

| Setting | Used for |
| --- | --- |
| `GOOGLE_PLACES_API_KEY` | Google Places restaurant discovery and optional place photos |
| `DEEPSEEK_API_KEY` | Activity research |
| `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_DEPLOYMENT` | Optional restaurant explanations. See the [restaurant guide](docs/RESTAURANTS.md) for direct OpenAI configuration. |
| `OVERPASS_URL` | Optional accommodation endpoint override |

```powershell
.\.venv\Scripts\python.exe app.py
```

Open the [local Gradio planner](http://127.0.0.1:7860). VS Code’s **Run Travel Planner** configuration starts the same app. Keep API keys and real traveler details out of Git.

To run only the preferences form, install `requirements-form.txt` and run `preferences_form.py` with the same Python interpreter. The [standalone form](http://127.0.0.1:7861) works without API keys.

## Development

`main` contains the integrated Gradio app. Submit feature changes through a pull request. The shared trip model is in `shared/models.py`, the form is in `ui/preferences.py`, and the day-by-day scheduler is in `agent/itinerary.py`.

Run the test suite from the project root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

See the [architecture](docs/architecture.md), [shared preferences](docs/SHARED_PREFERENCES.md), and [restaurant guide](docs/RESTAURANTS.md) for implementation details. The [team guide](docs/TEAM.md), [design decisions](docs/decisions.md), [experiments](docs/EXPERIMENTS.md), and [course alignment](docs/COURSE_ALIGNMENT.md) document the project’s development.
