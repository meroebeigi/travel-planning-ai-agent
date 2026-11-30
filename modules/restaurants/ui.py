"""Gradio UI for restaurant and meal recommendations."""

import copy
from html import escape
import logging
from urllib.parse import quote, urlparse

import gradio as gr

from modules.restaurants.reasoning import recommend_with_reasoning


logger = logging.getLogger(__name__)

WEEKDAYS = (
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday",
)

RESTAURANT_PREFERENCE_CHOICES = [
    "Want to visit",
    "Maybe",
    "Not interested",
]

def _safe_url(value):
    """Accept only absolute HTTP(S) URLs."""
    if not value:
        return None

    value = str(value).strip()
    parsed = urlparse(value)

    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None

    return value


def _money(value, currency):
    if value is None:
        return "Not available"

    return f"{escape(str(value))} {escape(str(currency or ''))}".strip()


def _price_range(restaurant):
    price = restaurant.get("price_range")

    if not price:
        return "General venue price range unavailable"

    minimum = price.get("minimum")
    maximum = price.get("maximum")
    currency = price.get("currency") or restaurant.get("currency")

    if minimum is None and maximum is None:
        return "General venue price range unavailable"

    if minimum is None:
        value = f"Up to {_money(maximum, currency)}"
    elif maximum is None:
        value = f"From {_money(minimum, currency)}"
    else:
        upper = " (exclusive)" if price.get("upper_exclusive") else ""
        value = (
            f"{_money(minimum, currency)} – "
            f"{_money(maximum, currency)}{upper}"
        )

    return f"{value} per person (indicative venue range)"


def _opening_hours(restaurant):
    raw = restaurant.get("opening_hours_raw")
    if raw:
        return escape(str(raw))

    hours = restaurant.get("opening_hours")

    if not hours:
        return "Opening hours unavailable"

    lines = []

    for day_index, day in enumerate(WEEKDAYS):
        intervals = hours.get(str(day_index))

        if intervals is None:
            continue

        if not intervals:
            lines.append(f"{day}: Closed")
            continue

        formatted = ", ".join(
            f"{start}–{end}" for start, end in intervals
        )
        lines.append(f"{day}: {formatted}")

    return "<br>".join(escape(line) for line in lines) or "Opening hours unavailable"


def _restaurant_card(restaurant, *, reason=None, meal_info=None):
    name = escape(str(restaurant.get("name") or "Unnamed venue"))
    address = escape(str(restaurant.get("address") or "Address unavailable"))
    cuisine = restaurant.get("cuisine") or []
    dietary = restaurant.get("dietary_options") or []
    confirmations = restaurant.get("confirmation_required") or []

    website = _safe_url(restaurant.get("website"))
    source = _safe_url(restaurant.get("source_url"))

    coordinates = restaurant.get("coordinates") or {}
    latitude = coordinates.get("latitude")
    longitude = coordinates.get("longitude")

    if latitude is not None and longitude is not None:
        map_url = (
            "https://www.google.com/maps/search/?api=1&query="
            f"{quote(f'{latitude},{longitude}')}"
        )
    elif restaurant.get("address"):
        map_url = (
            "https://www.google.com/maps/search/?api=1&query="
            f"{quote(str(restaurant['address']))}"
        )
    else:
        map_url = None

    links = []

    if map_url:
        links.append(
            f'<a href="{escape(map_url, quote=True)}" target="_blank" '
            'rel="noopener noreferrer">Google Maps ↗</a>'
        )

    if website:
        links.append(
            f'<a href="{escape(website, quote=True)}" target="_blank" '
            'rel="noopener noreferrer">Website ↗</a>'
        )

    if source and source != website:
        links.append(
            f'<a href="{escape(source, quote=True)}" target="_blank" '
            'rel="noopener noreferrer">Source ↗</a>'
        )

    tags = [
        f'<span class="restaurant-tag">{escape(str(value))}</span>'
        for value in cuisine
    ]
    tags.extend(
        f'<span class="restaurant-tag dietary">{escape(str(value))}</span>'
        for value in dietary
    )

    reason_html = (
        f'<p class="restaurant-reason">{escape(str(reason))}</p>'
        if reason else ""
    )

    meal_html = ""

    if meal_info:
        meal_html = f"""
        <div class="restaurant-meal-info">
            <strong>Meal suitability:</strong>
            {escape(str(meal_info.get("meal_suitability", "Unknown")))}
            <p>{escape(str(meal_info.get("meal_reason", "")))}</p>
            <strong>Budget fit:</strong>
            {escape(str(meal_info.get("budget_fit", "Unknown")))}
            <p>{escape(str(meal_info.get("budget_reason", "")))}</p>
        </div>
        """

    confirmation_html = ""

    if confirmations:
        items = "".join(
            f"<li>{escape(str(item))}</li>"
            for item in confirmations
        )
        confirmation_html = f"""
        <div class="restaurant-warning">
            <strong>Needs confirmation</strong>
            <ul>{items}</ul>
        </div>
        """

    distance = restaurant.get("distance_km")
    distance_html = (
        f'<span>{distance:.2f} km away (straight-line distance)</span>'
        if isinstance(distance, (int, float))
        else ""
    )

    return f"""
    <article class="restaurant-card">
        <div class="restaurant-card-header">
            <div>
                <h3>{name}</h3>
                <p class="restaurant-address">{address}</p>
            </div>
            <span class="restaurant-venue">
                {escape(str(restaurant.get("venue_type") or "venue")).title()}
            </span>
        </div>

        <div class="restaurant-links">
            {" · ".join(links)}
        </div>

        <div class="restaurant-tags">
            {"".join(tags)}
        </div>

        {reason_html}
        {meal_html}

        <div class="restaurant-details">
            <p><strong>Price:</strong> {_price_range(restaurant)}</p>
            <p><strong>Dietary information:</strong>
                {escape(str(restaurant.get("dietary_status") or "Unknown"))}
            </p>
            <p><strong>Allergy information:</strong>
                {escape(str(restaurant.get("allergy_status") or "Unknown"))}
            </p>
            <p><strong>Distance:</strong> {distance_html or "Unavailable"}</p>
        </div>

        <details class="restaurant-hours">
            <summary>Opening hours</summary>
            <p>{_opening_hours(restaurant)}</p>
        </details>

        {confirmation_html}
    </article>
    """


def render_restaurant_results(data):
    """Render the complete recommendation result as HTML."""

    if not data:
        return ""

    restaurants_data = data.get("restaurants") or {}
    restaurants = restaurants_data.get("recommendations") or []
    meals = data.get("meals") or {}
    ai = data.get("ai") or {}

    by_id = {
        restaurant.get("id"): restaurant
        for restaurant in restaurants
        if restaurant.get("id")
    }

    sections = []

    # AI selection
    selections = ai.get("selections") or []

    if selections:
        cards = []

        for selection in selections:
            restaurant = by_id.get(selection.get("restaurant_id"))

            if restaurant:
                cards.append(
                    _restaurant_card(
                        restaurant,
                        reason=selection.get("reason"),
                    )
                )

        if cards:
            sections.append(
                '<section><h2>✨ AI picks</h2>'
                '<p class="restaurant-section-description">'
                'Selected from the filtered restaurant candidates.</p>'
                + "".join(cards)
                + "</section>"
            )

    elif ai.get("summary"):
        sections.append(
            '<section><h2>✨ AI selection</h2>'
            f'<p>{escape(str(ai["summary"]))}</p></section>'
        )

    # Meal categories
    meal_titles = {
        "breakfast": "Breakfast",
        "lunch": "Lunch",
        "dinner": "Dinner",
        "snacks": "Snacks & coffee",
    }

    for meal, title in meal_titles.items():
        group = meals.get(meal)

        if not group:
            continue

        options = group.get("options") or []
        cards = []

        for option in options:
            restaurant = option.get("restaurant") or {}

            cards.append(
                _restaurant_card(
                    restaurant,
                    meal_info=option,
                )
            )

        message = escape(str(group.get("message") or ""))

        sections.append(
            f"""
            <section>
                <h2>{title}</h2>
                <p class="restaurant-section-description">{message}</p>
                {"".join(cards) if cards else
                 '<p class="restaurant-empty">No suggestions in this category.</p>'}
            </section>
            """
        )

    # Discovery warnings
    warnings = restaurants_data.get("warnings") or []

    if warnings:
        warning_items = "".join(
            f"<li>{escape(str(warning))}</li>"
            for warning in warnings
        )

        sections.append(
            f"""
            <section class="restaurant-general-warning">
                <h2>Search notes</h2>
                <ul>{warning_items}</ul>
            </section>
            """
        )

    if not sections:
        return (
            '<div class="restaurant-empty">'
            'No restaurant recommendations are available for this search.'
            '</div>'
        )

    return f"""
    <div class="restaurant-results">
        <div class="restaurant-results-heading">
            <h2>Places to eat</h2>
            <p>{len(restaurants)} filtered venues found</p>
        </div>
        {"".join(sections)}
    </div>
    """


def search_restaurants(saved, include_snacks):
    """Run restaurant discovery and return recommendation data."""

    if not saved:
        return "Save your trip preferences before searching.", []

    try:
        data = recommend_with_reasoning(
            saved,
            include_snacks=include_snacks,
        )

        restaurant_data = data.get("restaurants") or {}
        recommendations = restaurant_data.get("recommendations") or []

        # Keep each restaurant's preference unselected initially.
        for restaurant in recommendations:
            restaurant["preference"] = None

        count = len(recommendations)
        status = restaurant_data.get("status", "unknown")

        if status == "error":
            message = "Restaurant discovery could not be completed."
        elif count:
            message = f"Found {count} restaurant and café options."
        else:
            message = "No matching restaurants were found."

        ai_status = (data.get("ai") or {}).get("status")

        if ai_status == "error":
            message += (
                " AI selection is unavailable; "
                "filtered restaurant results are retained."
            )

        return message, data

    except Exception:
        logger.exception("Restaurant search failed.")

        return (
            "Restaurant search failed. Check the provider configuration and logs.",
            None,
        )

def update_restaurant_preference(data, restaurant_id, preference):
    """Update a restaurant preference while preserving all search results."""

    if not data:
        return data

    updated_data = copy.deepcopy(data)

    recommendations = (
        updated_data.get("restaurants", {})
        .get("recommendations", [])
    )

    for restaurant in recommendations:
        if str(restaurant.get("id")) == str(restaurant_id):
            restaurant["preference"] = preference
            break

    return updated_data

def render_restaurant_preferences(data, restaurant_state):
    """Render meal categories with a preference dropdown under each card."""

    if not data:
        gr.Markdown("Search for restaurants to see recommendations.")
        return

    restaurants_data = data.get("restaurants") or {}
    recommendations = restaurants_data.get("recommendations") or []
    meals = data.get("meals") or {}

    by_id = {
        str(restaurant.get("id")): restaurant
        for restaurant in recommendations
        if restaurant.get("id")
    }

    meal_titles = {
        "breakfast": "Breakfast",
        "lunch": "Lunch",
        "dinner": "Dinner",
        "snacks": "Snacks & coffee",
    }

    for meal, title in meal_titles.items():
        group = meals.get(meal) or {}
        options = group.get("options") or []

        if not options:
            continue

        gr.Markdown(f"## {title}")

        if group.get("message"):
            gr.Markdown(group["message"])

        for option in options:
            restaurant = option.get("restaurant") or {}
            restaurant_id = str(restaurant.get("id") or "")
            saved_restaurant = by_id.get(restaurant_id)

            if not saved_restaurant:
                continue

            gr.HTML(
                _restaurant_card(
                    saved_restaurant,
                    meal_info=option,
                )
            )

            preference = gr.Dropdown(
                choices=RESTAURANT_PREFERENCE_CHOICES,
                value=saved_restaurant.get("preference"),
                label="Your preference",
                interactive=True,
            )

            preference.change(
                fn=lambda current_data, selected, rid=restaurant_id: (
                    update_restaurant_preference(
                        current_data,
                        rid,
                        selected,
                    )
                ),
                inputs=[restaurant_state, preference],
                outputs=restaurant_state,
            )

def build_restaurants_tab(saved):
    """Create the restaurant recommendations tab."""

    gr.Markdown(
        "Discover restaurants, cafés and meal suggestions "
        "based on your saved trip preferences."
    )

    include_snacks = gr.Checkbox(
        label="Include snack and coffee suggestions",
        value=True,
    )

    search_button = gr.Button(
        "Find places to eat",
        variant="primary",
    )

    restaurant_state = gr.State(None)

    status = gr.Markdown()

    search_button.click(
        fn=search_restaurants,
        inputs=[saved, include_snacks],
        outputs=[status, restaurant_state],
    )

    @gr.render(inputs=restaurant_state)
    def render_restaurants(data):
        render_restaurant_preferences(data, restaurant_state)

    return status, None, restaurant_state