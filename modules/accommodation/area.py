"""Resolve a saved hotel search to a city centre or a nearby landmark."""
from functools import lru_cache
import math
from threading import Lock
import time

import requests

_CENTRES = {
    ("toronto", "canada"): (43.6535, -79.3841),
    ("aarhus", "denmark"): (56.1629, 10.2039),
    ("paris", "france"): (48.8566, 2.3522),
}
_LOCK = Lock()
_last_request = 0.0


@lru_cache(maxsize=256)
def _landmark(area, city, country, lat, lon):
    global _last_request
    dx = 0.25 / max(0.1, math.cos(math.radians(lat)))
    with _LOCK:
        time.sleep(max(0, 1.1 - (time.monotonic() - _last_request)))
        _last_request = time.monotonic()
        response = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": f"{area}, {city}, {country}", "format": "jsonv2",
                    "bounded": 1, "viewbox": f"{lon-dx},{lat+0.25},{lon+dx},{lat-0.25}", "limit": 1},
            headers={"User-Agent": "WanderCoursePlanner/1.0 (+https://github.com/meroebeigi/travel-planning-ai-agent)"},
            timeout=10,
        )
        response.raise_for_status()
        matches = response.json()
    if not matches:
        raise ValueError(f"Could not locate {area} near {city}. Try another landmark or clear the preferred area.")
    place = matches[0]
    return float(place["lat"]), float(place["lon"]), place["display_name"]


def hotel_scope(trip, location=None, wider=False):
    city, country = trip.destination.city, trip.destination.country
    key = city.casefold(), country.casefold()
    centre = _CENTRES.get(key)
    if location and (location["city"].casefold(), location["country"].casefold()) == key:
        if location.get("latitude") is not None and location.get("longitude") is not None:
            centre = float(location["latitude"]), float(location["longitude"])
    if centre is None:
        raise ValueError("Select the destination from the city search and save preferences to locate its centre.")
    lat, lon = centre
    area = (trip.accommodation.preferred_area or "").strip()
    label = f"{city} city centre"
    if area:
        if key == ("toronto", "canada") and area.casefold() == "union station":
            lat, lon, label = 43.6453, -79.3806, "Union Station, Toronto"
        else:
            lat, lon, label = _landmark(area, city, country, lat, lon)
    return lat, lon, 10000 if wider else (3000 if area else 5000), label
