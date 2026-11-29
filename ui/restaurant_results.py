"""Gradio trip search and restaurant visit choices.

Only the search button calls providers. Rendering cards and changing choices
never repeat searches. State belongs to one browser session, not a global user.
The restaurant pipeline remains in modules/restaurants/main_restaurant.py.
"""
from decimal import Decimal
from html import escape
import logging
import os
from urllib.parse import urlsplit

import gradio as gr
from agent.itinerary import ACTIVITY_COUNTS, build_itinerary, selected_places
from modules import accommodation, activities
from shared.models import TripPreferences
from ui.preferences import build_preferences, save_preferences, render_form, bind_form
from ui.theme import CSS, launch_options
from dotenv import load_dotenv

from modules.restaurants.main_restaurant import (
    recommend_with_reasoning, google_image_url, safe_source,
)

MEALS = ("breakfast", "lunch", "dinner", "snacks")
CHOICES = ("Want to visit", "Maybe", "Not interested")
logger = logging.getLogger(__name__)

def search_preferences(saved, snacks, photos):
    if not saved:
        return {}, "Save valid preferences before searching."
    output = recommend_with_reasoning(saved, include_snacks=snacks, include_photos=photos)
    output["trip_id"] = saved["trip_id"]
    count = len(output["restaurants"]["recommendations"])
    status = f"{saved['destination']['city']}: {count} matching live venues. Azure: {output['ai']['status']}."
    if output["restaurants"]["status"] == "error":
        status += " Live discovery failed; no substitute restaurants were invented."
    return output, status


def search_trip(saved, snacks, photos):
    if not saved:
        return search_preferences(saved, snacks, photos)

    preferences = TripPreferences.model_validate(saved)
    try:
        output, restaurant_status = search_preferences(saved, snacks, photos)
    except Exception:
        logger.exception("Restaurant search failed")
        output, restaurant_status = {"trip_id": preferences.trip_id}, "Restaurants: search failed."

    for key, label, module in (
        ("accommodation", "Hotels", accommodation),
        ("activities", "Activities", activities),
    ):
        try:
            output[key] = module.recommend(preferences).model_dump(mode="json")
        except Exception:
            logger.exception("%s search failed", label)
            output[key] = {"status": "error", "recommendations": [], "warnings": [f"{label} search failed. Try again later."]}

    return output, "  ".join((
        restaurant_status,
        f"Hotels: {len(output['accommodation']['recommendations'])}.",
        f"Activities: {len(output['activities']['recommendations'])}.",
    ))


def show_place_results(results):
    for warning in results["warnings"]:
        gr.Textbox(value=warning, show_label=False, interactive=False)
    for place in results["recommendations"]:
        parts = [f'<h3>{escape(place["name"])}</h3>']
        for value in (place.get("address"), place.get("explanation")):
            if value:
                parts.append(f"<p>{escape(value)}</p>")
        url = place.get("source_url") or ""
        try:
            parsed = urlsplit(url)
            valid_url = parsed.scheme in ("https", "http") and parsed.hostname and parsed.username is None
        except ValueError:
            valid_url = False
        if valid_url:
            parts.append(f'<p><a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">View source</a></p>')
        gr.HTML('<article class="venue">' + "".join(parts) + "</article>")


def set_choice(choices, venue_id, choice, meal):
    updated = dict(choices or {})
    updated[meal] = {**updated.get(meal, {}), venue_id: choice}
    return updated


def picks_html(output, saved, restaurant_choices, activity_ids):
    if not saved or not output or output.get("trip_id") != saved.get("trip_id"):
        return "<p>Search your destination to start picking places.</p>"

    meals, activities = selected_places(output, restaurant_choices, activity_ids)
    restaurants = [
        f'{venue["name"]} · {"Snack" if meal == "snacks" else meal.capitalize()}'
        for meal, venues in meals.items()
        for venue in venues
    ]
    parts = []
    for label, names, empty in (
        ("Restaurants", restaurants, "Mark a restaurant Want to visit."),
        ("Activities", [item["name"] for item in activities.values()], "Check the activities you want to include."),
    ):
        parts.append(f"<h4>{label}</h4>")
        if names:
            parts.append("<ul>" + "".join(f"<li>{escape(name)}</li>" for name in names) + "</ul>")
        else:
            parts.append(f"<p>{empty}</p>")
    return "".join(parts)


def card_html(item, meal_name):
    """Escape all external text; render only trusted Google image/source hosts."""
    venue = item["restaurant"]
    e = lambda value: escape(str(value or ""), quote=True)
    parts = ['<article class="venue">']
    photo = item.get("photo")
    if photo and google_image_url(photo.get("url")):
        parts.append(f'<img class="venue-photo" src="{e(photo["url"])}" alt="{e(venue["name"])}" referrerpolicy="no-referrer">')
        parts.append('<div class="credit">Google Maps photo')
        for author in photo.get("authors", []):
            if google_image_url(author.get("photoUri")):
                parts.append(f' <img src="{e(author["photoUri"])}" alt="Photographer">')
            name = e(author.get("displayName", "Contributor"))
            parts.append(f' · Photo by <a target="_blank" rel="noopener noreferrer" href="{e(author["uri"])}">{name}</a>' if safe_source(author.get("uri")) else " · Photo by " + name)
        if safe_source(photo.get("source_url")):
            parts.append(f' · <a target="_blank" rel="noopener noreferrer" href="{e(photo["source_url"])}">Original photo</a>')
        parts.append('</div>')
    parts.append(f'<h3>{e(venue["name"])}</h3><p>{e(venue.get("address"))}</p>')
    parts.append('<p>' + e(", ".join(venue.get("cuisine", [])) or "Cuisine not listed") + '</p>')
    meal_label = "Snacks" if meal_name == "snacks" else meal_name.capitalize()
    service = "listed" if item.get("meal_suitability") == "community_reported" else "service unconfirmed"
    parts.append(f"<p>{e(meal_label)} {service}</p>")
    price = venue.get("price_range")
    if price:
        low, high, currency = price["minimum"], price["maximum"], price["currency"]
        interval = f"{low}–<{high}" if high is not None else f"{low}+"
        parts.append(f'<span class="badge">Est. {e(interval)} {e(currency)} / person</span>')
        if item.get("party_size"):
            party = item["party_size"]
            interval = f"{Decimal(low)*party}–<{Decimal(high)*party}" if high is not None else f"{Decimal(low)*party}+"
            parts.append(f'<p>Party estimate: {e(interval)} {e(currency)}</p>')
    else:
        parts.append('<p>Price estimate unavailable</p>')
    budget_label = {
        "in_range": "Within your range",
        "below_maximum": "Within your maximum",
        "cheaper": "Below your range",
        "overlap": "May fit your budget",
        "unknown": "Budget fit unknown",
    }.get(item.get("budget_fit"))
    if budget_label:
        parts.append(f'<span class="badge">{budget_label}</span>')
    warnings = [
        warning for warning in venue.get("confirmation_required", [])
        if warning not in (
            "Price unknown; budget fit requires confirmation",
            "Opening hours and meal-time fit require confirmation",
        )
    ]
    if warnings:
        parts.append('<details><summary>What to confirm</summary><ul>' + ''.join('<li>' + e(w) + '</li>' for w in warnings) + '</ul></details>')
    if safe_source(venue.get("source_url")):
        parts.append(f'<p><a href="{e(venue["source_url"])}" target="_blank" rel="noopener noreferrer">View on {"Google Maps" if venue.get("data_status") == "live_google_places" else "OpenStreetMap"} ↗</a></p>')
    if venue.get("data_status") == "live_google_places":
        parts.append('<p class="credit">Google Maps' + ''.join(' · ' + e(a.get("provider")) for a in venue.get("attributions", [])) + '</p>')
    return ''.join(parts) + '</article>'


def build_app():
    with gr.Blocks(title="Wander · AI Travel Planner", analytics_enabled=False) as demo:
        result, choices = gr.State({}), gr.State({})
        gr.HTML('<div class="hero"><div class="kicker">WANDER / YOUR NEXT ADVENTURE</div><h1>A trip that feels like you.</h1><p>Pick a city. Find your flavors. Make room for discovery.</p></div>')
        gr.Markdown("Save your travel preferences, then search for restaurants, hotels, and activities.")

        form = render_form(show_preferences_json=False)
        saved, status = form.saved, form.status
        gr.Markdown("## Search your destination")
        with gr.Row():
            snacks = gr.Checkbox(value=True, label="Include snacks")
            photos = gr.Checkbox(value=True, label="Show Google place photos")
        search = gr.Button("Search restaurants, hotels, and activities", variant="primary")

        @gr.render(inputs=[result, saved])
        def show_trip_places(output, preferences):
            if not output or not preferences or output.get("trip_id") != preferences.get("trip_id"):
                return
            with gr.Accordion("Hotels", open=True):
                gr.Markdown("Hotel prices are estimates. Confirm rates and availability with the property.")
                show_place_results(output["accommodation"])
            with gr.Accordion("Activities", open=True):
                show_place_results(output["activities"])

        activity_choices = gr.CheckboxGroup(choices=[], label="Activities to include", visible=False)

        gr.Markdown("## Restaurant recommendations")
        meal = gr.Radio(choices=[("☀️ Breakfast", "breakfast"), ("🥗 Lunch", "lunch"), ("🌙 Dinner", "dinner"), ("🍦 Snacks", "snacks")], value="breakfast", label="Choose a meal")
        @gr.render(inputs=[result, choices, meal, saved])
        def show_results(output, selected, meal_name, preferences):
            if not output or not preferences or output.get("trip_id") != preferences.get("trip_id"):
                gr.Markdown("Your restaurant suggestions will appear here after a live search.")
                return
            if "restaurants" not in output:
                gr.Markdown("Restaurant search failed. Try again later.")
                return
            group = output.get("meals", {}).get(meal_name)
            if not group:
                gr.Markdown("This meal category was not included in your search.")
                return
            if not group["options"]:
                gr.Markdown("No matching live options found. Check provider access or adjust your preferences.")
                return
            gr.Markdown("Check current hours and menu prices. Price ranges are general estimates.")
            for item in group["options"]:
                venue = item["restaurant"]
                with gr.Group():
                    gr.HTML(card_html(item, meal_name))
                    decision = selected.get(meal_name, {}).get(venue["id"], "Not chosen yet")
                    gr.Textbox(label="Your choice", value=decision, interactive=False, preserved_by_key=[])
                    with gr.Row():
                        for option in CHOICES:
                            button = gr.Button(option, variant="primary" if decision == option else "secondary", key=f"{meal_name}:{venue['id']}:{option}", preserved_by_key=[])
                            def pick(current, venue_id=venue["id"], value=option, selected_meal=meal_name):
                                return set_choice(current, venue_id, value, selected_meal)
                            button.click(pick, choices, choices)
        with gr.Row():
            with gr.Column():
                gr.Markdown("### Your picks")
                picks = gr.HTML(picks_html({}, {}, {}, []))
            with gr.Column():
                morning_count = gr.Radio(list(ACTIVITY_COUNTS), value="1", label="Activities between breakfast and lunch")
                afternoon_count = gr.Radio(list(ACTIVITY_COUNTS), value="1", label="Activities between lunch and dinner")
                generate = gr.Button("Generate itinerary", variant="primary")
        itinerary = gr.Markdown()

        def refresh_activities(output):
            options = [(item["name"], item["id"]) for item in output.get("activities", {}).get("recommendations", [])]
            return gr.CheckboxGroup(choices=options, value=[], visible=bool(options))

        result.change(refresh_activities, result, activity_choices, queue=False)
        gr.on(
            [result.change, saved.change, choices.change, activity_choices.change],
            picks_html, [result, saved, choices, activity_choices], picks, queue=False,
        )
        gr.on(
            [result.change, saved.change, choices.change, activity_choices.input, morning_count.input, afternoon_count.input],
            lambda: "", outputs=itinerary, queue=False,
        )
        generate.click(
            build_itinerary, [saved, result, choices, activity_choices, morning_count, afternoon_count],
            itinerary, api_name="generate_itinerary",
        )
        with gr.Accordion("Structured search results", open=False):
            results_json = gr.JSON()
        bind_form(form, reset_outputs=[result, choices])
        search.click(search_trip, [saved, snacks, photos], [result, status], concurrency_limit=1, api_name="search_trip")
        gr.on([result.change, saved.change], lambda output, preferences: output if preferences and output.get("trip_id") == preferences.get("trip_id") else {}, [result, saved], results_json, queue=False)
    demo.preference_defaults = form.defaults
    return demo


# Reuse the user's existing private environment path without displaying its contents.
load_dotenv(".env.local", override=False)
if env_file := os.getenv("TRAVEL_ENV_FILE"):
    load_dotenv(env_file, override=False)
load_dotenv(".env", override=False)
