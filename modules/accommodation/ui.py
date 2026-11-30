
"""Gradio interface for accommodation recommendations."""

import html
import logging
from decimal import Decimal
from urllib.parse import urlparse

import gradio as gr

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
        return (
            "<p>No accommodation recommendations found. "
            "Try changing the accommodation types or nightly budget.</p>"
        )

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
            {warnings}
            {''.join(cards)}
        </div>
    """


def search_accommodations(saved_preferences):
    """Search accommodation using the saved shared trip preferences."""

    if not saved_preferences:
        return "Save your trip preferences before searching.", ""

    try:
        preferences = TripPreferences.model_validate(saved_preferences)

        if not preferences.accommodation.needed:
            return "Accommodation is not required for this trip.", ""

        result = recommend(preferences)

        status = (
            "Accommodation search completed."
            if result.recommendations
            else "No matching accommodations found."
        )

        if result.status == "partial":
            status = "Search completed with limitations."

        return status, render_accommodations(result, preferences)

    except Exception as error:
        logger.exception("Accommodation search failed")
        return (
            f"Accommodation search failed ({type(error).__name__}).",
            "",
        )


def build_accommodation_tab(saved):
    """Build the accommodation search controls."""

    status = gr.Markdown()
    results = gr.HTML()

    button = gr.Button(
        "Search accommodations",
        variant="primary",
    )

    button.click(
        fn=search_accommodations,
        inputs=[saved],
        outputs=[status, results],
    )

    return status, results
