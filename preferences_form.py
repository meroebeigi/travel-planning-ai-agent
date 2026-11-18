"""Standalone team form: collect -> validate -> share a preferences dictionary.

Run python preferences_form.py. No restaurant module or API key is required.
All three modules must validate the dictionary with shared.models.TripPreferences.
The full Gradio app imports these same conversion functions to avoid drift.
"""
from datetime import date, time
from uuid import uuid4
import gradio as gr
from pydantic import ValidationError
from shared.form_utils import amount, entries, local_timestamp
from shared.models import TripPreferences
from shared.validation import budget_warnings

MEALS = ("breakfast", "lunch", "dinner", "snacks")

CSS = """
.gradio-container { max-width:1180px !important; background:#faf9f6; }
.hero { background:linear-gradient(115deg,#075e66,#148786 65%,#ef9d65 140%); color:white; border-radius:24px; padding:32px; margin:12px 0 24px; }
.hero h1 { color:white; font-size:40px; margin:8px 0; }
.hero p { color:#efffff; } .kicker { letter-spacing:.16em; font-size:12px; }
"""


def build_preferences(values):
    """Convert UI values once; Pydantic remains the team's schema authority."""
    v = values
    money = lambda key: amount(str(v.get(key) or ""), key.replace("_", " "))
    def integer(key):
        value = float(v[key])
        if not value.is_integer():
            raise ValueError(key + " must be an integer")
        return int(value)
    arrival = date.fromisoformat(str(v["arrival_date"])[:10])
    departure = date.fromisoformat(str(v["departure_date"])[:10])
    accommodation = {"needed": bool(v["needed"])}
    if v["needed"]:
        accommodation.update(already_booked=v["hotel_booked"],
                             check_in_date=v["checkin"], check_out_date=v["checkout"])
        if v["hotel_booked"]:
            accommodation.update(name=v["hotel_name"] or None, address=v["hotel_address"] or None,
                                 booked_total_cost=money("stay_cost"),
                                 check_in_time=v["checkin_time"] or None,
                                 check_out_time=v["checkout_time"] or None)
        else:
            accommodation.update(types=v["hotel_types"], preferred_area=v["area"] or None,
                                 max_price_per_night=money("nightly"), rooms=integer("rooms"))
    flights = {}
    if v["mode"] == "flight":
        booked = {"Yes": True, "No": False}.get(v["flight_booked"])
        flights = {"already_booked": booked,
                   "booked_total_cost": money("flight_cost") if booked else None}
    meal_budgets = {}
    for meal in MEALS:
        if meal == "snacks" and not v["snack_budget"]:
            continue
        if str(v[meal + "_min"]).strip() or str(v[meal + "_max"]).strip():
            meal_budgets[meal] = {"minimum": money(meal + "_min"), "maximum": money(meal + "_max"),
                                  "strict_maximum": v[meal + "_strict"]}
    ages = [int(a.strip()) for a in v["ages"].split(",") if a.strip()]
    payload = {
        "schema_version": "1.2", "trip_id": "trip_" + uuid4().hex,
        "destination": {"city": v["city"], "country": v["country"], "timezone": v["zone"]},
        "travelers": {"adults": integer("adults"), "children": integer("children"), "child_ages": ages},
        "trip": {"arrival_at": local_timestamp(arrival, time.fromisoformat(v["arrival_time"]), v["zone"], "Arrival"),
                 "departure_at": local_timestamp(departure, time.fromisoformat(v["departure_time"]), v["zone"], "Departure"),
                 "arrival_location": v["arrival_location"], "departure_location": v["departure_location"],
                 "arrival_mode": v["mode"],
                 "destination_travel_total_cost": money("destination_cost") if v["mode"] != "flight" else None},
        "flights": flights, "accommodation": accommodation,
        "budget": {"currency": v["currency"], "total": money("total"), "includes_destination_travel": v["includes_travel"],
                   **{k: money(k) for k in ("accommodation_limit", "food_limit", "activities_limit", "transportation_limit")},
                   "flights_limit": money("flights_limit") if v["mode"] == "flight" and v["includes_travel"] else None},
        "food": {"cuisines": entries(v["cuisines"]), "dietary_restrictions": entries(v["diet"]),
                 "allergies": entries(v["allergies"]), "preferred_meal_budget": money("meal_budget"),
                 "meals_per_day": integer("meals"), "meal_budgets": meal_budgets},
        "interests": {"categories": v["interests"], "other": v["other"], "avoid": entries(v["avoid"])},
        "travel_style": {"pace": v["pace"], "transport": v["transport"],
                         "max_walking_minutes_per_day": integer("walking"),
                         "accessibility_needs": entries(v["accessibility"]), "must_visit": entries(v["must_visit"])},
        "notes": v["notes"],
    }
    return TripPreferences.model_validate(payload).model_dump(mode="json")



def save_preferences(values):
    try:
        saved = build_preferences(values)
        p = TripPreferences.model_validate(saved)
        status = f"Preferences saved for {p.destination.city}. Ready to discover places to eat."
        warnings = budget_warnings(p)
        if warnings:
            status += "\n" + "\n".join(warnings)
        return saved, saved, status, {}, {}, {}
    except (ValueError, TypeError, KeyError) as error:
        if isinstance(error, ValidationError):
            message = "; ".join(".".join(map(str, e["loc"])) + ": " + e["msg"] for e in error.errors())
        else:
            message = str(error)
        return {}, {}, "Please check your preferences: " + message, {}, {}, {}



def build_app():
    fields = {}
    with gr.Blocks(title="Wander · Shared travel preferences", analytics_enabled=False) as demo:
        saved = gr.State({})
        gr.HTML('<div class="hero"><div class="kicker">WANDER / TEAM PREFERENCES</div><h1>One trip. One shared format.</h1><p>Your starting point for accommodation, food and activities.</p></div>')
        gr.Markdown("Complete the four tabs and save. Copy the validated JSON for accommodation, restaurants and activities. This shared form makes no API calls.")

        def text(key, label, value="", **kwargs):
            fields[key] = gr.Textbox(label=label, value=value, **kwargs)
            return fields[key]

        def number(key, label, value, minimum=0, maximum=None):
            fields[key] = gr.Number(label=label, value=value, minimum=minimum, maximum=maximum, precision=0)
            return fields[key]

        def check(key, label, value=False):
            fields[key] = gr.Checkbox(label=label, value=value)
            return fields[key]

        def dropdown(key, label, options, value, multi=False):
            fields[key] = gr.Dropdown(label=label, choices=options, value=value, multiselect=multi)
            return fields[key]

        with gr.Tabs():
            with gr.Tab("🌍 Your trip"):
                gr.Markdown("### Where are we heading?")
                with gr.Row():
                    text("city", "Destination city", "Aarhus")
                    text("country", "Destination country", "Denmark")
                    text("zone", "IANA timezone", "Europe/Copenhagen", info="Confirm this when changing city or country.")
                with gr.Row():
                    number("adults", "Adults", 2, 1)
                    number("children", "Children", 0)
                    ages = text("ages", "Children's ages, comma-separated", visible=False)
                fields["children"].change(lambda n: gr.update(visible=n > 0), fields["children"], ages, queue=False)
                gr.Markdown("### Your arrival and departure")
                with gr.Row():
                    text("arrival_date", "Arrival date · YYYY-MM-DD", "2026-12-10")
                    text("arrival_time", "Arrival time · HH:MM", "10:00")
                    text("arrival_location", "Arrival location", "Aarhus Central Station")
                with gr.Row():
                    text("departure_date", "Departure date · YYYY-MM-DD", "2026-12-13")
                    text("departure_time", "Departure time · HH:MM", "18:00")
                    text("departure_location", "Departure location", "Aarhus Central Station")
                mode = dropdown("mode", "Arrival mode", ["train", "flight", "bus", "car", "other"], "train")
                destination_cost = text("destination_cost", "Travel to/from destination total cost · optional")
                with gr.Group(visible=False) as flight_group:
                    dropdown("flight_booked", "Flights already booked?", ["Choose", "Yes", "No"], "Choose")
                    text("flight_cost", "Booked flights total cost · optional")
                    gr.Markdown("Flight search is outside this prototype; enter booked or intended arrival/departure details.")
                mode.change(lambda m: (gr.update(visible=m == "flight"), gr.update(visible=m != "flight")), mode, [flight_group, destination_cost], queue=False)
            with gr.Tab("🏡 Stay & budget"):
                needed = check("needed", "Accommodation needed", True)
                with gr.Group() as stay_group:
                    booked = check("hotel_booked", "Accommodation already booked")
                    with gr.Row():
                        text("checkin", "Check-in date · YYYY-MM-DD", "2026-12-10")
                        text("checkout", "Check-out date · YYYY-MM-DD", "2026-12-13")
                    with gr.Group(visible=False) as booked_group:
                        text("hotel_name", "Hotel name")
                        text("hotel_address", "Hotel address")
                        text("stay_cost", "Booked accommodation whole-stay cost · optional")
                        with gr.Row():
                            text("checkin_time", "Check-in time · HH:MM · optional")
                            text("checkout_time", "Check-out time · HH:MM · optional")
                    with gr.Group() as hotel_search:
                        dropdown("hotel_types", "Accommodation types", ["hotel", "hostel", "apartment", "guesthouse", "other"], ["hotel"], True)
                        text("area", "Preferred area · optional")
                        with gr.Row():
                            text("nightly", "Maximum price per night for all rooms", "800")
                            number("rooms", "Rooms", 1, 1)
                    booked.change(lambda b: (gr.update(visible=b), gr.update(visible=not b)), booked, [booked_group, hotel_search], queue=False)
                needed.change(lambda n: gr.update(visible=n), needed, stay_group, queue=False)
                gr.Markdown("### Travel budget\nTrip totals cover all travelers; meal ranges below are per person.")
                with gr.Row():
                    dropdown("currency", "Currency", ["DKK", "EUR", "USD", "GBP", "SEK", "NOK"], "DKK")
                    text("total", "Maximum total trip budget", "6000")
                check("includes_travel", "Total includes travel to/from destination")
                with gr.Accordion("Optional whole-trip budget ceilings", open=False):
                    for key, label in (("flights_limit", "Flights"), ("accommodation_limit", "Accommodation"), ("food_limit", "Food"), ("activities_limit", "Activities"), ("transportation_limit", "Local transport")):
                        text(key, label + " whole-trip ceiling", "1600" if key == "food_limit" else "")
            with gr.Tab("🍋 Food & flavors"):
                with gr.Row():
                    text("cuisines", "Preferred cuisines, comma-separated")
                    text("diet", "Required diets, comma-separated", "vegetarian")
                    text("allergies", "Allergies, comma-separated")
                gr.Markdown("Allergy safety needs direct restaurant confirmation. General venue ranges are not meal-specific prices.")
                for meal in MEALS:
                    if meal == "snacks":
                        snack_budget = check("snack_budget", "Set a snack budget", True)
                    with gr.Group() as range_group:
                        with gr.Row():
                            text(meal + "_min", meal.title() + " minimum / person", "50")
                            text(meal + "_max", meal.title() + " maximum / person", "300")
                        check(meal + "_strict", "Only include ranges fully within the " + meal + " maximum")
                    if meal == "snacks":
                        snack_budget.change(lambda s: gr.update(visible=s), snack_budget, range_group, queue=False)
                with gr.Accordion("Additional meal preferences", open=False):
                    text("meal_budget", "Legacy whole-party meal target · optional")
                    number("meals", "Meals per day", 3, 1, 5)
            with gr.Tab("✨ Interests & travel style"):
                dropdown("interests", "Interests", ["museums", "history", "architecture", "nature", "shopping", "nightlife", "adventure", "local_experiences", "other"], ["history", "architecture"], True)
                text("other", "Other interests")
                text("avoid", "Things to avoid, comma-separated")
                with gr.Row():
                    dropdown("pace", "Travel pace", ["relaxed", "balanced", "busy"], "balanced")
                    dropdown("transport", "Transport", ["walking", "public_transit", "taxi", "bicycle", "car"], ["walking", "public_transit"], True)
                    number("walking", "Maximum walking minutes per day", 90)
                text("accessibility", "Accessibility needs, comma-separated")
                text("must_visit", "Must-visit places, comma-separated")
                text("notes", "Trip notes", lines=2)
        save = gr.Button("Save preferences", variant="primary")
        status = gr.Textbox(label="Trip status", value="Review the Aarhus defaults or enter your destination, then save.", interactive=False)
        with gr.Accordion("Shared preferences JSON", open=False):
            preferences_json = gr.JSON(label="The same validated object is available to all team modules")
        keys = list(fields)
        save.click(lambda *args: save_preferences(dict(zip(keys, args)))[:3],
                   list(fields.values()), [saved, preferences_json, status])
        gr.on(triggers=[component.input for component in fields.values()],
              fn=lambda: ({}, {}, "Preferences changed. Save again before using the JSON."),
              outputs=[saved, preferences_json, status], queue=False)
    demo.preference_defaults = {key: component.value for key, component in fields.items()}
    return demo


if __name__ == "__main__":
    build_app().launch(server_name="127.0.0.1", server_port=7861, share=False,
                       run_history=False, css=CSS,
                       theme=gr.themes.Soft(primary_hue="teal", secondary_hue="orange"))
