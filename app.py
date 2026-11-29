"""Run the Gradio travel planner: python app.py."""
from ui.restaurant_results import build_app
from ui.theme import launch_options

if __name__ == "__main__":
    build_app().launch(**launch_options())
