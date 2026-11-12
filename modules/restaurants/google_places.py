"""Google Places (New) adapter. No disk caching or secret logging."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from dotenv import dotenv_values
from decimal import Decimal, InvalidOperation
from shared.models import VenuePriceRange

FIELDS = ",".join("places." + name for name in (
    "id", "displayName", "formattedAddress", "location", "types", "primaryType",
    "googleMapsUri", "websiteUri", "businessStatus", "regularOpeningHours",
    "priceLevel", "priceRange", "servesBreakfast", "servesLunch", "servesDinner", "servesVegetarianFood", "attributions"))

def normalize_price_range(raw):
    if not raw or not raw.get("startPrice"):
        return None
    try:
        start, end = raw["startPrice"], raw.get("endPrice")
        currency = start["currencyCode"]
        if end and end.get("currencyCode") != currency:
            return None
        def money(value):
            return Decimal(str(value.get("units", 0))) + Decimal(str(value.get("nanos", 0))) / Decimal(1_000_000_000)
        return VenuePriceRange(minimum=money(start), maximum=money(end) if end else None,
                               currency=currency).model_dump(mode="json")
    except (KeyError, ValueError, InvalidOperation):
        return None

def settings():
    path = Path(os.environ.get("TRAVEL_ENV_FILE", ".env")).expanduser()
    return {**(dotenv_values(path) if path.is_file() else {}), **os.environ}

def weekly_hours(hours):
    periods = hours.get("periods")
    if periods is None:
        return None
    if len(periods) == 1 and periods[0].get("open", {}).get("day") == 0 and "close" not in periods[0]:
        return {str(day): [["00:00", "23:59"]] for day in range(7)}
    result = {str(day): [] for day in range(7)}
    for period in periods:
        start, end = period.get("open"), period.get("close")
        if not start or not end:
            return None
        start_day, end_day = start["day"], end["day"]
        # Complex multi-day periods are preserved as raw text, not misinterpreted.
        if (end_day - start_day) % 7 not in (0, 1):
            return None
        clock = lambda item: f"{item.get('hour', 0) % 24:02d}:{item.get('minute', 0):02d}"
        result[str((start_day + 6) % 7)].append([clock(start), clock(end)])
    return result

def search_google(preferences, *, categories=("restaurant", "cafe", "bakery"), page_size=10):
    from .provider import DiscoveryError
    key = settings().get("GOOGLE_PLACES_API_KEY")
    if not key:
        raise DiscoveryError("Google Places key missing; set GOOGLE_PLACES_API_KEY in your environment file")
    p = preferences
    rows = {}
    for category in categories:
        body = {"textQuery": f"{category} in {p.destination.city}, {p.destination.country}",
                "includedType": category, "strictTypeFiltering": True,
                "pageSize": page_size, "languageCode": "en"}
        request = Request("https://places.googleapis.com/v1/places:searchText",
            data=json.dumps(body).encode(), headers={"Content-Type":"application/json",
            "X-Goog-Api-Key":key, "X-Goog-FieldMask":FIELDS})
        try:
            with urlopen(request, timeout=20) as response:
                raw = response.read(4_000_001)
            if len(raw) > 4_000_000:
                raise DiscoveryError("Google Places response exceeded size limit")
            payload = json.loads(raw)
            if not isinstance(payload, dict) or "error" in payload:
                raise DiscoveryError("Google Places returned an invalid response")
        except HTTPError as error:
            # Do not echo provider messages or headers, which may contain sensitive details.
            raise DiscoveryError(f"Google Places request failed (HTTP {error.code}). Check API enablement, billing and key/IP restrictions.") from None
        except (URLError, TimeoutError, ValueError):
            raise DiscoveryError("Google Places connection failed; retry later") from None
        for place in payload.get("places", []):
            if not place.get("id") or place.get("businessStatus") in ("CLOSED_PERMANENTLY", "CLOSED_TEMPORARILY"):
                continue
            services = {meal: "yes" if place[field] else "no"
                        for meal, field in (("breakfast","servesBreakfast"),("lunch","servesLunch"),("dinner","servesDinner")) if field in place}
            types = place.get("types", [])
            kind = "bakery" if "bakery" in types else "cafe" if "cafe" in types else "restaurant"
            hours = place.get("regularOpeningHours", {})
            rows[place["id"]] = {
                "id":"google-" + place["id"], "name":place.get("displayName", {}).get("text", "Unnamed place"),
                "city":p.destination.city, "country":p.destination.country, "area":"",
                "address":place.get("formattedAddress"), "coordinates":place.get("location"),
                "cuisine":[t.removesuffix("_restaurant").replace("_", " ") for t in types if t.endswith("_restaurant") and t != "restaurant"],
                "dietary_options":["vegetarian"] if place.get("servesVegetarianFood") else [],
                "dietary_status":"provider_reported", "allergens":[], "price_per_person":None,
                "currency":p.budget.currency, "price_level":place.get("priceLevel"),
                "price_range":normalize_price_range(place.get("priceRange")),
                "opening_hours":weekly_hours(hours), "opening_hours_raw":"; ".join(hours.get("weekdayDescriptions", [])) or None,
                "source_url":place.get("googleMapsUri"), "website":place.get("websiteUri"),
                "venue_type":kind, "meal_services":services, "data_status":"live_google_places",
                "checked_at":datetime.now(timezone.utc).isoformat(), "attributions":place.get("attributions", [])}
    return list(rows.values())
