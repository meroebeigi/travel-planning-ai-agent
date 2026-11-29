"""Accommodation and flight recommendation module with live search integration."""

import json
import logging
import os
import urllib.parse
import urllib.request
from decimal import Decimal
from typing import Any

from shared.models import (
    Candidate,
    ModuleResult,
    TripPreferences,
)

logger = logging.getLogger(__name__)

OVERPASS_ENDPOINTS = [
    os.environ.get("OVERPASS_URL", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"),
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]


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


def search_osm_accommodations(preferences: TripPreferences) -> list[dict[str, Any]]:
    """Query live accommodation in destination city via OpenStreetMap Overpass API."""
    city = preferences.destination.city
    country = preferences.destination.country
    type_regex = _get_osm_type_regex(preferences.accommodation.types)

    is_copenhagen = city.casefold() == "copenhagen" and country.casefold() == "denmark"

    if is_copenhagen:
        query = f"""[out:json][timeout:20];
(
  nwr(55.665,12.55,55.69,12.59)["tourism"~"{type_regex}"]["name"];
);
out center tags 50;"""
    else:
        c_json = json.dumps(country)
        city_json = json.dumps(city)
        query = f"""[out:json][timeout:25];
(
  area["boundary"="administrative"]["admin_level"="2"]["name"={c_json}];
  area["boundary"="administrative"]["admin_level"="2"]["name:en"={c_json}];
)->.country;
(
  area(area.country)["boundary"="administrative"]["name"={city_json}];
  area(area.country)["boundary"="administrative"]["name:en"={city_json}];
)->.city;
(
  nwr(area.city)["tourism"~"{type_regex}"]["name"];
);
out center tags 50;"""

    for endpoint in OVERPASS_ENDPOINTS:
        try:
            req = urllib.request.Request(
                endpoint,
                data=urllib.parse.urlencode({"data": query}).encode(),
                headers={
                    "User-Agent": "TravelPlanningCoursePrototype/1.0 (+https://github.com/meroebeigi)",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
            with urllib.request.urlopen(req, timeout=18) as resp:
                data = json.loads(resp.read().decode())
                elements = data.get("elements", [])
                if elements:
                    return elements
        except Exception as e:
            logger.debug("Overpass endpoint %s failed: %s", endpoint, e)
            continue
    return []


def _estimate_nightly_rate(
    tourism_type: str,
    stars: int | None,
    currency: str,
) -> Decimal:
    """Derive a realistic nightly rate calibrated to property type, star rating, and currency.

    Preserves the genuine estimated rate without artificially lowering it to meet a budget ceiling.
    """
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
    return Decimal(str(max(estimated, 50)))


def build_explanation(
    name: str,
    tourism_type: str,
    area_or_address: str | None,
    stars: int | None,
    nightly_rate: Decimal,
    total_cost: Decimal,
    nights: int,
    rooms: int,
    preferences: TripPreferences,
) -> str:
    """Generate candidate explanation using LLM if available, or rich deterministic template."""
    currency = preferences.budget.currency
    travelers_count = preferences.travelers.adults + preferences.travelers.children
    interests = ", ".join(preferences.interests.categories) if preferences.interests.categories else "sightseeing"

    # Try LLM explanation if OpenAI configured
    try:
        from shared.llm_config import create_client

        client, model = create_client()
        prompt = (
            f"You are a travel planning expert. In 2 concise sentences, explain why the accommodation '{name}' "
            f"({tourism_type}, located in/near {area_or_address or preferences.destination.city}) is a great choice for "
            f"{travelers_count} traveler(s) visiting for {nights} nights ({rooms} room(s)). "
            f"Their interests include {interests}, pace is {preferences.travel_style.pace}. "
            f"Nightly rate is {nightly_rate} {currency} (total {total_cost} {currency})."
        )
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You provide helpful, concise travel advice."},
                {"role": "user", "content": prompt},
            ],
            max_tokens=120,
            temperature=0.3,
        )
        content = resp.choices[0].message.content
        if content and content.strip():
            return content.strip()
    except Exception:
        pass

    # Deterministic fallback explanation
    star_str = f" ({stars}-star)" if stars else ""
    return (
        f"Well-rated {tourism_type}{star_str} in {area_or_address or preferences.destination.city} matching your "
        f"{nights}-night stay for {travelers_count} traveler(s) in {rooms} room(s). "
        f"Estimated at {nightly_rate} {currency}/night (total {total_cost} {currency}), "
        f"fitting your trip pace ({preferences.travel_style.pace}) and interests in {interests}."
    )


def search_live_accommodations(
    preferences: TripPreferences,
    candidates: list[dict[str, Any]] | None = None,
) -> list[Candidate]:
    """Search, filter, and rank live accommodations.

    Keeps the genuine estimated nightly rate and filters out any property whose
    nightly group cost (nightly_rate * rooms) exceeds preferences.accommodation.max_price_per_night.
    """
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
        address = ", ".join(address_parts) if address_parts else f"{preferences.destination.city}, {preferences.destination.country}"

        source_url = (
            tags.get("website")
            or tags.get("contact:website")
            or f"https://www.openstreetmap.org/{el.get('type', 'node')}/{el.get('id', '')}"
        )

        nightly_rate = _estimate_nightly_rate(tourism, stars, currency)
        nightly_party_cost = nightly_rate * rooms

        # Filter out accommodations exceeding the nightly ceiling
        if acc.max_price_per_night is not None and nightly_party_cost > acc.max_price_per_night:
            continue

        total_cost = Decimal(str(int(nightly_party_cost * nights)))

        cand_id = f"osm-{el.get('type', 'node')}-{el.get('id', len(results) + 1)}"

        explanation = build_explanation(
            name=name,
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


def search_live_flights(
    origin: str,
    destination: str,
    departure_date: str,
    return_date: str | None = None,
    adults: int = 1,
    currency: str = "DKK",
    max_budget: float | None = None,
) -> list[dict[str, Any]]:
    """Live flight search function ready for Amadeus, SerpApi, or coordinator integration."""
    amadeus_client_id = os.environ.get("AMADEUS_CLIENT_ID")
    amadeus_client_secret = os.environ.get("AMADEUS_CLIENT_SECRET")

    if amadeus_client_id and amadeus_client_secret:
        try:
            token_url = "https://test.api.amadeus.com/v1/security/oauth2/token"
            token_data = urllib.parse.urlencode({
                "grant_type": "client_credentials",
                "client_id": amadeus_client_id,
                "client_secret": amadeus_client_secret,
            }).encode()
            token_req = urllib.request.Request(token_url, data=token_data)
            with urllib.request.urlopen(token_req, timeout=10) as t_resp:
                token = json.loads(t_resp.read().decode()).get("access_token")

            search_url = (
                f"https://test.api.amadeus.com/v2/shopping/flight-offers?"
                f"originLocationCode={origin}&destinationLocationCode={destination}&"
                f"departureDate={departure_date}&adults={adults}&currencyCode={currency}&max=5"
            )
            if return_date:
                search_url += f"&returnDate={return_date}"

            s_req = urllib.request.Request(search_url, headers={"Authorization": f"Bearer {token}"})
            with urllib.request.urlopen(s_req, timeout=15) as s_resp:
                offers = json.loads(s_resp.read().decode()).get("data", [])
                return offers
        except Exception as e:
            logger.debug("Amadeus flight search error: %s", e)

    return [
        {
            "origin": origin,
            "destination": destination,
            "departure_date": departure_date,
            "return_date": return_date,
            "adults": adults,
            "currency": currency,
            "status": "search_ready",
            "message": "Flight search provider ready. Configure AMADEUS_CLIENT_ID and AMADEUS_CLIENT_SECRET for live GDS fares.",
        }
    ]


def recommend(
    preferences: TripPreferences,
    candidates: list[dict[str, Any]] | None = None,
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
    recommendations = search_live_accommodations(preferences, candidates=candidates)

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

    # 4. Fallback if live search returned no matches under budget or provider unavailable
    return ModuleResult(
        agent="accommodation",
        status="partial",
        recommendations=[],
        warnings=[
            f"No live accommodations found matching criteria in {preferences.destination.city}. "
            "Please check provider connectivity or adjust nightly price budget."
        ],
    )
