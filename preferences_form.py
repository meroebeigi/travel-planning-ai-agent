"""Run the shared form: python preferences_form.py (localhost:7861).

The complete layout and validation are shared with app.py in ui/preferences.py.
The function exports below preserve the team's existing imports.
"""
from ui.preferences import build_app, build_preferences, save_preferences
from ui.theme import launch_options

if __name__ == "__main__":
    build_app().launch(**launch_options(port=7861))
