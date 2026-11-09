"""Preferences form: no LLM or paid service required."""
import json
from uuid import uuid4
import streamlit as st
from pydantic import ValidationError
from shared.models import TripPreferences
from shared.validation import validate_preferences, budget_warnings
from shared.form_utils import entries, amount, local_timestamp
from agent.memory import PREFERENCES, RESULTS, ITINERARY, REVISION_HISTORY

st.set_page_config(page_title="AI Travel Planner", page_icon="🌍")
st.title("AI Travel Planner")
st.caption("Save one shared trip preferences object for accommodation, restaurants, and activities.")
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

st.subheader("A · Destination and travelers")
city = text("Destination city", "city", "Copenhagen")
country = text("Destination country", "country", "Denmark")
zone = text("Destination IANA timezone", "zone", "Europe/Copenhagen")
st.caption("Confirm the timezone when changing destination.")
adults = number("Adults", "adults", 1, 1)
children = number("Children", "children")
ages = [number(f"Age of child {i + 1}", f"age_{i}") for i in range(children)]

st.subheader("B · Dates and arrival")
arrival_date = date_input("Arrival date", "arrival_date")
arrival_time = time_input("Arrival time", "arrival_time")
arrival_location = text("Arrival location", "arrival_location")
departure_date = date_input("Departure date", "departure_date")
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

st.subheader("C · Accommodation")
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

st.subheader("D · Budget")
st.caption("All amounts cover the entire travel party, in the selected currency.")
currency = select("Currency", ["DKK", "EUR", "USD", "GBP", "SEK", "NOK"], "currency")
total = text("Maximum total trip budget", "total")
includes_travel = check("Total includes travel to/from destination", "includes_travel")
limits = {}
if mode == "flight" and includes_travel:
    limits["flights_limit"] = optional_money("Flight budget ceiling", "flight_limit")
for key, label in [("accommodation_limit", "Accommodation"), ("food_limit", "Food"), ("activities_limit", "Activities"), ("transportation_limit", "Local transportation")]:
    limits[key] = optional_money(label + " whole-trip ceiling", key)

st.subheader("E · Interests")
categories = multi("Interests", ["museums", "history", "architecture", "nature", "shopping", "nightlife", "adventure", "local_experiences", "other"], "interests")
other = text("Other interests", "other_interests") if "other" in categories else ""
avoid = text("Things to avoid (comma-separated)", "avoid")

st.subheader("F · Food")
cuisines = text("Preferred cuisines (comma-separated)", "cuisines")
diet = text("Dietary restrictions (comma-separated)", "diet")
allergies = text("Allergies (comma-separated)", "allergies")
st.caption("Allergy suitability must be verified with the restaurant.")
meal_budget = optional_money("Preferred budget per meal for the party", "meal_budget")
meals = st.slider("Meals per day", 1, 5, 3, key="meals", on_change=invalidate)

st.subheader("G · Travel style")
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
            "schema_version": "1.1",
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
                     "allergies": entries(allergies), "preferred_meal_budget": amount(meal_budget, "Meal budget"), "meals_per_day": meals},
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
    st.success("Preferences saved and validated. Review the shared object below.")
    for warning in budget_warnings(TripPreferences.model_validate(saved)):
        st.warning(warning)
    if saved["trip"]["arrival_mode"] == "flight" and not saved["flights"]["already_booked"]:
        st.warning("Flight arrival/departure details are provisional.")
    st.json(saved)
    st.download_button("Download preferences JSON", json.dumps(saved, indent=2), file_name=saved["trip_id"] + ".json", mime="application/json")
    st.subheader("Restaurant recommendations")
    include_snacks = st.checkbox("Include snack suggestions", value=True, key="include_snacks", on_change=lambda: st.session_state.pop(RESULTS, None))
    st.caption("Search real OpenStreetMap venues and use Azure AI to explain filtered options. Your food preferences and candidate records are sent to your configured AI service. AI calls may incur API charges.")
    if st.button("Search restaurants with Azure AI"):
        from modules.restaurants.reasoning import recommend_with_reasoning
        with st.spinner("Searching restaurants and evaluating options..."):
            st.session_state[RESULTS] = recommend_with_reasoning(saved, include_snacks=include_snacks)
    if RESULTS in st.session_state:
        output = st.session_state[RESULTS]
        for warning in output["restaurants"]["warnings"]:
            st.warning(warning)
        st.write(output["ai"]["summary"])
        for meal, group in output.get("meals", {}).items():
            with st.expander(meal.title() + " suggestions", expanded=True):
                st.caption(group["message"])
                for item in group["options"]:
                    venue = item["restaurant"]
                    st.write(venue["name"])
                    st.caption(item["meal_reason"])
                    if venue.get("address"):
                        st.write(venue["address"])
                    st.write("Cuisine: " + (", ".join(venue["cuisine"]) or "Not listed"))
                    st.write("Party meal price: " + (str(venue["estimated_meal_price"]) + " " + venue["currency"] if venue["estimated_meal_price"] is not None else "Unknown"))
                    if venue.get("source_url"):
                        st.link_button("View source", venue["source_url"])
        if output["ai"]["status"] == "error":
            st.warning("Azure reasoning could not complete; see filtered results below.")
        st.json(output)
