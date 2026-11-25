# Working locally in VS Code

Use the feature/restaurants branch. Main was merged into this checkout so the full preferences form is available.

1. Open modules/restaurants/recommendations.py for deterministic filtering/ranking, modules/restaurants/provider.py for live discovery, and modules/restaurants/reasoning.py for Azure selection and explanations.
2. Select the .venv interpreter if VS Code prompts.
3. Open Run and Debug, choose Run Travel Planner, then press F5.
4. Open http://localhost:8501, fill the form, save preferences, then click Search restaurants with Azure AI.

The ignored .env.local file points TRAVEL_ENV_FILE to your existing credential file. Do not commit either environment file. Teammates need their own local path and credentials.

Alternatively, in the VS Code PowerShell terminal:

```powershell
.venv/Scripts/python.exe -m streamlit run app.py
```

For terminal-only runs set TRAVEL_ENV_FILE to the local credential file first; F5 loads it through .env.local automatically.

## How to edit

Change a file, save with Ctrl+S, and let Streamlit rerun. Edits to form preferences invalidate saved results. The Azure stage makes one bounded structured-output request over at most ten filtered candidates. It returns at most five selected IDs with concise explanations. Invalid/duplicate IDs are rejected. It does not create new venues or perform meal scheduling. Natural-language explanations remain model-generated and should be reviewed alongside source records and confirmation warnings.

## Verify

```powershell
.venv/Scripts/python.exe -m unittest tests.test_restaurants tests.test_restaurant_provider tests.test_restaurant_reasoning tests.test_form
```

Use Source Control to review diffs, then commit and push to feature/restaurants. Keep updates in pull request #1 for team review. Never merge unrelated files or secrets.

## Known limitations

A minimal Azure inference call succeeded locally on 9 November 2026. Live restaurant retrieval previously timed out; no successful end-to-end search-and-AI run is claimed. The reasoning stage skips model calls when no filtered results exist. This is a fixed search/filter/AI selection workflow, not yet an autonomous ReAct loop. It connects course structured output, context selection and safe tool-output handling; a bounded observe/revise loop remains future work.
