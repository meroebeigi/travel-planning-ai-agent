"""Launch the local integrated planner."""
import os
from dotenv import load_dotenv

load_dotenv(os.getenv("TRAVEL_ENV_FILE") or ".env.local")
from ui.preferences import build_app, CSS
from ui.theme import launch_options

if __name__ == "__main__":
    options = launch_options(int(os.getenv("WANDER_PORT", "7860")))
    options["css"] = CSS
    build_app().launch(**options)
