
"""Launch the Gradio travel planner."""
import gradio as gr

#from modules.restaurants.reasoning import recommend_with_reasoning
from modules.restaurants.reasoning import recommend_with_reasoning
from ui.preferences import bind_form, render_form
from ui.theme import launch_options

"""Run the Gradio travel planner: python app.py."""
#from ui.restaurant_results import build_app
from ui.theme import launch_options

import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    force=True,
)

logger = logging.getLogger(__name__)
                           
def search_restaurants(saved, include_snacks):
    if not saved:
        return {"message": "Save your trip preferences before searching."}
    recommendatios=recommend_with_reasoning(saved, include_snacks=include_snacks)
    print(recommendatios)
    
    return recommendatios


def build_app():
    logger.info("Logging test: application started.")
    with gr.Blocks(title="Travel Planning AI Agent", analytics_enabled=False) as app:
        gr.Markdown("# Travel Planning AI Agent")
        form = render_form()
        gr.Markdown("## Restaurant recommendations")
        gr.Markdown("Search the configured venue provider and optionally use Azure AI to explain the results.")
        snacks = gr.Checkbox(label="Include snack suggestions", value=True)
        search = gr.Button("Search restaurants")
        results = gr.JSON(label="Restaurant and meal recommendations")
        bind_form(form, reset_outputs=(results,))
        snacks.input(dict, outputs=results)
        search.click(search_restaurants, [form.saved, snacks], results)
    return app


if __name__ == "__main__":
    build_app().launch(**launch_options())
