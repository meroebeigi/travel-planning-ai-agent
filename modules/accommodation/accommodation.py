"""Accommodation recommendations from OpenStreetMap."""

import hashlib
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from decimal import Decimal
from typing import Any

from modules.accommodation.overpass import OverpassUnavailable, search_named_places
from shared.models import (
    Candidate,
    ModuleResult,
    TripPreferences,
)


def _get_osm_type_regex(types: list[str]) -> str:
    """Map preference accommodation types to OSM tourism values."""
    osm_types = []
    for t in types:
        tl = t.lower()
        if tl in ("hotel", "hostel", "apartment"):
            osm_types.append(tl)
        elif tl in ("guesthouse", "guest_house"):
            osm_types.append("guest_house")
    if not osm_types:
        osm_types = ["hotel", "hostel", "apartment", "guest_house"]
    return "^(" + "|".join(osm_types) + ")$"


def search_osm_accommodations(preferences: TripPreferences, scope=None) -> list[dict[str, Any]]:
    """Query live accommodation in destination city via OpenStreetMap Overpass API."""
    type_regex = _get_osm_type_regex(preferences.accommodation.types)
    return search_named_places(preferences, f'["tourism"~"{type_regex}"]', scope)


def _discover_properties(preferences, scope=None):
    destination = preferences.destination
    key = [destination.city.casefold(), destination.country.casefold(),
           _get_osm_type_regex(sorted(preferences.accommodation.types))]
    if scope:
        key.extend(scope[:3])
    digest = hashlib.sha256(json.dumps(key).encode()).hexdigest()
    directory = Path(os.getenv("WANDER_HOTEL_CACHE") or Path.home() / ".cache" / "wander" / "hotels")
    path = directory / (digest + ".json")
    try:
        elements = search_osm_accommodations(preferences, scope)
    except OverpassUnavailable:
        sources = [(path, f"Saved results for {destination.city}")]
        if key[:2] == ["paris", "france"] and "hotel" in preferences.accommodation.types and (not scope or (not preferences.accommodation.preferred_area and abs(scope[0]-48.8566) < 0.005 and abs(scope[1]-2.3522) < 0.005)):
            sources.append((Path(__file__).with_name("paris_hotels.json"), "Saved hotel sample for Paris, Opéra area"))
        for source, label in sources:
            try:
                record = json.loads(source.read_text(encoding="utf-8"))
                rows = record["elements"]
                if isinstance(rows, list) and rows and all(isinstance(row, dict) and isinstance(row.get("tags"), dict) for row in rows):
                    return rows, [f"{label}, retrieved {record['retrieved']}. Live lookup unavailable."]
            except (OSError, ValueError, KeyError, TypeError):
                continue
        raise

    if elements:
        try:
            directory.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as tmp:
                json.dump({"retrieved": datetime.now(timezone.utc).date().isoformat(), "elements": elements}, tmp)
            os.replace(tmp.name, path)
        except OSError as error:
            logging.getLogger(__name__).warning("Could not save hotel results: %s", error)
    return elements, []


def _estimate_nightly_rate(
    tourism_type: str,
    stars: int | None,
    currency: str,
) -> Decimal:
    """Estimate a nightly room rate from property type and star classification."""
    currency_multipliers = {
        "DKK": 1.0,
        "SEK": 1.5,
        "NOK": 1.5,
        "EUR": 0.134,
        "USD": 0.145,
        "GBP": 0.115,
    }
    mult = currency_multipliers.get(currency, 1.0)

    if tourism_type == "hostel":
        base_dkk = 320
    elif tourism_type in ("guest_house", "guesthouse"):
        base_dkk = 550
    elif tourism_type == "apartment":
        base_dkk = 720
    else:  # hotel
        if stars == 5:
            base_dkk = 1800
        elif stars == 4:
            base_dkk = 1100
        elif stars == 3:
            base_dkk = 750
        elif stars in (1, 2):
            base_dkk = 550
        else:
            base_dkk = 680

    estimated = int(base_dkk * mult)
    return Decimal(estimated)


def build_explanation(
    tourism_type: str,
    area_or_address: str | None,
    stars: int | None,
    nightly_rate: Decimal,
    total_cost: Decimal,
    nights: int,
    rooms: int,
    preferences: TripPreferences,
) -> str:
    """Describe the property and the estimated cost for the requested stay."""
    currency = preferences.budget.currency
    travelers_count = preferences.travelers.adults + preferences.travelers.children

    star_str = f" ({stars}-star)" if stars else ""
    return (
        f"{tourism_type.capitalize()}{star_str} in {area_or_address or preferences.destination.city}. "
        f"Estimated at {nightly_rate} {currency} per room per night. "
        f"Estimated total for {nights} night(s), {travelers_count} traveler(s), and {rooms} room(s) is {total_cost} {currency}."
    )


def search_live_accommodations(
    preferences: TripPreferences,
    candidates: list[dict[str, Any]] | None = None,
) -> list[Candidate]:
    """Search live accommodations and filter by estimated nightly room rate."""
    acc = preferences.accommodation
    currency = preferences.budget.currency

    nights = 1
    if acc.check_in_date and acc.check_out_date:
        nights = max(1, (acc.check_out_date - acc.check_in_date).days)
    rooms = acc.rooms

    elements = candidates if candidates is not None else search_osm_accommodations(preferences)
    if not elements:
        return []

    results: list[Candidate] = []
    seen_names = set()

    for el in elements:
        tags = el.get("tags", {})
        name = tags.get("name")
        if not name or name in seen_names:
            continue
        seen_names.add(name)

        tourism = tags.get("tourism", "hotel")
        stars = None
        if tags.get("stars"):
            try:
                stars = int(tags.get("stars"))
            except ValueError:
                stars = None

        street = tags.get("addr:street")
        housenumber = tags.get("addr:housenumber")
        postcode = tags.get("addr:postcode")
        city = tags.get("addr:city") or preferences.destination.city

        address_parts = [p for p in (street, housenumber, postcode, city) if p]
        address = " ".join(address_parts) if address_parts else f"{preferences.destination.city}, {preferences.destination.country}"

        source_url = (
            tags.get("website")
            or tags.get("contact:website")
            or f"https://www.openstreetmap.org/{el.get('type', 'node')}/{el.get('id', '')}"
        )

        nightly_rate = _estimate_nightly_rate(tourism, stars, currency)
        nightly_party_cost = nightly_rate * rooms
        total_cost = nightly_party_cost * nights

        if acc.max_price_per_night is not None and nightly_party_cost > acc.max_price_per_night:
            continue

        cand_id = f"osm-{el.get('type', 'node')}-{el.get('id', len(results) + 1)}"

        explanation = build_explanation(
            tourism_type=tourism,
            area_or_address=address,
            stars=stars,
            nightly_rate=nightly_rate,
            total_cost=total_cost,
            nights=nights,
            rooms=rooms,
            preferences=preferences,
        )

        results.append(
            Candidate(
                id=cand_id,
                name=name,
                address=address,
                source_url=source_url,
                estimated_party_cost=total_cost,
                currency=currency,
                explanation=explanation,
            )
        )

        if len(results) >= 5:
            break

    return results


def recommend(
    preferences: TripPreferences,
    candidates: list[dict[str, Any]] | None = None,
    *, scope=None,
) -> ModuleResult:
    """Recommend accommodation using live search and traveler preferences."""
    accommodation = preferences.accommodation
    currency = preferences.budget.currency

    # 1. Skip accommodation search if not needed
    if not accommodation.needed:
        return ModuleResult(
            agent="accommodation",
            status="ok",
            recommendations=[],
            warnings=["Accommodation not required for this trip."],
        )

    # 2. Use existing booking if already booked
    if accommodation.already_booked:
        return ModuleResult(
            agent="accommodation",
            status="ok",
            recommendations=[
                Candidate(
                    id="booked-stay",
                    name=accommodation.name or "Booked Accommodation",
                    address=accommodation.address,
                    estimated_party_cost=accommodation.booked_total_cost,
                    currency=currency,
                    explanation=(
                        f"Traveler already has accommodation booked from "
                        f"{accommodation.check_in_date} to "
                        f"{accommodation.check_out_date}."
                    ),
                )
            ],
        )

    # 3. Live accommodation search
    try:
        elements, warnings = (candidates, []) if candidates is not None else _discover_properties(preferences, scope)
    except OverpassUnavailable:
        return ModuleResult(agent="accommodation", status="partial", warnings=[
            "OpenStreetMap could not complete the hotel search. Retry with the same budget."
        ])

    recommendations = search_live_accommodations(preferences, candidates=elements)

    if recommendations:
        if preferences.budget.accommodation_limit is not None:
            total_est = recommendations[0].estimated_party_cost
            if total_est and total_est > preferences.budget.accommodation_limit:
                warnings.append(
                    f"Top recommendation exceeds target accommodation limit of "
                    f"{preferences.budget.accommodation_limit} {currency}."
                )

        return ModuleResult(
            agent="accommodation",
            status="ok",
            recommendations=recommendations,
            warnings=warnings,
        )

    if any(element.get("tags", {}).get("name") for element in elements):
        message = (f"None of the returned properties fit the estimated nightly ceiling of "
                   f"{accommodation.max_price_per_night} {currency} for all rooms. "
                   "Try a higher nightly ceiling or another accommodation type.")
    else:
        message = (f"OpenStreetMap returned no named properties of the selected types "
                   f"in the search area for {preferences.destination.city}. Try another accommodation type.")
    return ModuleResult(agent="accommodation", status="ok", warnings=[*warnings, message])
