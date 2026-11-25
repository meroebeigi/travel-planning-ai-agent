# Run the preferences form

Use Python 3.11+ from the repository root:

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local URL Streamlit prints (usually http://localhost:8501). No LLM, API key or account is required.

## Try it
1. Keep Copenhagen, Denmark, Europe/Copenhagen.
2. Enter arrival/departure dates and times and arrival/departure locations.
3. Select train or flight. Flights require a booked Yes/No choice.
4. For hotel search, choose stay dates, a type and a maximum nightly price; for booked accommodation provide its name or address.
5. Enter a positive total budget. Add optional interests, food requirements and travel style.
6. Click Save preferences. Correct field errors if any.
7. Review the validated JSON, warnings and optional download.

Inputs are held only in the current Streamlit session. Editing an input clears the previous saved preferences and dependent results to prevent stale planning.

## Module handoff
```python
from shared.validation import validate_preferences
from modules.restaurants import recommend

# Same dictionary is available to every module:
data = st.session_state["preferences"]
preferences = validate_preferences(data)
result = recommend(preferences)
```

Use the same preferences model for flights_hotels and activities. Saving the form does not call providers or generate an itinerary.

## Checks
```sh
python -m unittest discover -s tests
```

Automated form tests cover valid save, missing values, switching travel modes, booked hotels and invalid daylight-saving times. Each teammate must still run the setup on their own computer before the team marks Phase 1 complete.

## Update a working branch
Commit or stash local work first, then:
```sh
git fetch origin
git merge origin/main
```
