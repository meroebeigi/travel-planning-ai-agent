
"""Gradio interface for accommodation recommendations."""

import html
import logging
from decimal import Decimal
from urllib.parse import urlparse

import gradio as gr

import requests
from modules.accommodation.area import hotel_scope
from shared.models import TripPreferences
from modules.accommodation.accommodation import recommend

logger = logging.getLogger(__name__)


def _safe_url(value: str | None) -> str | None:
    if not value:
        return None

    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https"):
        return None

    return value


def _money(value, currency: str) -> str:
    if value is None:
        return "Not available"

    amount = Decimal(str(value))
    return f"{amount:,.0f} {html.escape(currency)}"


def render_accommodations(result, preferences: TripPreferences) -> str:
    """Render accommodation recommendations as HTML cards."""

    if not result.recommendations:
        return ""

    accommodation = preferences.accommodation
    nights = 1

    if accommodation.check_in_date and accommodation.check_out_date:
        nights = max(
            1,
            (accommodation.check_out_date - accommodation.check_in_date).days,
        )

    rooms = accommodation.rooms or 1
    cards = []

    for candidate in result.recommendations:
        name = html.escape(candidate.name or "Accommodation")
        address = html.escape(candidate.address or "Address unavailable")
        explanation = html.escape(candidate.explanation or "")
        total = candidate.estimated_party_cost

        nightly = None
        if total is not None and not accommodation.already_booked:
            nightly = Decimal(str(total)) / nights / rooms

        source_url = _safe_url(candidate.source_url)

        link = (
            f'<a href="{html.escape(source_url, quote=True)}" '
            'target="_blank" rel="noopener noreferrer">View property</a>'
            if source_url
            else ""
        )

        nightly_text = (
            _money(nightly, candidate.currency)
            if nightly is not None
            else "Not available"
        )

        total_text = _money(total, candidate.currency)

        cards.append(f"""
            <article class="accommodation-card">
                <h3>{name}</h3>
                <p>{address}</p>
                <div class="accommodation-prices">
                    <div>
                        <strong>{nightly_text}</strong>
                        <small>Estimated per room / night</small>
                    </div>
                    <div>
                        <strong>{total_text}</strong>
                        <small>Estimated total stay</small>
                    </div>
                </div>
                <p class="accommodation-explanation">{explanation}</p>
                {link}
            </article>
        """)

    warning_html = "".join(
        f"<li>{html.escape(warning)}</li>"
        for warning in result.warnings
    )

    warnings = (
        f'<ul class="accommodation-warnings">{warning_html}</ul>'
        if warning_html
        else ""
    )

    return f"""
        <div class="accommodation-results">
            <p class="accommodation-disclaimer">
                Prices are estimates based on accommodation type and star
                classification, not verified booking rates. Confirm prices
                and availability directly with the property.
            </p>
            <p>Map data © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>.</p>
            {warnings}
            {''.join(cards)}
        </div>
    """


def search_accommodations(saved_preferences, location=None, wider=False):
    """Search accommodation using the saved shared trip preferences."""

    if not saved_preferences:
        return "Save your trip preferences before searching.", "", {}

    try:
        preferences = TripPreferences.model_validate(saved_preferences)

        if not preferences.accommodation.needed:
            return "Accommodation is not required for this trip.", "", {}

        scope = hotel_scope(preferences, location, wider) if not preferences.accommodation.already_booked else None
        result = recommend(preferences, scope=scope)

        status = (
            "Accommodation search completed."
            if result.recommendations
            else "No matching accommodations found."
        )

        if not result.recommendations and result.warnings:
            status = " ".join(result.warnings)
        elif result.status == "partial":
            status = "Search completed with limitations."

        if scope:
            status = f"Within {scope[2] // 1000} km of {scope[3]}. {status}"
        return status, render_accommodations(result, preferences), {
            "trip_id": preferences.trip_id,
            "hotels": {c.id: c.model_dump(mode="json") for c in result.recommendations},
        }

    except ValueError as error:
        return str(error), "", {}
    except requests.RequestException:
        return "Area lookup unavailable. Retry or clear the preferred area to search the city centre.", "", {}
    except Exception as error:
        logger.exception("Accommodation search failed")
        return (
            f"Accommodation search failed ({type(error).__name__}).",
            "", {},
        )


def build_accommodation_tab(saved, locations, destination):
    """Build the accommodation search controls."""

    button = gr.Button(
        "Search accommodations",
        variant="primary",
    )

    status = gr.Markdown()
    results = gr.HTML()

    records = gr.State({})
    selected = gr.State({})
    options = gr.Radio(label="Hotel for your itinerary", choices=[], visible=False)
    choose = gr.Button("Choose hotel", visible=False, variant="primary")
    confirmation = gr.Textbox(label="Selected hotel", interactive=False, visible=False)

    def update_choices(data, trip):
        valid = data and trip and data.get("trip_id") == trip.get("trip_id")
        hotels = data.get("hotels", {}) if valid else {}
        return (gr.update(choices=[(hotel["name"], key) for key, hotel in hotels.items()],
                          value=None, visible=bool(hotels)),
                gr.update(visible=bool(hotels)), {}, gr.update(value="", visible=False))

    def select_hotel(key, data, trip):
        hotel = data.get("hotels", {}).get(key) if data and trip and data.get("trip_id") == trip.get("trip_id") else None
        if not hotel:
            return {}, gr.update(value="Select a property from the search results first.", visible=True)
        return {"trip_id": trip["trip_id"], "hotel": hotel}, gr.update(value=hotel["name"], visible=True)

    widen = gr.Button("Widen search to 10 km")
    def search(trip, places, key):
        return search_accommodations(trip, (places or {}).get(str(key)))

    def search_wider(trip, places, key):
        return search_accommodations(trip, (places or {}).get(str(key)), wider=True)

    button.click(search, [saved, locations, destination], [status, results, records])
    widen.click(search_wider, [saved, locations, destination], [status, results, records])
    gr.on([records.change, saved.change], update_choices, [records, saved], [options, choose, selected, confirmation])
    choose.click(select_hotel, [options, records, saved], [selected, confirmation])
    return status, results, selected


def stay_details(saved, hotel):
    stay = saved.get("accommodation", {})
    if not stay.get("needed"):
        return []
    booked = stay.get("already_booked")
    if not booked and not hotel:
        return ["Stay undecided"]
    place = stay if booked else hotel
    cost = stay.get("booked_total_cost") if booked else hotel.get("estimated_party_cost")
    currency = saved["budget"]["currency"] if booked else hotel.get("currency")
    lines = ["Your booked stay" if booked else "Your selected stay", place.get("name") or "Property name unavailable"]
    if place.get("address"):
        lines.append(place["address"])
    if stay.get("check_in_date") and stay.get("check_out_date"):
        lines.append(f"{stay['check_in_date']} – {stay['check_out_date']}")
    label = "Booked whole-stay cost" if booked else "Estimated whole-stay cost"
    lines.append(f"{label}: {_money(cost, currency) if cost is not None else 'unknown'}")
    if not booked:
        lines.append("Confirm the price and availability with the property.")
    return lines
