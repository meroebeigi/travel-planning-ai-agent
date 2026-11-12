"""Preferences form: no LLM or paid service required."""
import json
from uuid import uuid4
import streamlit as st
from pydantic import ValidationError
from shared.models import TripPreferences
from shared.validation import validate_preferences, budget_warnings
from shared.form_utils import entries, amount, local_timestamp
from agent.memory import PREFERENCES, RESULTS, ITINERARY, REVISION_HISTORY

st.set_page_config(page_title="Wander · AI Travel Planner", page_icon="🌍", layout="wide")
st.markdown("""<style>
.stApp { background: #faf9f6; }
.block-container { max-width: 1180px; padding-top: 4.5rem; }
.travel-hero { background: linear-gradient(120deg,#075e66 0%,#148786 60%,#ef9d65 130%); color:white; padding:2.6rem; border-radius:24px; margin-bottom:1.7rem; }
.travel-hero h1 { color:white; font-size:clamp(2rem,4vw,3.5rem); line-height:1.1; margin:0.5rem 0; }
.travel-hero p { max-width:620px; color:#efffff; font-size:1.05rem; }
.travel-kicker { font-size:.8rem; font-weight:700; letter-spacing:.15em; text-transform:uppercase; }
[data-testid="stSidebar"] { background:#ecf4f0; }
[data-testid="stMetric"] { background:#fff; border:1px solid #dbe7e2; border-radius:16px; padding:1rem; }
button[data-baseweb="tab"] { font-weight:600; }
@media(max-width:640px) { .travel-hero { padding:1.5rem; } .block-container { padding-left:1rem; padding-right:1rem; } }
</style>
<div class="travel-hero"><div class="travel-kicker">Wander / your next adventure</div>
<h1>A trip that feels like you.</h1><p>Choose your city, find your flavors, and turn your travel preferences into places worth exploring.</p></div>""", unsafe_allow_html=True)
with st.sidebar:
    st.title("🌍 Wander")
    st.caption("A little planning. More exploring.")
    st.divider()
    st.write("**Your planning journey**")
    st.write("1. Tell us about your trip")
    st.write("2. Set your taste & travel style")
    st.write("3. Discover places to eat")
    st.divider()
    st.caption("Restaurant discovery is ready to try. Accommodation and activities are still being developed.")
st.subheader("Make it your kind of trip")
st.caption("Complete all four tabs, then save your preferences. You can change them anytime.")
trip_tab, stay_tab, food_tab, style_tab = st.tabs(["🌍 Your trip", "🏡 Stay & budget", "🍋 Food & flavors", "✨ Your travel style"])

# Outside st.form so conditional inputs update immediately.
def invalidate():
    for key in (PREFERENCES, RESULTS, ITINERARY, REVISION_HISTORY):
        st.session_state.pop(key, None)

def text(label, key, value=""):
    return st.text_input(label, value=value, key=key, on_change=invalidate)

def number(label, key, minimum=0, value=0):
    return st.number_input(label, min_value=minimum, value=value, step=1, key=key, on_change=invalidate)

def select(label, options, key):
    return st.selectbox(label, options, key=key, on_change=invalidate)

def multi(label, options, key, default=None):
    return st.multiselect(label, options, default=default, key=key, on_change=invalidate)

def check(label, key, value=False):
    return st.checkbox(label, value=value, key=key, on_change=invalidate)

def date_input(label, key, value=None):
    return st.date_input(label, value=value, key=key, on_change=invalidate)

def time_input(label, key):
    return st.time_input(label, value=None, key=key, on_change=invalidate)

def optional_money(label, key):
    return text(label + " (optional)", key)

with trip_tab:
    st.subheader("Where are we heading?")
    left, right = st.columns(2)
    with left:
        city = text("Destination city", "city", "Copenhagen")
    with right:
        country = text("Destination country", "country", "Denmark")
    zone = text("Destination IANA timezone", "zone", "Europe/Copenhagen")
    st.caption("Confirm the timezone when changing destination.")
    left, right = st.columns(2)
    with left:
        adults = number("Adults", "adults", 1, 1)
    with right:
        children = number("Children", "children")
    ages = [number(f"Age of child {i + 1}", f"age_{i}") for i in range(children)]

    st.subheader("Your arrival & departure")
    left, right = st.columns(2)
    with left:
        arrival_date = date_input("Arrival date", "arrival_date")
    with right:
        arrival_time = time_input("Arrival time", "arrival_time")
    arrival_location = text("Arrival location", "arrival_location")
    left, right = st.columns(2)
    with left:
        departure_date = date_input("Departure date", "departure_date")
    with right:
        departure_time = time_input("Departure time", "departure_time")
    departure_location = text("Departure location", "departure_location")
    mode = select("Arrival mode", ["train", "flight", "bus", "car", "other"], "mode")
    booked_flight = None
    flight_cost = ""
    destination_cost = ""
    if mode == "flight":
        answer = select("Flights already booked?", ["Choose", "Yes", "No"], "flight_booked")
        booked_flight = {"Choose": None, "Yes": True, "No": False}[answer]
        if booked_flight:
            flight_cost = optional_money("Booked flights total cost", "flight_cost")
        else:
            st.caption("Use intended arrival/departure details. Flight search is a later extension.")
    else:
        destination_cost = optional_money("Travel to/from destination total cost", "destination_cost")

with stay_tab:
    st.subheader("A place to call home")
    same_day = arrival_date is not None and arrival_date == departure_date
    needed = check("Accommodation needed", "needed", not same_day)
    accommodation = {"needed": needed}
    stay_cost = nightly = ""
    if needed:
        booked = check("Accommodation already booked", "hotel_booked")
        accommodation["already_booked"] = booked
        accommodation["check_in_date"] = date_input("Check-in date", "checkin", arrival_date)
        accommodation["check_out_date"] = date_input("Check-out date", "checkout", departure_date)
        if booked:
            accommodation["name"] = text("Hotel name", "hotel_name") or None
            accommodation["address"] = text("Hotel address", "hotel_address") or None
            st.caption("Provide a name or address. Confirm the resolved address before routing.")
            stay_cost = optional_money("Booked accommodation whole-stay cost", "stay_cost")
            accommodation["check_in_time"] = time_input("Check-in time (optional)", "checkin_time")
            accommodation["check_out_time"] = time_input("Check-out time (optional)", "checkout_time")
        else:
            accommodation["types"] = multi("Accommodation types", ["hotel", "hostel", "apartment", "guesthouse", "other"], "hotel_types", ["hotel"])
            accommodation["preferred_area"] = text("Preferred area (optional)", "area") or None
            nightly = text("Maximum price per night for all rooms", "nightly")
            accommodation["rooms"] = number("Rooms", "rooms", 1, 1)

    st.subheader("Your travel budget")
    st.caption("All amounts cover the entire travel party, in the selected currency.")
    left, right = st.columns(2)
    with left:
        currency = select("Currency", ["DKK", "EUR", "USD", "GBP", "SEK", "NOK"], "currency")
    with right:
        total = text("Maximum total trip budget", "total")
    includes_travel = check("Total includes travel to/from destination", "includes_travel")
    limits = {}
    if mode == "flight" and includes_travel:
        limits["flights_limit"] = optional_money("Flight budget ceiling", "flight_limit")
    for key, label in [("accommodation_limit", "Accommodation"), ("food_limit", "Food"), ("activities_limit", "Activities"), ("transportation_limit", "Local transportation")]:
        limits[key] = optional_money(label + " whole-trip ceiling", key)

with food_tab:
    st.subheader("Find your next favorite bite")
    cuisines = text("Preferred cuisines (comma-separated)", "cuisines")
    diet = text("Dietary restrictions (comma-separated)", "diet")
    allergies = text("Allergies (comma-separated)", "allergies")
    st.caption("Allergy suitability must be verified with the restaurant.")
    st.write("**Your budget for each meal**")
    st.caption("Enter minimum and maximum per person in the currency selected under Stay & budget. Leave both blank to skip. Restaurant ranges are general venue estimates, not meal-specific menu prices.")
    snack_budget_enabled = check("Set a snack budget", "snack_budget_enabled")
    meal_ranges = {}
    for meal_name in ("breakfast", "lunch", "dinner", "snacks"):
        if meal_name == "snacks" and not snack_budget_enabled:
            continue
        low_col, high_col = st.columns(2)
        with low_col:
            low = text(meal_name.title() + " minimum per person", meal_name + "_min")
        with high_col:
            high = text(meal_name.title() + " maximum per person", meal_name + "_max")
        strict = check("Only show ranges fully below the " + meal_name + " maximum", meal_name + "_strict")
        meal_ranges[meal_name] = (low, high, strict)
    st.caption("A strict maximum hides missing, currency-mismatched and overlapping ranges. Provider estimates still need menu confirmation.")
    meal_budget = optional_money("Preferred budget per meal for the party", "meal_budget")
    meals = st.slider("Meals per day", 1, 5, 3, key="meals", on_change=invalidate)

with style_tab:
    st.subheader("What draws you in?")
    categories = multi("Interests", ["museums", "history", "architecture", "nature", "shopping", "nightlife", "adventure", "local_experiences", "other"], "interests")
    other = text("Other interests", "other_interests") if "other" in categories else ""
    avoid = text("Things to avoid (comma-separated)", "avoid")

    st.subheader("Explore at your own pace")
    pace = select("Travel pace", ["balanced", "relaxed", "busy"], "pace")
    transport = multi("Preferred transportation", ["walking", "public_transit", "taxi", "bicycle", "car"], "transport", ["walking", "public_transit"])
    walking = number("Maximum walking minutes per day", "walking", 0, 90)
    accessibility = text("Accessibility needs (comma-separated)", "accessibility")
    must_visit = text("Must-visit places (comma-separated)", "must_visit")
    notes = st.text_area("Additional notes", key="notes", on_change=invalidate)

if st.button("Save preferences", type="primary"):
    invalidate()
    try:
        if needed:
            if accommodation["already_booked"]:
                accommodation["booked_total_cost"] = amount(stay_cost, "Booked accommodation cost")
            else:
                accommodation["max_price_per_night"] = amount(nightly, "Nightly ceiling")
        payload = {
            "schema_version": "1.2",
            "trip_id": st.session_state.setdefault("trip_id", "trip_" + uuid4().hex),
            "destination": {"city": city, "country": country, "timezone": zone},
            "travelers": {"adults": adults, "children": children, "child_ages": ages},
            "trip": {
                "arrival_at": local_timestamp(arrival_date, arrival_time, zone, "Arrival"),
                "departure_at": local_timestamp(departure_date, departure_time, zone, "Departure"),
                "arrival_location": arrival_location, "departure_location": departure_location,
                "arrival_mode": mode,
                "destination_travel_total_cost": amount(destination_cost, "Destination travel cost") if mode != "flight" else None,
            },
            "flights": {"already_booked": booked_flight if mode == "flight" else None,
                        "booked_total_cost": amount(flight_cost, "Flight cost") if mode == "flight" and booked_flight else None},
            "accommodation": accommodation,
            "budget": {"currency": currency, "total": amount(total, "Total budget"),
                       "includes_destination_travel": includes_travel,
                       **{key: amount(value, key) for key, value in limits.items()}},
            "interests": {"categories": categories, "other": other, "avoid": entries(avoid)},
            "food": {"cuisines": entries(cuisines), "dietary_restrictions": entries(diet),
                     "allergies": entries(allergies), "preferred_meal_budget": amount(meal_budget, "Meal budget"), "meals_per_day": meals,
                     "meal_budgets": {meal: {"minimum": amount(low, meal + " minimum"), "maximum": amount(high, meal + " maximum"), "strict_maximum": strict}
                                      for meal, (low, high, strict) in meal_ranges.items() if low.strip() or high.strip()}},
            "travel_style": {"pace": pace, "transport": transport,
                            "max_walking_minutes_per_day": walking, "accessibility_needs": entries(accessibility),
                            "must_visit": entries(must_visit)},
            "notes": notes,
        }
        validated = validate_preferences(payload)
        # All modules receive this same schema-compatible Python dictionary.
        st.session_state[PREFERENCES] = validated.model_dump(mode="json")
    except ValidationError as error:
        for detail in error.errors():
            st.error(f"{'.'.join(map(str, detail['loc']))}: {detail['msg']}")
    except (ValueError, KeyError) as error:
        st.error(str(error))

if PREFERENCES in st.session_state:
    saved = st.session_state[PREFERENCES]
    st.success("Your trip preferences are saved. Let’s find something delicious.")
    city_col, party_col, budget_col = st.columns(3)
    city_col.metric("Destination", saved["destination"]["city"])
    party_col.metric("Travelers", saved["travelers"]["adults"] + saved["travelers"]["children"])
    budget_col.metric("Trip budget", saved["budget"]["currency"] + " " + saved["budget"]["total"])
    for warning in budget_warnings(TripPreferences.model_validate(saved)):
        st.warning(warning)
    if saved["trip"]["arrival_mode"] == "flight" and not saved["flights"]["already_booked"]:
        st.warning("Flight arrival/departure details are provisional.")
    with st.expander("View or download your saved preferences"):
        st.json(saved)
        st.download_button("Download preferences JSON", json.dumps(saved, indent=2), file_name=saved["trip_id"] + ".json", mime="application/json")
    st.subheader("Restaurant recommendations")
    include_snacks = st.checkbox("Include snack suggestions", value=True, key="include_snacks", on_change=lambda: st.session_state.pop(RESULTS, None))
    st.caption("Search live venues and use Azure AI to explain filtered options. Google Places is used when its key is configured. Searches and AI calls may incur API charges; food preferences and candidate records are sent to the configured AI service.")
    if st.button("Search restaurants with Azure AI"):
        from modules.restaurants.reasoning import recommend_with_reasoning
        with st.spinner("Searching restaurants and evaluating options..."):
            st.session_state[RESULTS] = recommend_with_reasoning(saved, include_snacks=include_snacks)
    if RESULTS in st.session_state:
        output = st.session_state[RESULTS]
        for warning in output["restaurants"]["warnings"]:
            st.warning(warning)
        st.write(output["ai"]["summary"])
        from modules.restaurants.ui import render_meals
        render_meals(output)
        if output["ai"]["status"] == "error":
            st.warning("Azure reasoning could not complete; see filtered results below.")
        with st.expander("Search details and structured results"):
            st.json(output)
