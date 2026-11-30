
"""UI components and callbacks for activity discovery."""

from __future__ import annotations

import copy
import html
import logging
from typing import Any

import gradio as gr

from modules.activities.research import search_activities
from modules.activities.schemas import Preference


logger = logging.getLogger(__name__)


INITIAL_ACTIVITY_STATE = {
    "destination": "",
    "trip_preferences": {},
    "activities": [],
    "preferences": {},
    "selected_activities": [],
}

PREFERENCE_CHOICES = [item.value for item in Preference]
RADIO_CHOICES = [*PREFERENCE_CHOICES, "Not this time"]

def discover_activities(
    destination: str,
    activity_state: dict[str, Any],
    trip_preferences: dict[str, Any],
):
    """Search for activities and update the activity state."""

    state = copy.deepcopy(activity_state or INITIAL_ACTIVITY_STATE)

    if not destination or not destination.strip():
        yield "Please select a destination first.", state
        return

    state["destination"] = destination.strip()
    state["trip_preferences"] = trip_preferences
    state["activities"] = []
    state["preferences"] = {}
    state["selected_activities"] = []

    yield "Searching for activities...", state

    try:
        activities = search_activities(
            destination=destination.strip(),
            preferences=trip_preferences,
        )

        state["activities"] = [
            activity.model_dump(mode="json")
            if hasattr(activity, "model_dump")
            else activity
            for activity in activities
        ]

       

        logger.info(
            "Discovered %d activities in %s",
            len(state["activities"]),
            destination,
        )

        status = (
            f"Found {len(state['activities'])} activities "
            f"in {destination}."
        )

    except Exception as error:
        logger.exception("Activity discovery failed for %s", destination)
        status = f"Activity discovery failed: {error}"

    yield status, state


def update_preference(
    app_state: dict[str, Any] | None,
    activity_id: str,
    preference: str | None,
):
    """Update one activity preference and rebuild the selected activity list."""

    state = copy.deepcopy(app_state or INITIAL_ACTIVITY_STATE)

    preferences = state.setdefault("preferences", {})

    if preference not in PREFERENCE_CHOICES:
        preference = None
        preferences.pop(activity_id, None)
    else:
        preferences[activity_id] = preference

    for activity in state.get("activities", []):
        if activity.get("id") == activity_id:
            activity["preference"] = preference
            break

    state["selected_activities"] = [
        {
            **activity,
            "preference": preferences.get(activity["id"]),
        }
        for activity in state.get("activities", [])
        if preferences.get(activity["id"]) is not None
        and preferences.get(activity["id"]) != "Not this time"
    ]

    return state


def clear_preferences(activity_state: dict[str, Any]):
    """Clear all activity classifications."""

    state = copy.deepcopy(activity_state or INITIAL_ACTIVITY_STATE)
    state["preferences"] = {}
    state["selected_activities"] = []

    return state


def _render_activity_card(
    activity: dict[str, Any],
    state: dict[str, Any],
    activity_state: gr.State,
):
    """Render one activity card."""

    activity_id = str(activity.get("id") or activity.get("name") or "")
    name = html.escape(str(activity.get("name") or "Unnamed activity"))
    description = html.escape(str(activity.get("description") or ""))
    category = html.escape(str(activity.get("category") or ""))
    location = html.escape(str(activity.get("location") or ""))
    notes = html.escape(str(activity.get("special_notes") or ""))

    duration = activity.get("estimated_duration_hours")
    price = activity.get("estimated_price")
    source_url = activity.get("source_url")
    image_path = activity.get("image_path")

    with gr.Group():
        if image_path:
            gr.Image(
                value=image_path,
                show_label=False,
                interactive=False,
                height=220,
                container=False,
            )

        gr.Markdown(f"### {name}")

        if category:
            gr.Markdown(f"**{category}**")

        if location:
            gr.Markdown(f"**Location:** {location}")

        if description:
            gr.Markdown(description)

        if duration is not None:
            gr.Markdown(f"**Estimated duration:** {duration} hours")

        if price is not None:
            gr.Markdown(f"**Estimated price per person:** {price}")

        if notes:
            gr.Markdown(f"**Notes:** {notes}")

        if (
            isinstance(source_url, str)
            and source_url.startswith(("https://", "http://"))
        ):
            gr.Markdown(f"[Source]({source_url})")

        preference = gr.Radio(
            choices=RADIO_CHOICES,
            value=state.get("preferences", {}).get(activity_id),
            label="Your preference",
            interactive=True,
        )
        preference.change(
            fn=update_preference,
            inputs=[
                activity_state,
                gr.State(activity_id),
                preference,
            ],
            outputs=[activity_state],
        )



def build_activities_tab(activity_state):
    """Build the activities and itinerary tabs."""

    with gr.Tab("🏛️Activities"):
        status = gr.Markdown()

        @gr.render(inputs=[activity_state])
        def render_activities(state):
            activities = (state or {}).get("activities", [])

            if not activities:
                gr.Markdown("Discover activities to start selecting your preferences.")
                return

            for activity in activities:
                _render_activity_card(activity, state, activity_state)

            clear_button = gr.Button("Clear preferences", size="sm")
            clear_button.click(
                fn=clear_preferences,
                inputs=[activity_state],
                outputs=[activity_state],
            )

        generate_button = gr.Button(
            "Generate itinerary",
            variant="primary",
        )

    with gr.Tab("🗺️Itinerary"):
        itinerary_status = gr.Markdown()
        itinerary_html = gr.HTML()

        with gr.Row():
            itinerary_pdf_file = gr.File(
                label="Download itinerary (PDF)",
                visible=False,
                interactive=False,
            )

            itinerary_docx_file = gr.File(
                label="Download itinerary (DOCX)",
                visible=False,
                interactive=False,
            )

    return (
        status,
        generate_button,
        itinerary_status,
        itinerary_html,
        itinerary_pdf_file,
        itinerary_docx_file,
    )
