"""Enhanced Accommodation recommendations with proximity to city center and room options.

Maintains 100% backward compatibility with Wander's TripPreferences and ModuleResult contract.
"""

from decimal import Decimal
import math
from typing import Any, Literal
import urllib.parse
import urllib.request
import json
import logging

from modules.overpass import search_named_places
from shared.models import (
    Candidate,
    ModuleResult,
    TripPreferences,
)

logger = logging.getLogger(__name__)

# Coordinates for common European destinations (lat, lon)
KNOWN_CITY_CENTERS: dict[tuple[str, str], tuple[float, float]] = {
    ("copenhagen", "denmark"): (55.6761, 12.5683),
    ("aarhus", "denmark"): (56.1629, 10.2039),
    ("odense", "denmark"): (55.4038, 10.4024),
    ("aalborg", "denmark"): (57.0488, 9.9217),
    ("stockholm", "sweden"): (59.3293, 18.0686),
    ("oslo", "norway"): (59.9139, 10.7522),
    ("berlin", "germany"): (52.5200, 13.4050),
    ("hamburg", "germany"): (53.5511, 9.9937),
    ("amsterdam", "netherlands"): (52.3676, 4.9041),
    ("paris", "france"): (48.8566, 2.3522),
    ("london", "united kingdom"): (51.5074, -0.1278),
}

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the great-circle distance between two points in kilometers."""
    r = 6371.0  # Earth's radius in km
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * (math.sin(delta_lambda / 2.0) ** 2)
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(r * c, 2)


def get_city_center_coordinates(city: str, country: str) -> tuple[float, float] | None:
    """Get approximate central coordinates for a destination."""
    key = (city.casefold().strip(), country.casefold().strip())
    if key in KNOWN_CITY_CENTERS:
        return KNOWN_CITY_CENTERS[key]
    return None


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


def _estimate_nightly_rate(
    tourism_type: str,
    stars: int | None,
    currency: str,
    room_type: str | None = None,
) -> Decimal:
    """Estimate a nightly room rate from property type, star classification, and room tier."""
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

    # Room type multiplier if specified
    room_multiplier = 1.0
    if room_type:
        rt = room_type.casefold().strip()
        if rt in ("single", "standard_single"):
            room_multiplier = 0.8
        elif rt in ("family", "family_suite", "suite"):
            room_multiplier = 1.4
        elif rt in ("dorm", "bed"):
            room_multiplier = 0.5

    estimated = int(base_dkk * mult * room_multiplier)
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
    distance_km: float | None = None,
    room_type: str | None = None,
) -> str:
    """Describe the property, room setup, proximity, and estimated stay cost."""
    currency = preferences.budget.currency
    travelers_count = preferences.travelers.adults + preferences.travelers.children

    star_str = f" ({stars}-star)" if stars else ""
    distance_str = f" • {distance_km} km from city center" if distance_km is not None else ""
    room_str = f" • {room_type.capitalize()} room setup" if room_type else ""

    return (
        f"{tourism_type.capitalize()}{star_str} in {area_or_address or preferences.destination.city}{distance_str}{room_str}. "
        f"Estimated at {nightly_rate} {currency} per room per night. "
        f"Estimated total for {nights} night(s), {travelers_count} traveler(s), and {rooms} room(s) is {total_cost} {currency}."
    )


def search_osm_accommodations(preferences: TripPreferences) -> list[dict[str, Any]]:
    """Query live accommodation in destination city via OpenStreetMap Overpass API."""
    type_regex = _get_osm_type_regex(preferences.accommodation.types)
    return search_named_places(preferences, f'["tourism"~"{type_regex}"]')


def search_live_accommodations(
    preferences: TripPreferences,
    candidates: list[dict[str, Any]] | None = None,
    max_distance_km: float | None = None,
    preferred_room_type: str | None = None,
    sort_by: Literal["price", "distance", "rating"] = "price",
    max_results: int = 5,
) -> list[Candidate]:
    """Search live accommodations with optional city center distance & room type filtering."""
    acc = preferences.accommodation
    currency = preferences.budget.currency

    nights = 1
    if acc.check_in_date and acc.check_out_date:
        nights = max(1, (acc.check_out_date - acc.check_in_date).days)
    rooms = acc.rooms
    party_size = preferences.travelers.adults + preferences.travelers.children

    # Determine center coordinates for destination
    center_coords = get_city_center_coordinates(
        preferences.destination.city, preferences.destination.country
    )

    # Use provided candidates or fetch from OSM Overpass
    elements = candidates if candidates is not None else search_osm_accommodations(preferences)

    if not elements:
        return []

    evaluated_candidates: list[tuple[Candidate, float, Decimal, int]] = []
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

        # Coordinates & Proximity calculation
        prop_lat = el.get("lat") or el.get("center", {}).get("lat")
        prop_lon = el.get("lon") or el.get("center", {}).get("lon")
        distance_km = None
        if center_coords and prop_lat is not None and prop_lon is not None:
            try:
                distance_km = haversine_distance_km(
                    center_coords[0], center_coords[1], float(prop_lat), float(prop_lon)
                )
            except (ValueError, TypeError):
                distance_km = None

        # Proximity filter: exclude if outside max_distance_km
        if max_distance_km is not None and distance_km is not None:
            if distance_km > max_distance_km:
                continue

        # Room type selection & guest fitting
        room_type = preferred_room_type
        if not room_type:
            # Automatic smart suggestion: if party is large, suggest family/apartment
            if party_size > rooms * 2:
                room_type = "family" if tourism == "hotel" else None
            elif party_size == 1:
                room_type = "single" if tourism == "hotel" else None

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

        nightly_rate = _estimate_nightly_rate(tourism, stars, currency, room_type=room_type)
        nightly_party_cost = nightly_rate * rooms
        total_cost = nightly_party_cost * nights

        # Budget filter: exclude if nightly party cost exceeds ceiling
        if acc.max_price_per_night is not None and nightly_party_cost > acc.max_price_per_night:
            continue

        cand_id = f"osm-{el.get('type', 'node')}-{el.get('id', len(evaluated_candidates) + 1)}"

        explanation = build_explanation(
            tourism_type=tourism,
            area_or_address=address,
            stars=stars,
            nightly_rate=nightly_rate,
            total_cost=total_cost,
            nights=nights,
            rooms=rooms,
            preferences=preferences,
            distance_km=distance_km,
            room_type=room_type,
        )

        candidate = Candidate(
            id=cand_id,
            name=name,
            address=address,
            source_url=source_url,
            estimated_party_cost=total_cost,
            currency=currency,
            explanation=explanation,
        )

        dist_val = distance_km if distance_km is not None else 999.0
        star_val = stars if stars is not None else 0
        evaluated_candidates.append((candidate, dist_val, total_cost, star_val))

    # Sorting
    if sort_by == "distance":
        evaluated_candidates.sort(key=lambda x: x[1])  # lowest distance first
    elif sort_by == "rating":
        evaluated_candidates.sort(key=lambda x: -x[3])  # highest stars first
    else:  # "price"
        evaluated_candidates.sort(key=lambda x: x[2])  # lowest total cost first

    return [cand[0] for cand in evaluated_candidates[:max_results]]


def recommend(
    preferences: TripPreferences,
    candidates: list[dict[str, Any]] | None = None,
    max_distance_km: float | None = None,
    preferred_room_type: str | None = None,
    sort_by: Literal["price", "distance", "rating"] = "price",
) -> ModuleResult:
    """Recommend accommodation using live search, budget limits, proximity, and room preferences.
    
    100% backward compatible: can be called as `recommend(preferences)` or with new optional arguments.
    """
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

    # 3. Live accommodation search with proximity and room choices
    recommendations = search_live_accommodations(
        preferences,
        candidates=candidates,
        max_distance_km=max_distance_km,
        preferred_room_type=preferred_room_type,
        sort_by=sort_by,
    )

    if recommendations:
        warnings = []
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

    # 4. Fallback if no accommodations match criteria
    msg = f"No live accommodations found matching criteria in {preferences.destination.city}."
    if max_distance_km is not None:
        msg += f" (within {max_distance_km} km of center)"
    return ModuleResult(
        agent="accommodation",
        status="partial",
        recommendations=[],
        warnings=[msg + " Please adjust distance or nightly price budget."],
    )
