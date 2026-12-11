"""One reusable form: layout, conversion and validation for both Gradio apps.

shared/models.py defines the schema. render_form builds the inputs once;
bind_form connects save/invalidation. Neither function searches or calls an LLM.
"""
import copy
from dataclasses import dataclass
from datetime import date, time, datetime
from typing import Any
from uuid import uuid4
import gradio as gr
from pydantic import ValidationError
from shared.form_utils import amount, entries, local_timestamp
from shared.models import TripPreferences
from shared.validation import budget_warnings

import json
import requests
import logging

from modules.activities.ui import (
    INITIAL_ACTIVITY_STATE,
    discover_activities,
    build_activities_tab,
)

from modules.activities.schemas import (
    Activity,
    ItineraryPlanningInput,
    RecommendedRestaurant,
    RestaurantOption,
    RestaurantPreference,
    TripPreferences as ActivityTripPreferences,
)
from html import escape
from ui.itinerary_export import export_itinerary_pdf, export_itinerary_docx, export_meal_plan
from modules.activities.trip_cost import trip_cost_summary
from modules.activities.itinerary import generate_itinerary
from modules.activities.itinerary_renderer import render_itinerary_html

from modules.restaurants.ui import build_restaurants_tab

from modules.accommodation.ui import build_accommodation_tab, stay_details

logger = logging.getLogger(__name__)

MEALS = ("breakfast", "lunch", "dinner", "snacks")

CSS = """
.gradio-container { max-width:1180px !important; background:#faf9f6; }
.hero { background:linear-gradient(115deg,#075e66,#148786 65%,#ef9d65 140%); color:white; border-radius:24px; padding:32px; margin:12px 0 24px; }
.hero h1 { color:white; font-size:40px; margin:8px 0; }
.hero p { color:#efffff; } .kicker { letter-spacing:.16em; font-size:12px; }

.accommodation-card {
    background: white;
    border: 1px solid #e5e3dd;
    border-radius: 14px;
    padding: 18px;
    margin: 12px 0;
}

.accommodation-card h3 {
    margin: 0 0 8px;
    color: #075e66;
}

.accommodation-prices {
    display: flex;
    flex-wrap: wrap;
    gap: 28px;
    margin: 16px 0;
}

.accommodation-prices div {
    display: flex;
    flex-direction: column;
    gap: 4px;
}

.accommodation-prices small,
.accommodation-disclaimer {
    color: #777;
}

.accommodation-explanation {
    font-size: 13px;
}

.accommodation-card a {
    color: #087c80;
    font-weight: 600;
}

.accommodation-warnings {
    color: #805d28;
    font-size: 13px;
}

/* Restaurant recommendations */

.restaurant-results {
    display: flex;
    flex-direction: column;
    gap: 16px;
}

.restaurant-card {
    background: white;
    border: 1px solid #e5e3dd;
    border-radius: 14px;
    padding: 18px;
    margin: 12px 0;
}

.restaurant-card h3 {
    color: #075e66;
    margin: 0 0 8px;
}

.restaurant-card p {
    margin: 6px 0;
}

.restaurant-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    margin: 12px 0;
}

.restaurant-meta div {
    display: flex;
    flex-direction: column;
    gap: 4px;
}

.restaurant-meta small {
    color: #777;
}

.restaurant-card a {
    color: #087c80;
    font-weight: 600;
}

.restaurant-warning {
    color: #805d28;
    font-size: 13px;
    margin: 8px 0;
}

.restaurant-summary {
    color: #555;
    margin-bottom: 16px;
}

.restaurant-meal-section {
    margin: 20px 0;
}

.restaurant-meal-section h3 {
    color: #075e66;
}
"""


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"




def search_locations(
    app_state: dict[str, Any] | None,
    evt: gr.KeyUpData,
):
    """Search for destinations as the user types."""

    query = (evt.input_value or "").strip()

    if len(query) < 2:
        return gr.update(choices=[], value=None), {}

    try:
        response = requests.get(
            GEOCODING_URL,
            params={
                "name": query,
                "count": 10,
                "language": "en",
                "format": "json",
            },
            timeout=10,
        )
        response.raise_for_status()

        results = response.json().get("results") or []
        locations = {}

        for item in results:
            if not item.get("name") or not item.get("country") or not item.get("timezone"):
                continue

            location_id = str(item["id"])

            parts = [
                item["name"],
                item.get("admin1"),
                item.get("country"),
            ]

            locations[location_id] = {
                "city": item["name"],
                "latitude": item.get("latitude"), "longitude": item.get("longitude"),
                "country": item["country"],
                "timezone": item["timezone"],
                "label": ", ".join(part for part in parts if part),
            }

        choices = [
            (location["label"], location_id)
            for location_id, location in locations.items()
        ]

        return gr.update(choices=choices, value=None), locations

    except requests.RequestException:
        logger.exception("Destination search failed for query: %s", query)
        return gr.update(choices=[], value=None), {}


def select_location(
    location_id: str | None,
    locations: dict[str, Any] | None,
):
    """Populate the destination fields after selection."""

    location = (locations or {}).get(str(location_id))

    if not location:
        return "", "", ""

    return (
        location["city"],
        location["country"],
        location["timezone"],
    )

def run_activity_discovery(
    destination_id,
    destination_data,
    state,
    *values,
):
    location = (destination_data or {}).get(str(destination_id))

    if not location:
        yield "Please select a destination first.", state
        return

    preferences = collect_trip_preferences(*values)


    preferences["traveling_with_kids"] = (
        float(preferences["children"] or 0) > 0
    )

    # Convert form values to the expected types.
    '''preferences["traveling_with_kids"] = (
        float(preferences["traveling_with_kids"] or 0) > 0
    )'''
    preferences["things_to_avoid"] = entries(
        preferences["things_to_avoid"] or ""
    )
    preferences["accessibility_needs"] = entries(
        preferences["accessibility_needs"] or ""
    )
    preferences["must_visit_places"] = entries(
        preferences["must_visit_places"] or ""
    )
    preferences["meals_per_day"] = int(
        preferences["meals_per_day"] or 3
    )

    yield from discover_activities(
        destination=location["label"],
        activity_state=state,
        trip_preferences=preferences,
    )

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
                 "arrival_mode": v["mode"], "departure_mode": v["departure_mode"],
                 "destination_travel_total_cost": money("destination_cost")},
        "accommodation": accommodation,
        "budget": {"currency": v["currency"], "total": money("total"), "includes_destination_travel": v["includes_travel"],
                   **{k: money(k) for k in ("accommodation_limit", "food_limit", "activities_limit", "transportation_limit")}},
                   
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

def collect_trip_preferences(*values):
    field_names = [
        "children",
        "adults",
        "arrival_date",
        "arrival_time",
        "arrival_location",
        "departure_date",
        "departure_time",
        "departure_location",
        "arrival_mode",
        "departure_mode",
        "preferred_area",
        "currency",
        "activities_budget",
        "interests",
        "things_to_avoid",
        "meals_per_day",
        "travel_pace",
        "preferred_transport",
        "accessibility_needs",
        "must_visit_places",
        "additional_notes",
    ]

    if len(values) != len(field_names):
        raise ValueError(
            f"Expected {len(field_names)} preference values, "
            f"received {len(values)}."
        )

    return dict(zip(field_names, values))

def build_activity_preferences(saved_preferences: dict[str, Any]):
    """Convert shared trip preferences into the activity planning schema."""

    data = saved_preferences

    destination = data.get("destination", {})
    travelers = data.get("travelers", {})
    trip = data.get("trip", {})
    accommodation = data.get("accommodation", {})
    budget = data.get("budget", {})
    food = data.get("food", {})
    interests = data.get("interests", {})
    travel_style = data.get("travel_style", {})

    def parse_datetime(value):
        if not value:
            return None

        parsed = datetime.fromisoformat(value)
        return parsed

    arrival = parse_datetime(trip.get("arrival_at"))
    departure = parse_datetime(trip.get("departure_at"))

    return ActivityTripPreferences.model_validate({
        "adults": travelers.get("adults", 1),
        "children": travelers.get("children", 0),

        "arrival_date": arrival.date() if arrival else None,
        "arrival_time": arrival.time().replace(tzinfo=None) if arrival else None,
        "arrival_location": trip.get("arrival_location"),
        "departure_date": departure.date() if departure else None,
        "departure_time": departure.time().replace(tzinfo=None) if departure else None,
        "departure_location": trip.get("departure_location"),
        "arrival_mode": trip.get("arrival_mode"),

        "travel_cost": trip.get("destination_travel_total_cost"),
        "budget_includes_travel": budget.get("includes_destination_travel", False),

        "accommodation_needed": accommodation.get("needed", False),
        "accommodation_name": accommodation.get("name"),
        "accommodation_address": accommodation.get("address"),
        "accommodation_booked": accommodation.get("already_booked", False),
        "checkin_date": accommodation.get("check_in_date"),
        "checkout_date": accommodation.get("check_out_date"),
        "accommodation_types": accommodation.get("types", []),
        "preferred_area": accommodation.get("preferred_area"),
        "accommodation_price": accommodation.get("max_price_per_night"),
        "rooms": accommodation.get("rooms"),

        "currency": budget.get("currency"),
        "total_budget": budget.get("total"),
        "accommodation_budget": budget.get("accommodation_limit"),
        "food_budget": budget.get("food_limit"),
        "activities_budget": budget.get("activities_limit"),
        "transport_budget": budget.get("transportation_limit"),
        "food_budget_per_meal": food.get("preferred_meal_budget"),

        "interests": (
            interests.get("categories", [])
            + ([interests["other"]] if interests.get("other") else [])
        ),
        "things_to_avoid": interests.get("avoid", []),
        "preferred_cuisines": food.get("cuisines", []),
        "dietary_restrictions": food.get("dietary_restrictions", []),
        "allergies": food.get("allergies", []),

        "meals_per_day": food.get("meals_per_day", 3),
        "travel_pace": travel_style.get("pace"),
        "preferred_transport": travel_style.get("transport", []),
        "walking_minutes": travel_style.get("max_walking_minutes_per_day"),
        "accessibility_needs": travel_style.get("accessibility_needs", []),
        "must_visit_places": travel_style.get("must_visit", []),
        "additional_notes": data.get("notes"),
    })


def build_recommended_restaurants(
    restaurant_state,
    restaurant_records,
    meal_picks,
):
    """Convert restaurant recommendations and user ratings into itinerary models."""

    preference_mapping = {
        "Absolutely!": RestaurantPreference.WANT_TO_VISIT,
        "Sounds good": RestaurantPreference.WANT_TO_VISIT,
        "Maybe": RestaurantPreference.MAYBE,
        "Not this time": RestaurantPreference.NOT_INTERESTED,
        "Want to visit": RestaurantPreference.WANT_TO_VISIT,
        "Not interested": RestaurantPreference.NOT_INTERESTED,
    }

    def get_preference(value):
        if isinstance(value, RestaurantPreference):
            return value

        return preference_mapping.get(
            value,
            RestaurantPreference.MAYBE,
        )

    # Collect the user's ratings, indexed by restaurant ID.
    preferences_by_id = {}

    for selections in meal_picks:
        for restaurant_id, rating in (selections or {}).items():
            preferences_by_id[str(restaurant_id)] = get_preference(rating)

    # Collect meal suggestions and their associated meal types.
    meal_venues = {}
    meal_services_by_id = {}

    for meal, group in (restaurant_records or {}).get("meals", {}).items():
        meal_type = "snack" if meal == "snacks" else meal

        for option in group.get("options", []):
            venue = option.get("restaurant") or {}
            restaurant_id = str(venue.get("id") or "")

            if not restaurant_id:
                continue

            meal_venues[restaurant_id] = venue
            meal_services_by_id.setdefault(
                restaurant_id, set()
            ).add(meal_type)

    # Start with the general restaurant recommendations.
    recommendations = (
        (restaurant_state or {})
        .get("restaurants", {})
        .get("recommendations", [])
    )

    items_by_id = {}

    for item in recommendations:
        restaurant_id = str(item.get("id") or uuid4())
        items_by_id[restaurant_id] = item

    # Include meal suggestions that the user explicitly rated,
    # even if they are absent from the general recommendations.
    for restaurant_id, venue in meal_venues.items():
        if restaurant_id in preferences_by_id:
            items_by_id.setdefault(restaurant_id, venue)

    recommended = []

    for restaurant_id, item in items_by_id.items():
        coordinates = item.get("coordinates") or {}

        cuisine = item.get("cuisine") or []
        if isinstance(cuisine, list):
            cuisine = ", ".join(str(value) for value in cuisine)
        else:
            cuisine = str(cuisine)

        opening_hours = item.get("opening_hours")
        if isinstance(opening_hours, dict):
            opening_hours = json.dumps(
                opening_hours,
                ensure_ascii=False,
            )
        elif opening_hours is not None:
            opening_hours = str(opening_hours)

        # Explicit UI ratings take priority over any existing preference.
        preference = preferences_by_id.get(
            restaurant_id,
            get_preference(item.get("preference")),
        )

        restaurant = RestaurantOption(
            name=item.get("name") or "Unnamed venue",
            address=item.get("address") or "",
            source_url=(
                item.get("source_url")
                or item.get("website")
                or ""
            ),
            cuisine=cuisine or None,
            currency=item.get("currency"),
            rating=item.get("rating") or item.get("google_rating"),
            opening_hours=opening_hours,
            latitude=coordinates.get("latitude"),
            longitude=coordinates.get("longitude"),
        )

        meal_services_data = item.get("meal_services") or {}

        meal_services = {
            meal
            for meal, status in meal_services_data.items()
            if str(status).strip().lower() == "yes"
        }

        meal_services.update(
            meal_services_by_id.get(restaurant_id, set())
        )

        recommended.append(
            RecommendedRestaurant(
                id=restaurant_id,
                restaurant=restaurant,
                preference=preference,
                meal_services=sorted(meal_services),
            )
        )

    return recommended


def run_itinerary_generation(
    saved_preferences,
    destination_data,
    destination_id,
    restaurant_state,
    activity_state, restaurant_records=None, morning_count=1, afternoon_count=1, *meal_picks, selected_hotel=None,
):
    """Generate and render the itinerary."""

    state = copy.deepcopy(activity_state or INITIAL_ACTIVITY_STATE)
    state.pop("downloads", None)
    location = (destination_data or {}).get(str(destination_id))

    if not location:
        yield "Please select a destination first.", "", state
        return

    if not saved_preferences:
        yield "Please save your trip preferences first.", "", state
        return

    hotel = (selected_hotel or {}).get("hotel") if (selected_hotel or {}).get("trip_id") == saved_preferences["trip_id"] else None
    if hotel:
        saved_preferences = copy.deepcopy(saved_preferences)
        saved_preferences["accommodation"].update(name=hotel["name"], address=hotel.get("address"))
    stay = stay_details(saved_preferences, hotel)
    stay_html = "".join(f"<p>{escape(line)}</p>" for line in stay)
    selected = state.get("selected_activities", [])

    if selected and state.get("destination") != location["label"]:
        yield "Discover activities for the current destination first.", "", state
        return
    if not selected and restaurant_records and restaurant_records.get("trip_id") == saved_preferences["trip_id"] and any(meal_picks):
        from agent.meal_slot_fallback import build_itinerary
        choices = {
            meal: {
                restaurant_id: "Want to visit"
                for restaurant_id, rating in (selections or {}).items()
                if rating != "Not this time"
            }
            for meal, selections in zip(MEALS, meal_picks)
        }
        draft = build_itinerary(saved_preferences, restaurant_records, choices, [], "0", "0")
        state["downloads"] = export_meal_plan([*stay, *draft.splitlines()])
        yield "Meal itinerary ready.", stay_html + "<pre>" + escape(draft) + "</pre>", state
        return
    if not selected and (hotel or saved_preferences["accommodation"].get("already_booked")):
        state["downloads"] = export_meal_plan(stay)
        yield "Stay itinerary ready.", stay_html, state
        return
    if not selected:
        yield (
            "Please classify at least one activity before generating "
            "your itinerary. 'Maybe' is also a valid selection.",
            "", state
        )
        return

    try:
        preferences = build_activity_preferences(saved_preferences)

        activities = [
            Activity.model_validate(activity)
            for activity in selected
        ]

        selected_meals = {}
        if restaurant_records and restaurant_records.get("trip_id") == saved_preferences["trip_id"]:
            for meal, ids in zip(MEALS, meal_picks):
                venues = restaurant_records["meals"].get(meal, {}).get("options", [])
                selected_meals["snack" if meal == "snacks" else meal] = [
                    {"name": v["name"], "address": v.get("address") or "", "source_url": v.get("source_url") or "",
                     **(v.get("coordinates") or {})}
                    for option in venues for v in [option["restaurant"]] if v["id"] in (ids or [])
                ]

        valid_restaurant_records = (
            restaurant_records
            if restaurant_records
            and restaurant_records.get("trip_id") == saved_preferences["trip_id"]
            else {}
        )

        restaurants = build_recommended_restaurants(
            restaurant_state,
            valid_restaurant_records,
            meal_picks,
        )
        
        planning_input = ItineraryPlanningInput(
            destination=location["label"],
            timezone=location["timezone"],
            preferences=preferences,
            activities=activities,
            restaurants=restaurants,
        )

        yield "Preparing your itinerary...", "", state

        itinerary = None
        unscheduled_activities = {}

        for result in generate_itinerary(planning_input):
            if isinstance(result, str):
                yield result, "", state
            else:
                itinerary, unscheduled_activities = result

        if itinerary is None:
            yield "Itinerary generation did not return a result.", "", state
            return
        
        state["itinerary"] = itinerary.model_dump(mode="json")
        state["unscheduled_activities"] = {
            preference.value: [
                activity.model_dump(mode="json")
                if hasattr(activity, "model_dump")
                else activity
                for activity in activities
            ]
            for preference, activities in unscheduled_activities.items()
        }

        

        summary = [*stay, *trip_cost_summary(itinerary, saved_preferences, hotel)]
        state["downloads"] = (export_itinerary_pdf(itinerary, unscheduled_activities, summary),
                              export_itinerary_docx(itinerary, unscheduled_activities, summary))
        yield (
            "Itinerary generated successfully!",
            stay_html + render_itinerary_html(itinerary, unscheduled_activities, saved_preferences, selected_hotel=hotel),
            state,
        )
    except (ValidationError, ValueError, TypeError) as error:
        logger.exception("Invalid itinerary planning input")
        yield f"Could not prepare the itinerary: {error}", "", state

    except Exception as error:
        logger.exception("Itinerary generation failed")
        yield f"Itinerary generation failed: {error}", "", state

        

def save_preferences(values):
    try:
        saved = build_preferences(values)
        p = TripPreferences.model_validate(saved)
        status = (
            f"Preferences saved for {p.destination.city}. "
            "Ready to discover places to eat, activities and generate your itinerary."
        )
        warnings = budget_warnings(p)
        if warnings:
            status += "\n" + "\n".join(warnings)
        return saved, saved, status
    except (ValueError, TypeError, KeyError) as error:
        if isinstance(error, ValidationError):
            message = "; ".join(".".join(map(str, e["loc"])) + ": " + e["msg"] for e in error.errors())
        else:
            message = str(error)
        return {}, {}, "Please check your preferences: " + message



@dataclass
class PreferencesForm:
    fields: dict
    saved: gr.State
    save: gr.Button
    status: gr.Textbox
    preferences_json: gr.JSON | None
    restaurant_results: gr.HTML | None = None
    accommodation_status: Any = None
    accommodation_results: gr.HTML | None = None

    @property
    def defaults(self):
        return {key: component.value for key, component in self.fields.items()}


def bind_form(form, reset_outputs=()):
    keys = list(form.fields)

    json_outputs = (
        [form.preferences_json]
        if form.preferences_json is not None
        else []
    )

    reset_outputs = list(reset_outputs)

    if form.restaurant_results is not None:
        reset_outputs.append(form.restaurant_results)

    if form.accommodation_status is not None:
        reset_outputs.append(form.accommodation_status)

    if form.accommodation_results is not None:
        reset_outputs.append(form.accommodation_results)

    outputs = [
        form.saved,
        *json_outputs,
        form.status,
        *reset_outputs,
    ]

    def save(previous, *values):
        saved, payload, status = save_preferences(
            dict(zip(keys, values))
        )

        if previous and saved and dict(saved, trip_id=previous["trip_id"]) == previous:
            return (gr.skip(), *([gr.skip()] if json_outputs else []), status,
                    *(gr.skip() for _ in reset_outputs))

        return (
            saved,
            *([payload] if json_outputs else []),
            status,
            *(
                "" if output in (
                    form.restaurant_results,
                    form.accommodation_status,
                    form.accommodation_results,
                ) else {}
                for output in reset_outputs
            ),
        )

    def invalidate():
        message = (
            "Preferences changed. Save again to use your updated details."
        )

        return (
            {},
            *([{}] if json_outputs else []),
            message,
            *(
                "" if output in (
                    form.restaurant_results,
                    form.accommodation_status,
                    form.accommodation_results,
                ) else {}
                for output in reset_outputs
            ),
        )

    form.save.click(
        save,
        [form.saved, *form.fields.values()],
        outputs,
    )

    gr.on(
        triggers=[
            component.input
            for component in form.fields.values()
        ],
        fn=invalidate,
        outputs=outputs,
        queue=False,
    )


def render_form():
    """Build the only preferences layout inside either Gradio application."""
    fields = {}
    with gr.Blocks(title="Wander · Shared travel preferences", analytics_enabled=False) as demo:
        saved = gr.State({})
        activity_state = gr.State(INITIAL_ACTIVITY_STATE.copy())
        saved.change(
            lambda: INITIAL_ACTIVITY_STATE.copy(),
            outputs=activity_state,
        )
        gr.HTML('<div class="hero"><div class="kicker">WANDER / TEAM PREFERENCES</div><h1>One trip. One shared format.</h1><p>Your starting point for accommodation, food and activities.</p></div>')
        gr.Markdown("Save your trip, choose restaurants and activities, then generate your itinerary.")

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

                default_city = {"city": "Aarhus", "country": "Denmark", "timezone": "Europe/Copenhagen", "label": "Aarhus, Denmark"}
                destination_data = gr.State({"aarhus": default_city})

                with gr.Row():
                    destination = gr.Dropdown(
                        label="Search destination",
                        choices=[(default_city["label"], "aarhus")],
                        value="aarhus",
                        interactive=True,
                        filterable=True,
                        allow_custom_value=False,
                        scale=2,
                    )

                    fields["city"] = gr.Textbox(
                        label="Destination city", value=default_city["city"],
                        interactive=False,
                        scale=1,
                    )

                    fields["country"] = gr.Textbox(
                        label="Destination country", value=default_city["country"],
                        interactive=False,
                        scale=1,
                    )

                    fields["zone"] = gr.Textbox(
                        label="IANA timezone", value=default_city["timezone"],
                        interactive=False,
                        scale=1,
                    )

                destination.key_up(
                    fn=search_locations,
                    inputs=[destination_data],
                    outputs=[destination, destination_data],
                    trigger_mode="always_last",
                    show_progress="hidden",
                )

                destination.change(
                    fn=select_location,
                    inputs=[destination, destination_data],
                    outputs=[
                        fields["city"],
                        fields["country"],
                        fields["zone"],
                    ],
                    show_progress="hidden",
                )

                with gr.Row():
                    number("adults", "Adults", 2, 1)
                    number("children", "Children", 0)
                    ages = text("ages", "Children's ages, comma-separated", visible=False)
                fields["children"].change(lambda n: gr.update(visible=n > 0), fields["children"], ages, queue=False)
                gr.Markdown("### Your arrival and departure")
                with gr.Row():
                    text("arrival_date", "Arrival date · YYYY-MM-DD", "2026-12-10")
                    text("arrival_time", "Arrival time · HH:MM", "10:00")
                    text("arrival_location", "Arrival location", "Central Station")
                with gr.Row():
                    text("departure_date", "Departure date · YYYY-MM-DD", "2026-12-13")
                    text("departure_time", "Departure time · HH:MM", "18:00")
                    text("departure_location", "Departure location", "Central Station")
                mode = dropdown("mode", "Arrival mode", ["train", "bus", "car", "other"], "train")
                departure_mode = dropdown("departure_mode", "Departure mode", ["train", "bus", "car", "other"], "train")
                                
                destination_cost = text("destination_cost", "Travel to/from destination total cost · optional")
            with gr.Tab("🏡 Stay & budget"):
                gr.Markdown("### Trip budget\nSet one budget for all travelers across the entire trip.")
                with gr.Row():
                    dropdown("currency", "Currency", ["DKK", "EUR", "USD", "GBP", "SEK", "NOK"], "DKK")
                    text("total", "Maximum total trip budget", "6000")
                check("includes_travel", "Total includes travel to/from destination")
                with gr.Accordion("Optional whole-trip budget ceilings", open=False):
                    for key, label in (("accommodation_limit", "Accommodation"), ("food_limit", "Food"), ("activities_limit", "Activities"), ("transportation_limit", "Local transport")):
                        text(key, label + " whole-trip ceiling", "")
                gr.Markdown("### Your stay")
                needed = check("needed", "Accommodation needed", True)
                with gr.Group() as stay_group:
                    booked = check("hotel_booked", "Accommodation already booked")
                    with gr.Row():
                        text("checkin", "Check-in date · YYYY-MM-DD", "2026-12-10")
                        text("checkout", "Check-out date · YYYY-MM-DD", "2026-12-13")
                    with gr.Group(visible=False) as booked_group:
                        gr.Markdown("#### Your reservation\nTo search for hotels instead, clear **Accommodation already booked**.")
                        text("hotel_name", "Hotel name")
                        text("hotel_address", "Hotel address")
                        text("stay_cost", "Booked accommodation whole-stay cost · optional")
                        with gr.Row():
                            text("checkin_time", "Check-in time · HH:MM · optional")
                            text("checkout_time", "Check-out time · HH:MM · optional")
                    with gr.Group() as hotel_search:
                        gr.Markdown("#### Find accommodation")
                        dropdown("hotel_types", "Accommodation types", ["hotel", "hostel", "apartment", "guesthouse", "other"], ["hotel"], True)
                        text("area", "Neighborhood or landmark · optional (e.g. Union Station)")
                        with gr.Row():
                            text("nightly", "Maximum price per night for all rooms", "800")
                            number("rooms", "Rooms", 1, 1)
                        gr.Markdown("Search within 5 km of the city centre or 3 km of your preferred area. Save preferences before searching.")
                        accommodation_status, accommodation_results, hotel_choice, hotel_records = build_accommodation_tab(saved, destination_data, destination)
                    '''gr.Markdown("####Add your choice of Accomodation/Hotel name or address")
                    preferred_area = gr.Textbox(
                        label="Accomodation/Hotel namde or address ",
                    )'''
                    booked.change(lambda b: (gr.update(visible=b), gr.update(visible=not b)), booked, [booked_group, hotel_search], queue=False)
                stay_skipped = gr.Markdown("Select **Accommodation needed** to search for hotels or enter a reservation.", visible=False)
                needed.change(lambda n: (gr.update(visible=n), gr.update(visible=not n)), needed, [stay_group, stay_skipped], queue=False)
            with gr.Tab("🍽️ Food & restaurants"):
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
                restaurant_status, restaurant_results, restaurant_state, restaurant_records, meal_picks = (
                    build_restaurants_tab(saved)
                )

                with gr.Row():
                    morning_count = gr.Radio([0, 1, 2, 3], value=1, label="Activities between breakfast and lunch")
                    afternoon_count = gr.Radio([0, 1, 2, 3], value=1, label="Activities between lunch and dinner")
            with gr.Tab("✨ Interests & travel style"):
                dropdown("interests", "Interests", ["museums", "history", "architecture", "nature", "shopping", "nightlife", "adventure", "local_experiences", "other"], ["history", "architecture"], True)
                text("other", "Other interests")
                text("avoid", "Things to avoid, comma-separated")
                with gr.Row():
                    dropdown("pace", "Travel pace", ["relaxed", "balanced", "busy"], "balanced")
                    dropdown("transport", "Transport", ["walking", "public_transit", "taxi", "bicycle", "car"], ["walking", "public_transit"], True)
                    number("walking", "Maximum walking minutes per day", 240)
                text("accessibility", "Accessibility needs, comma-separated")
                text("must_visit", "Must-visit places, comma-separated")
                text("notes", "Trip notes", lines=2)
                gr.Markdown("### Your itinerary")

                discover_button = gr.Button(
                    "Discover activities",
                    variant="primary",
                )

            (
                activity_status,
                generate_button,
                itinerary_status,
                itinerary_html, pdf, word,
            ) = build_activities_tab(activity_state)

        discover_button.click(
        fn=run_activity_discovery,
        inputs=[
            destination,
            destination_data,
            activity_state,
            fields["children"],
            fields["adults"],
            fields["arrival_date"],
            fields["arrival_time"],
            fields["arrival_location"],
            fields["departure_date"],
            fields["departure_time"],
            fields["departure_location"],
            fields["mode"],
            fields["departure_mode"],
            fields["area"],
            fields["currency"],
            fields["activities_limit"],
            fields["interests"],
            fields["avoid"],
            fields["meals"],
            fields["pace"],
            fields["transport"],
            fields["accessibility"],
            fields["must_visit"],
            fields["notes"],
        ],
        outputs=[activity_status, activity_state],
        )

        def generate_with_hotel(key, records, *inputs):
            (
                saved_preferences,
                destination_data,
                destination_id,
                restaurant_state,
                activity_state,
                restaurant_records,
                morning_count,
                afternoon_count,
                *meal_choices,
            ) = inputs

            hotel = {
                "trip_id": (records or {}).get("trip_id"),
                "hotel": (records or {}).get("hotels", {}).get(key),
            }

            

            for message, markup, state in run_itinerary_generation(
                saved_preferences,
                destination_data,
                destination_id,
                restaurant_state,
                activity_state,
                restaurant_records,
                morning_count,
                afternoon_count,
                *meal_choices,
                selected_hotel=hotel,
            ):
                files = state.get("downloads", (None, None))
                yield (
                    message,
                    markup,
                    state,
                    *(gr.update(value=f, visible=bool(f)) for f in files),
                )

        generate_button.click(
            fn=generate_with_hotel,
            inputs=[
                hotel_choice, hotel_records,
                saved,
                destination_data,
                destination,
                restaurant_state, 
                activity_state, restaurant_records, morning_count, afternoon_count, *meal_picks,
            ],
            outputs=[
                itinerary_status,
                itinerary_html,
                activity_state, pdf, word,
            ],
        )

        save = gr.Button("Save preferences", variant="primary")
        status = gr.Textbox(label="Trip status", value="Enter your destination, then save.", interactive=False)
        preferences_json = None
        return PreferencesForm(
            fields,
            saved,
            save,
            status,
            preferences_json,
            restaurant_results,
            accommodation_status,
            accommodation_results,
        )



def build_app():
    """Standalone team form; no discovery or model credentials needed."""
    with gr.Blocks(title="Wander · Shared travel preferences", analytics_enabled=False) as demo:
        form = render_form()
        bind_form(form)
    demo.preference_defaults = form.defaults
    return demo
